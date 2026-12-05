import json

import pandas as pd
import pytest
import yaml

from src import edges
from src.data import BANK_LINES, _normalize_counterparty, load_client_transactions, load_transactions


@pytest.fixture
def dataset(monkeypatch, tmp_path):
    path = tmp_path / "feedback.json"
    monkeypatch.setattr(edges, "FEEDBACK_PATH", path)

    def set_transactions(*series, overrides=None):
        rows = [(cp, day, amount) for cp, payments in series for day, amount in payments]
        frame = pd.DataFrame(rows, columns=["counterparty", "date", "amount"])
        frame["date"] = pd.Timestamp("2026-01-01") + pd.to_timedelta(frame["date"], unit="D")
        frame["tx_id"] = [f"tx{i}" for i in range(len(frame))]
        frame["source_file"] = "synthetic.csv"
        frame["source_row"] = frame.index + 2
        monkeypatch.setattr(edges, "load_transactions", lambda: frame)
        if overrides:
            config = yaml.safe_load(edges.CONFIG_PATH.read_text())
            for section, values in overrides.items():
                config[section].update(values)
            config_path = tmp_path / "config.yaml"
            config_path.write_text(yaml.safe_dump(config))
            monkeypatch.setattr(edges, "CONFIG_PATH", config_path)
        return path

    return set_transactions


def _of_type(kind):
    ranked, insufficient = edges._edge_lists(edges.load_transactions(), edges._load_feedback())
    return [edge for edge in (*ranked, *insufficient) if edge["type"] == kind]


def test_duplicate_requires_a_break_from_historical_cadence(dataset):
    dataset(("subscription", [(day, -100) for day in (0, 28, 56, 84, 86)]),
            ("weekly market", [(day, -45) for day in range(2, 87, 7)]),
            overrides={"profiling": {"rolling_window_days": 84}})
    duplicate, = _of_type("duplicate")
    assert duplicate["counterparty"] == "subscription"
    assert duplicate["amount_at_stake"] == 100
    assert duplicate["stats"]["gap_days"] == 2
    assert duplicate["source_tx_ids"][-2:] == ["tx3", "tx4"]
    assert duplicate["stats"]["source_rows"][-1] == {"tx_id": "tx4", "file": "synthetic.csv", "row": 6}


@pytest.mark.parametrize("repeat_day", [42, 43])
def test_third_regular_payment_can_be_the_original_of_a_duplicate(dataset, repeat_day):
    dataset(("subscription", [(day, -100) for day in (0, 21, 42, repeat_day)]))
    duplicate, = _of_type("duplicate")
    assert duplicate["source_tx_ids"] == ["tx0", "tx1", "tx2", "tx3"]
    assert duplicate["stats"]["median_interval"] == 21
    assert duplicate["stats"]["baseline_transactions"] == 3


def test_late_original_uses_preexisting_duplicate_cadence(dataset):
    dataset(("subscription", [(day, -100) for day in (0, 21, 42, 64, 65)]))
    duplicate, = _of_type("duplicate")
    assert duplicate["stats"]["median_interval"] == 21
    assert duplicate["source_tx_ids"] == ["tx0", "tx1", "tx2", "tx3", "tx4"]


def test_price_increase_is_annualized(dataset, monkeypatch):
    dataset(("supplier", [(0, -100), (7, -100), (14, -100), (21, -120)]))
    monkeypatch.setattr(edges, "_calibrate", lambda *_: {"price_increase": (1, 2)})
    edge, = _of_type("price_increase")
    assert edge["amount_at_stake"] == pytest.approx(20 * 365 / 7)
    assert edge["expected_value"] == edge["amount_at_stake"] * edge["probability"]
    assert edge["stats"]["median_amount"] == 100


def test_walk_forward_probability_counts_only_later_confirmations(dataset):
    initial = [(0, -100), (7, -100), (14, -100), (21, -120)]
    dataset(("persistent supplier", initial + [(28, -120), (35, -120)]),
            ("recovered supplier", initial + [(28, -100), (35, -100)]),
            overrides={"backtest": {"train_days": 22, "test_days": 7, "step_days": 35}})
    edge, = _of_type("price_increase")
    assert edge["counterparty"] == "persistent supplier"
    assert edge["stats"]["calibration"] == {"confirmed": 1, "evaluated": 2}
    assert edge["probability"] == 0.5


def test_walk_forward_counts_reversal_in_a_short_final_fold(dataset):
    dataset(("supplier", [(0, -100), (7, -100), (14, -100), (21, -120), (26, -100)]),
            overrides={"backtest": {"train_days": 22, "test_days": 14, "step_days": 14}})
    config = yaml.safe_load(edges.CONFIG_PATH.read_text())
    assert edges._calibrate(edges.load_transactions(), config).get("price_increase") == (0, 1)


def test_larkhall_calibrates_cash_spend_when_only_one_invoice_is_observed():
    frame = load_transactions()
    config = yaml.safe_load(edges.CONFIG_PATH.read_text())
    cutoff = pd.Timestamp("2026-11-01")
    alert, = [edge for edge in edges._detect(frame.loc[frame["date"] <= cutoff], config, {})
              if edge["counterparty"] == "altiplano coffee traders" and edge["type"] == "price_increase"]
    assert "unit_price_usd" not in alert["stats"]
    assert "lar-bank-202610-0035" in alert["source_tx_ids"]
    assert edges._calibrate(frame, config)["price_increase"] == (4, 5)


def test_slow_client_drift_uses_cusum_not_early_receipts(dataset):
    dataset(("late", [(day, 100) for day in (0, 7, 14, 21, 29, 37, 45)]),
            ("early", [(day, 100) for day in (0, 7, 14, 21, 27, 33, 39)]))
    edge, = _of_type("client_drift")
    assert edge["counterparty"] == "late"
    assert edge["stats"]["z_history"] == [1, 2, 3]
    assert edge["stats"]["cusum"] == 4.5
    assert edge["amount_at_stake"] == 100


def test_missing_payments_retire_pattern_only_after_corroboration(dataset):
    payments = ("supplier", [(day, -100) for day in (0, 7, 14, 21)])
    dataset(payments, ("other", [(32, 1)]))
    assert not _of_type("pattern_break")
    dataset(payments, ("other", [(38, 1)]))
    edge, = _of_type("pattern_break")
    assert edge["stats"]["missing_payments"] == 2
    assert edge["source_tx_ids"] == ["tx0", "tx1", "tx2", "tx3"]


def test_single_skipped_week_does_not_shift_future_due_dates(dataset):
    dataset(("subscription", [(day, -100) for day in (0, 7, 14, 21, 35, 42, 49)]))
    assert not _of_type("pattern_break")


def test_late_catch_up_and_regular_payment_are_not_two_deviations(dataset):
    dataset(("subscription", [(day, -100) for day in (0, 7, 14, 21, 35, 36, 42, 49)]))
    assert not _of_type("pattern_break")


def test_fixed_amount_subscription_has_nonzero_sigma_floors(dataset):
    dataset(("subscription", [(0, -100), (7, -100), (14, -100), (21, -100), (28, -106)]))
    edge, = _of_type("price_increase")
    assert edge["stats"]["mad_amount"] == edge["stats"]["mad_interval"] == 0
    assert edge["stats"]["sigma_eff_amount"] == 2
    assert edge["stats"]["sigma_eff_days"] == 1
    assert not _of_type("pattern_break")


def test_isolated_sharp_outlier_does_not_retire_pattern(dataset):
    dataset(("subscription", [(0, -100), (7, -100), (14, -100), (21, -300),
                               (28, -100), (35, -100), (42, -100)]))
    assert not _of_type("pattern_break")


def test_single_early_payment_does_not_create_two_timing_outliers(dataset):
    dataset(("subscription", [(day, -100) for day in (0, 7, 14, 21, 24, 35, 42)]))
    assert not _of_type("pattern_break")


def test_repeated_watch_deviations_retire_pattern(dataset):
    dataset(("subscription", [(0, -100), (7, -100), (14, -100), (21, -105), (28, -105)]))
    edge, = _of_type("pattern_break")
    assert edge["stats"]["pattern_state"] == "retired"
    assert edge["stats"]["z_history"] == [2.5, 2.5]


def test_noise_screen_merges_pattern_and_price_alerts_and_applies_amount_floor(dataset):
    dataset(("supplier", [(0, -100), (7, -100), (14, -100), (21, -120), (28, -120)]),
            ("small receipt", [(0, 40), (7, 40), (14, 40), (21, 80), (28, 80)]))
    edge, = _of_type("price_increase")
    assert not _of_type("pattern_break")
    assert edge["type"] == "price_increase"
    assert edge["stats"]["merged_pattern_break"]["pattern_state"] == "retired"
    assert {row["tx_id"] for row in edge["stats"]["source_rows"]} == set(edge["source_tx_ids"])


def test_uncalibrated_edge_is_listed_separately_and_never_printed_with_zero_probability(dataset, capsys):
    dataset(("supplier", [(0, -100), (7, -100), (14, -100), (21, -120)]))
    assert edges.get_edges() == []
    edge, = edges.get_insufficient_data_edges()
    assert edge["calibration_status"] == "insufficient data"
    assert "probability" not in edge and "expected_value" not in edge
    edges.main([])
    output = capsys.readouterr().out
    assert "Unranked: insufficient data" in output
    assert "price_increase | supplier" in output
    assert "p=" not in output and "EV" not in output


def test_observed_zero_hit_rate_is_still_ranked(dataset, monkeypatch):
    dataset(("supplier", [(0, -100), (7, -100), (14, -100), (21, -120)]))
    monkeypatch.setattr(edges, "_calibrate", lambda *_: {"price_increase": (0, 1)})
    edge, = edges.get_edges()
    assert edge["probability"] == 0
    assert edges.get_insufficient_data_edges() == []


def test_only_stripe_inflow_pattern_breaks_are_excluded(dataset):
    payments = [(0, 100), (7, 100), (14, 100), (21, 105), (28, 105)]
    dataset(("stripe", payments + [(day, -amount) for day, amount in payments]),
            ("other", payments))
    assert {(edge["counterparty"], edge["stats"]["direction"]) for edge in _of_type("pattern_break")} == {
        ("stripe", "outflow"), ("other", "inflow"),
    }


@pytest.mark.parametrize(("kind", "driver", "z", "day"), [
    ("client_drift", "amount", 4, "2026-09-18"),
    ("client_drift", "timing", -4, "2026-09-18"),
    ("price_increase", "amount", 4, "2026-07-29"),
])
def test_merge_preserves_different_signals_or_nonoverlapping_episodes(kind, driver, z, day):
    pattern = {"counterparty": "supplier", "type": "pattern_break", "source_tx_ids": ["a"],
               "stats": {"direction": "outflow", "driver": driver, "trigger_z": z,
                         "signal_start": day, "observed_through": day}}
    primary = {"counterparty": "supplier", "type": kind, "source_tx_ids": ["b"],
               "explanation_facts": [], "stats": {"direction": "outflow", "observed_through": "2026-09-18"}}
    assert edges._merge_pattern_breaks([pattern, primary]) == [pattern, primary]


def test_merge_combines_overlapping_late_receipt_alerts_without_adding_stakes():
    shared = {"direction": "inflow", "observed_through": "2026-09-18"}
    pattern = {"counterparty": "payer", "type": "pattern_break", "source_tx_ids": ["late"],
               "amount_at_stake": 120, "stats": {**shared, "driver": "timing", "trigger_z": 4}}
    drift = {"counterparty": "payer", "type": "client_drift", "source_tx_ids": ["baseline", "late"],
             "amount_at_stake": 100, "stats": shared.copy(), "explanation_facts": []}
    merged, = edges._merge_pattern_breaks([pattern, drift])
    assert merged["type"] == "client_drift" and merged["amount_at_stake"] == 100
    assert merged["source_tx_ids"] == ["baseline", "late"]
    assert merged["stats"]["merged_pattern_break"] == pattern["stats"]


def test_noise_screen_drops_drift_when_next_intervals_recover(dataset):
    dataset(("client", [(day, 100) for day in (0, 7, 14, 21, 29, 37, 45, 52, 59)]))
    assert not _of_type("client_drift")


def test_pattern_follow_up_keeps_a_persistent_earlier_schedule(dataset):
    dataset(("supplier", [(day, -100) for day in (0, 7, 14, 21, 25, 32, 39, 46)]))
    edge, = _of_type("pattern_break")
    assert edge["stats"]["driver"] == "timing"
    assert edge["stats"]["follow_up_ids"] == ["tx6", "tx7"]


def test_on_schedule_follow_up_recovers_after_a_missed_slot(dataset):
    dataset(("supplier", [(day, -100) for day in (0, 7, 14, 21, 31, 38, 49, 56)]),
            overrides={"backtest": {"train_days": 39, "test_days": 14, "step_days": 14}})
    assert not _of_type("pattern_break")
    config = yaml.safe_load(edges.CONFIG_PATH.read_text())
    assert edges._calibrate(edges.load_transactions(), config)["pattern_break"] == (0, 1)


def test_pattern_rearms_after_temporary_change_and_reports_later_retirement(dataset):
    amounts = [100, 100, 100, 100, 120, 120, 100, 100, 150, 150, 150, 150]
    dataset(("payer", [(i * 7, amount) for i, amount in enumerate(amounts)]))
    edge, = _of_type("pattern_break")
    assert edge["stats"]["observed_through"] == "2026-03-05"
    assert edge["stats"]["follow_up_ids"] == ["tx10", "tx11"]


def test_rearm_counts_the_reversing_payment_in_the_new_break(dataset):
    amounts = [100, 100, 100, 100, 120, 120, 80, 80]
    dataset(("payer", [(i * 7, amount) for i, amount in enumerate(amounts)]))
    edge, = _of_type("pattern_break")
    assert edge["stats"]["signal_start"] == "2026-02-12"
    assert edge["stats"]["observed_through"] == "2026-02-19"
    assert len(edge["stats"]["z_history"]) == 2
    assert all(z < -2 for z in edge["stats"]["z_history"])


def test_combined_drift_requires_several_subthreshold_signals(dataset):
    baseline = [(day, -100) for day in (0, 7, 14, 21)]
    dataset(("combined", baseline + [(30, -105)]),
            ("single large timing deviation", baseline + [(32, -105)]),
            ("ordinary", baseline + [(28, -101)]))
    edge, = _of_type("combined_drift")
    assert edge["counterparty"] == "combined"
    assert edge["stats"]["z_scores"] == pytest.approx({"amount": 2.5, "delay": 2, "frequency": 2 / 3})
    assert edge["stats"]["combined_score"] == pytest.approx(2.5 + 2 + 2 / 3)


def test_cash_chain_risk_requires_stable_links_and_an_unpaid_outflow(dataset):
    payer = ("payer", [(day, 200) for day in (0, 7, 14, 21)])
    supplier = ("supplier", [(day, -150) for day in (2, 9, 16, 23)])
    dataset(payer, supplier, ("variable lag", [(day, -150) for day in (1, 12, 15, 27)]),
            ("already paid", [(day, -150) for day in (2, 9, 16, 23, 30)]), ("other", [(31, 1)]))
    edge, = _of_type("cash_chain_risk")
    assert edge["counterparty"] == "supplier"
    assert edge["amount_at_stake"] == 150
    assert edge["stats"]["lead_counterparty"] == "payer"
    assert edge["stats"]["linked_occurrences"] == 4
    assert edge["stats"]["outflow_due_on"] == "2026-01-31"
    assert set(edge["source_tx_ids"]) == {f"tx{i}" for i in range(8)}


def test_cash_chain_risk_also_flags_continuing_revenue_drift(dataset):
    dataset(("payer", [(day, 200) for day in (0, 7, 14, 21, 29, 37, 45)]),
            ("supplier", [(day, -150) for day in (2, 9, 16, 23, 31, 39, 47)]))
    edge, = _of_type("cash_chain_risk")
    assert edge["counterparty"] == "supplier"
    assert edge["stats"]["linked_occurrences"] == 7
    assert edge["stats"]["lag_days"] == 2


def test_cash_chain_calibration_distinguishes_late_and_timely_outflows(dataset):
    supplier = [(day, -150) for day in (2, 9, 16, 23, 31, 39, 47)]
    dataset(("payer", [(day, 200) for day in (0, 7, 14, 21, 29, 37, 45, 53)]),
            ("late supplier", supplier + [(62, -150)]),
            ("timely supplier", supplier + [(55, -150)]),
            overrides={"backtest": {"train_days": 48, "test_days": 7, "step_days": 60}})
    cfg = yaml.safe_load(edges.CONFIG_PATH.read_text())
    assert edges._calibrate(edges.load_transactions(), cfg)["cash_chain_risk"] == (1, 2)


def test_feedback_persists_confirmation_and_removes_dismissed_edge(dataset):
    feedback_path = dataset(("supplier", [(0, -100), (7, -100), (14, -100), (21, -120)]))
    edge, = _of_type("price_increase")
    edge_id = edge["edge_id"]
    assert edges.apply_feedback(edge_id, {"verdict": "confirmed", "reason": "Checked"})["status"] == "confirmed"
    assert _of_type("price_increase")[0]["status"] == "confirmed"
    assert edges.apply_feedback(edge_id, {"verdict": "dismissed", "reason": "Not a price change"})["status"] == "dismissed"
    assert not _of_type("price_increase")
    assert json.loads(feedback_path.read_text())["verdicts"][edge_id]["reason"] == "Not a price change"


def test_feedback_exception_suppresses_future_matches_only(dataset):
    dataset(("supplier", [(0, -100), (7, -100), (14, -100), (21, -120)]))
    edge, = _of_type("price_increase")
    edges.apply_feedback(edge["edge_id"], {"verdict": "dismissed", "reason": "Volume varies",
                                         "exception": {"counterparty": "SUPPLIER", "rule": "price_increase"}})
    dataset(("supplier", [(0, -100), (7, -100), (14, -100), (21, -120), (28, -125)]),
            ("another supplier", [(0, -100), (7, -100), (14, -100), (21, -120)]))
    assert [edge["counterparty"] for edge in _of_type("price_increase")] == ["another supplier"]
    assert [edge["counterparty"] for edge in _of_type("pattern_break")] == ["supplier"]


def test_feedback_accepts_invoice_dismissed_meridian_edge(monkeypatch, tmp_path):
    feedback_path = tmp_path / "feedback.json"
    monkeypatch.setattr(edges, "FEEDBACK_PATH", feedback_path)
    edge, = [edge for edge in edges.get_edges() if edge["counterparty"] == "meridian green coffee"]
    assert edge["status"] == "dismissed"

    feedback = {"verdict": "dismissed", "reason": "Invoice shows no unit price increase"}
    assert edges.apply_feedback(edge["edge_id"], feedback)["status"] == "dismissed"
    assert json.loads(feedback_path.read_text())["verdicts"][edge["edge_id"]] == feedback


def test_dismissing_invoice_price_alert_also_dismisses_merged_evidence(monkeypatch, tmp_path):
    monkeypatch.setattr(edges, "FEEDBACK_PATH", tmp_path / "feedback.json")
    supplier = "altiplano coffee traders"
    alert, = [edge for edge in edges.get_edges() if edge["counterparty"] == supplier]
    assert {"merged_combined_drift", "merged_pattern_break"} <= alert["stats"].keys()

    edges.apply_feedback(alert["edge_id"], {"verdict": "dismissed", "reason": "Reviewed supplier invoice"})
    ranked, insufficient = edges._edge_lists(load_transactions(), edges._load_feedback())
    assert not [edge for edge in ranked + insufficient if edge["counterparty"] == supplier]


def test_invoice_price_exception_does_not_suppress_other_types(monkeypatch, tmp_path):
    monkeypatch.setattr(edges, "FEEDBACK_PATH", tmp_path / "feedback.json")
    supplier = "altiplano coffee traders"
    alert, = [edge for edge in edges.get_edges() if edge["counterparty"] == supplier]
    edges.apply_feedback(alert["edge_id"], {
        "verdict": "dismissed", "reason": "Ignore price alerts for this supplier",
        "exception": {"counterparty": supplier, "rule": "price_increase"},
    })
    ranked, insufficient = edges._edge_lists(load_transactions(), edges._load_feedback())
    assert {edge["type"] for edge in ranked + insufficient if edge["counterparty"] == supplier} == {
        "pattern_break", "combined_drift",
    }


def test_interval_feedback_changes_expected_payment_date(dataset):
    dataset(("supplier", [(day, -100) for day in (0, 7, 14, 21)]), ("other", [(38, 1)]))
    edge, = _of_type("pattern_break")
    edges.apply_feedback(edge["edge_id"], {"interval_days": 14, "counterparty": "supplier"})
    assert not _of_type("pattern_break")


def test_normalize_counterparty_strips_dates_references_and_card_suffixes():
    assert _normalize_counterparty("CARD 1234 Cafe Supplies 29/11/2026 REF ABC-1234") == "cafe supplies"
    assert _normalize_counterparty("Bramble & Bean Coffee Lcr-1122") == "bramble & bean coffee"
    assert _normalize_counterparty("Market Pitch XXXX 1234") == "market pitch"


def test_larkhall_edges_trace_exact_source_rows_and_have_no_duplicates(monkeypatch, tmp_path):
    with BANK_LINES.open() as source:
        rows = {tx["id"]: tx for line in source if (tx := json.loads(line))["client"] == "larkhall"}
    frame = load_transactions()
    assert set(frame["tx_id"]) == set(rows)
    assert frame["counterparty"].nunique() == 51
    assert frame["balance"].isna().all()
    for record in frame.itertuples():
        assert {"file": record.source_file, "row": record.source_row} == rows[record.tx_id]["source"]
    pitch = frame[frame["counterparty"] == "brixton market pitch"]
    assert len(pitch) == 26
    assert pitch["amount"].eq(-45).all() and pitch["date"].diff().dropna().eq(pd.Timedelta(days=7)).all()

    monkeypatch.setattr(edges, "FEEDBACK_PATH", tmp_path / "feedback.json")
    ranked, insufficient = edges._edge_lists(frame, edges._empty_feedback())
    result = ranked + insufficient
    kinds = {edge["type"] for edge in result}
    assert {"price_increase", "client_drift", "pattern_break"} <= kinds
    assert "duplicate" not in kinds
    values = [edge["expected_value"] for edge in ranked]
    assert values == sorted(values, reverse=True)
    for edge in result:
        if edge in ranked:
            assert 0 <= edge["probability"] <= 1
        else:
            assert edge["calibration_status"] == "insufficient data"
        if "unit_price_usd" not in edge["stats"]:
            assert 2 <= len(edge["explanation_facts"]) <= 4
        assert edge["stats"]["source_rows"] == [
            {"tx_id": tx_id, **rows[tx_id]["source"]} for tx_id in edge["source_tx_ids"]
        ]
    assert not any(edge["counterparty"] == "stripe" for edge in result)
    altiplano, = [edge for edge in result if edge["counterparty"] == "altiplano coffee traders"]
    assert altiplano in ranked and altiplano["type"] == "price_increase"
    assert altiplano["probability"] == 0.9 and altiplano["status"] == "open"
    assert altiplano["expected_value"] == pytest.approx(2332.701)
    assert altiplano["amount_at_stake"] == pytest.approx(2591.89)
    assert altiplano["stats"]["merged_combined_drift"]["combined_score"] > 5
    assert "lar-bank-202608-0040" in altiplano["source_tx_ids"]
    facts = " ".join(altiplano["explanation_facts"])
    assert "$9.00/kg" in facts and "$8.75/kg" in facts and "decaf" in facts and "£2,591.89" in facts

    meridian, = [edge for edge in edges.get_edges() if edge["counterparty"] == "meridian green coffee"]
    assert meridian["type"] == "price_increase" and meridian["status"] == "dismissed"
    assert meridian["amount_at_stake"] == meridian["probability"] == meridian["expected_value"] == 0
    assert "648 to 1,500 kg at a constant $10.00/kg" in meridian["explanation_facts"][0]
    for alert, reference, email_kg, pdf_kg, difference in [
        (meridian, "MGC-2026-1014", "785", "1,500", "$7,150.00"),
        (altiplano, "ACT-2026-0918", "520", "960", "$3,850.00"),
        (altiplano, "ACT-2026-1016", "600", "1,140", "$4,860.00"),
    ]:
        fact, = [fact for fact in alert["explanation_facts"] if reference in fact and "quoted" in fact]
        assert f"{email_kg} kg quoted, {pdf_kg} kg billed ({difference} more)" in fact
        assert "quantity billed exceeds quantity quoted, check with supplier" in fact
    dashline, = [edge for edge in ranked if edge["counterparty"] == "dashline couriers"]
    assert dashline["type"] == "price_increase"
    assert ("billed spend increase, invoices have no parcel counts, so price vs volume cannot be separated"
            in dashline["explanation_facts"])


def test_larkhall_keeps_distinct_pattern_breaks_and_late_receipt_drift():
    ranked, _ = edges._edge_lists(load_transactions(), edges._empty_feedback())
    by_kind = {(edge["counterparty"], edge["type"]): edge for edge in ranked}
    for counterparty, driver, sign, pattern_tx, drift_tx in [
        ("pilgrim coffee house", "amount", 1, "202607-0062", "202609-0045"),
        ("tulse hill roost", "timing", -1, "202608-0049", "202610-0021"),
        ("little fern", "timing", -1, "202608-0044", "202610-0015"),
    ]:
        pattern = by_kind[counterparty, "pattern_break"]
        drift = by_kind[counterparty, "client_drift"]
        assert pattern["stats"]["driver"] == driver
        assert pattern["stats"]["trigger_z"] * sign > 0
        assert drift["stats"]["delay_days"] > 0
        assert pattern["stats"]["observed_through"] < drift["stats"]["signal_start"]
        assert set(pattern["stats"]["follow_up_ids"]) & set(drift["source_tx_ids"])
        assert f"lar-bank-{pattern_tx}" in pattern["source_tx_ids"]
        assert f"lar-bank-{drift_tx}" in drift["source_tx_ids"]
        assert "merged_pattern_break" not in drift["stats"]


def test_generalization_uses_exact_client_and_isolated_source_rows():
    assert load_client_transactions("marram_moth").empty
    frame = load_client_transactions("marram-moth")
    assert len(frame) == 262
    assert frame["source_file"].str.contains("/marram-moth/", regex=False).all()
    references = frame.set_index("tx_id")[["source_file", "source_row"]].to_dict("index")
    ranked = edges._rank_edges(frame, edges._empty_feedback())
    assert ranked
    for edge in ranked:
        for row in edge["stats"]["source_rows"]:
            assert references[row["tx_id"]] == {"source_file": row["file"], "source_row": row["row"]}


def test_pdf_source_locations_survive_loader_and_edge_output():
    frame = load_client_transactions("carter")
    assert len(frame) == 66 and frame["source_row"].isna().all()
    references = frame.set_index("tx_id")["source_ref"].to_dict()
    assert references["car-bank-202609-p1l01"] == {
        "file": "clients/carter/bank/2026-09.pdf", "page": 1, "line": 1,
    }
    ranked, insufficient = edges._edge_lists(frame, edges._empty_feedback())
    assert ranked or insufficient
    for edge in ranked + insufficient:
        assert edge["stats"]["source_rows"] == [
            {"tx_id": tx_id, **references[tx_id]} for tx_id in edge["source_tx_ids"]
        ]
