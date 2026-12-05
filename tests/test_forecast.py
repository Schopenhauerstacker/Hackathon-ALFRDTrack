import json
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pandas as pd
import pytest

from src import _supplier_payments, _tmp_data, backtest, forecast, plots


def transactions(*rows):
    return pd.DataFrame(rows, columns=["date", "amount", "counterparty"]).assign(
        tx_id=lambda frame: frame.index.map(str), description="",
    )


@pytest.fixture
def config(monkeypatch):
    settings = forecast._config()
    monkeypatch.setattr(forecast, "_config", lambda: settings)
    monkeypatch.setattr(backtest, "_config", lambda: settings)
    monkeypatch.setattr(plots, "_config", lambda: settings)
    return settings


def test_loader_filters_and_preserves_references(tmp_path, monkeypatch):
    dataset = tmp_path / _tmp_data.BANK_LINES
    dataset.parent.mkdir(parents=True)
    entry = {
        "id": "stable-id", "client": "larkhall", "date": "2026-09-01",
        "amount": -10.0, "description": "raw reference", "counterparty": "  SIP Coffee ",
        "source": {"file": "bank.csv", "row": 12},
    }
    dataset.write_text("\n".join(map(json.dumps, [entry, dict(entry, client="carter")])), encoding="utf-8")
    monkeypatch.setattr(_tmp_data, "ROOT", tmp_path)

    frame = _tmp_data.load_transactions()

    assert len(frame) == 1
    assert pd.api.types.is_datetime64_any_dtype(frame["date"])
    row = frame.iloc[0]
    assert row["tx_id"] == "stable-id"
    assert row["source_row"] == 12
    assert row["source_file"] == "bank.csv"
    assert row["counterparty"] == "sip coffee"
    assert row["description"] == "raw reference"
    assert row["amount"] == -10
    assert pd.isna(row["balance"])


def test_invoice_suffixes_do_not_split_counterparty_history(tmp_path, monkeypatch, config):
    dataset = tmp_path / _tmp_data.BANK_LINES
    dataset.parent.mkdir(parents=True)
    names = [
        "Bramble & Bean Coffee Lcr-1122", "Bramble & Bean Coffee Lcr-1137",
        "Bramble & Bean Coffee Lcr-1151", "Southbank Roaster Spar Srs-2026-06",
        "Southbank Roaster Spar Srs-2026-091", "Merton Hygiene Supplie Mhs-2026-06",
        "Merton Hygiene Supplie Mhs-2026-101", "Studio 54",
    ]
    rows = [
        dict(
            id=str(i), client="larkhall", date=date.date().isoformat(), amount=100,
            counterparty=name, description=name.upper(), source={"file": "bank.csv", "row": i},
        )
        for i, (date, name) in enumerate(zip(pd.date_range("2026-01-01", periods=len(names), freq="7D"), names))
    ]
    dataset.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
    monkeypatch.setattr(_tmp_data, "ROOT", tmp_path)

    frame = _tmp_data.load_transactions()

    assert frame["counterparty"].tolist() == [
        *(["bramble & bean coffee"] * 3), *(["southbank roaster spar"] * 2),
        *(["merton hygiene supplie"] * 2), "studio 54",
    ]
    assert frame["description"].tolist() == [name.upper() for name in names]
    patterns = forecast._fit_patterns(forecast._prepare(frame), config)
    assert [(p.counterparty, p.interval_days) for p in patterns] == [("bramble & bean coffee", 7)]


def test_delay_moves_the_minimum_and_other_scenarios_work(monkeypatch, config):
    frame = transactions(("2026-01-01", -10, "rent"), ("2026-01-05", -10, "rent"), ("2026-01-09", -10, "rent"))
    monkeypatch.setattr(forecast, "load_transactions", lambda: frame)
    config["forecast"].update(start_balance=100, horizon_days=8)

    assert forecast.simulate([]) == {
        "min_balance": 50.0, "min_date": "2026-01-17", "days_below_buffer": 0, "buffer": 15.0,
    }
    assert forecast.simulate([{"delay": {"counterparty": "RENT", "days": 2}}]) == {
        "min_balance": 60.0, "min_date": "2026-01-15", "days_below_buffer": 0, "buffer": 15.0,
    }
    config["forecast"]["buffer"] = 64
    result = forecast.forecast_balance(70, 8, [
        {"remove": {"counterparty": "rent"}},
        {"one_off": {"date": "2026-01-12", "amount": -7}},
        {"one_off": {"date": "2026-01-09", "amount": -100}},
    ])
    assert list(result) == ["date", "balance"]
    assert result["date"].tolist() == list(pd.date_range("2026-01-10", periods=8))
    assert result["balance"].tolist() == [70.0, 70.0, *([63.0] * 6)]
    assert forecast.simulate([{"delay": {"counterparty": "rent", "days": 2}}])["days_below_buffer"] == 3


def test_balance_anchors_use_reported_close_then_later_movements(monkeypatch, config):
    frame = transactions(
        ("2026-01-01", 50, "first"), ("2026-01-03", -7, "second"),
        ("2026-01-03", -2, "third"), ("2026-01-05", 12, "fourth"),
    ).assign(balance=[None, 90.0, None, None])
    monkeypatch.setattr(forecast, "load_transactions", lambda: frame)
    config["forecast"]["start_balance"] = 20

    balances = forecast._daily_balances(forecast._prepare(frame), 20)
    assert balances.tolist() == [70.0, 70.0, 88.0, 88.0, 100.0]
    assert forecast.forecast_balance(None, 2, None)["balance"].tolist() == [100.0, 100.0]
    assert forecast.forecast_balance(0, 1, None)["balance"].tolist() == [0.0]


def test_suffixed_counterparty_works_for_plot_delay_and_remove(monkeypatch, config, tmp_path):
    party = "peckham rye press"
    raw_party = "Peckham Rye Press Lcr-1235"
    frame = transactions(
        ("2026-01-01", 10, party), ("2026-01-05", 10, party), ("2026-01-09", 10, party),
    )
    monkeypatch.setattr(forecast, "load_transactions", lambda: frame)
    monkeypatch.setattr(plots, "load_transactions", lambda: frame)
    monkeypatch.setattr(plots, "OUTPUTS", tmp_path)

    assert plots.plot_pattern(raw_party) == str(tmp_path / "pattern_peckham_rye_press.png")
    delayed = forecast.forecast_balance(0, 6, [{"delay": {"counterparty": raw_party, "days": 2}}])
    removed = forecast.forecast_balance(0, 6, [{"remove": {"counterparty": raw_party}}])
    assert delayed["balance"].tolist() == [0.0, 0.0, 0.0, 0.0, 0.0, 10.0]
    assert removed["balance"].tolist() == [0.0] * 6


def test_fit_requires_distinct_dates_and_stable_intervals(config):
    history = transactions(
        ("2026-01-01", 10, "stable"), ("2026-01-01", 2, "stable"),
        ("2026-01-08", 14, "stable"), ("2026-01-15", 13, "stable"),
        ("2026-01-01", 10, "same day"), ("2026-01-01", 10, "same day"),
        ("2026-01-01", 10, "same day"),
        ("2026-01-01", 10, "unstable"), ("2026-01-02", 10, "unstable"),
        ("2026-01-15", 10, "unstable"),
    )

    patterns = forecast._fit_patterns(forecast._prepare(history), config)

    assert [(p.counterparty, p.interval_days, p.amount) for p in patterns] == [("stable", 7, 13.0)]


@pytest.mark.parametrize(
    ("gap", "recurring"),
    [(10, False), (24, False), (25, True), (30, True), (35, True), (36, False), (60, False)],
)
def test_two_dates_only_qualify_for_monthly_recurrence(monkeypatch, config, gap, recurring):
    start = pd.Timestamp("2026-01-01")
    interval = pd.Timedelta(days=gap)
    second = start + interval
    frame = transactions((start, -80, "supplier"), (second, -120, "supplier"))
    monkeypatch.setattr(forecast, "load_transactions", lambda: frame)

    patterns = forecast._fit_patterns(forecast._prepare(frame), config)
    projected = forecast.forecast_balance(1_000, gap, None)

    assert [(p.interval_days, p.amount) for p in patterns] == ([(gap, -100.0)] if recurring else [])
    assert projected.iloc[-1]["date"] == second + interval
    assert projected["balance"].tolist() == [1_000.0] * (gap - 1) + [900.0 if recurring else 1_000.0]


def test_two_monthly_net_flow_dates_must_have_the_same_direction(config):
    frame = transactions(("2026-01-01", -80, "supplier"), ("2026-01-31", 120, "supplier"))

    assert forecast._fit_patterns(forecast._prepare(frame), config) == []


def test_monthly_questions_use_only_two_payment_patterns_and_keep_actual_amounts(config):
    frame = transactions(
        ("2026-01-01", 90, "client"), ("2026-01-31", 110, "client"),
        ("2026-01-01", -1800, "supplier"), ("2026-01-01", -50, "supplier"),
        ("2026-01-31", -1850, "supplier"),
        ("2026-01-01", -100, "weekly"), ("2026-01-08", -100, "weekly"),
        ("2026-01-15", -100, "weekly"),
    )

    assert forecast.monthly_confirmation_questions(frame) == [
        "£90.00 from Client on 1 Jan 2026 and £110.00 on 31 Jan 2026. Is this a monthly payment?",
        "£1,850.00 to Supplier on 1 Jan 2026 and 31 Jan 2026. Is this a monthly payment?",
    ]


def test_one_off_cycle_payment_does_not_erase_rent_or_shift_its_anchor(config):
    rent_dates = ["2026-08-03", "2026-09-01", "2026-10-01", "2026-11-02"]
    dates_with_two_off_cycle_payments = [*rent_dates, "2026-08-15", "2026-09-20"]
    history = transactions(
        *((date, -2200, "rent") for date in rent_dates),
        ("2026-10-30", -180, "rent"),
        *((date, -30, "irregular") for date in dates_with_two_off_cycle_payments),
    )

    patterns = forecast._fit_patterns(forecast._prepare(history), config)

    assert len(patterns) == 1
    assert (patterns[0].counterparty, patterns[0].interval_days, patterns[0].amount) == ("rent", 30, -2200.0)
    assert patterns[0].last_date == pd.Timestamp("2026-11-02")


def test_backtest_scopes_training_reserves_final_holdout_and_scores_naive(monkeypatch, config):
    dates = pd.date_range("2026-01-01", periods=57)
    rows = [(date, 100, "weekly") for date in dates[::7]]
    rows += [(date, 5, "once" + str(i)) for i, date in enumerate(dates[15:])]
    frame = transactions(*rows)
    monkeypatch.setattr(backtest, "load_transactions", lambda: frame)
    config["backtest"].update(train_days=15, test_days=14, step_days=14, holdout_days=14)
    monitored = []

    def monitor_patterns(train):
        monitored.append(train["date"].max())
        return [{"type": "pattern_break", "counterparty": "retired"}]

    monkeypatch.setattr(backtest, "edges", SimpleNamespace(monitor_patterns=monitor_patterns))

    result = backtest.run_backtest()

    assert set(result) == {"folds", "mean", "std", "holdout"}
    assert len(result["folds"]) == 2
    first = result["folds"][0]
    assert set(first) == {"train_start", "train_end", "test_start", "test_end", *backtest.METRICS}
    assert first["train_end"] == "2026-01-15"
    assert first["test_start"] == "2026-01-16"
    assert result["folds"][-1]["test_end"] == "2026-02-12"
    assert result["holdout"]["test_start"] == "2026-02-13"
    assert result["holdout"]["test_end"] == "2026-02-26"
    assert monitored == list(pd.to_datetime(["2026-01-15", "2026-01-29", "2026-02-12"]))
    assert first["n_patterns"] == first["n_retired"] == 1
    assert first["flow_hit_rate_2d"] == 1.0
    assert first["mae_1d"] == 5
    assert first["skill_1d"] == pytest.approx(1 - 5 / ((14 * 5 + 2 * 100) / 14))
    assert first["mae_7d"] == 35
    assert first["skill_7d"] == pytest.approx(1 - 35 / 135)
    assert first["mae_14d"] == 70
    assert first["skill_14d"] == pytest.approx(1 - 70 / 270)
    assert backtest.backtest_summary() == {
        "mean_skill_7d": result["mean"]["skill_7d"],
        "mean_flow_hit_rate_2d": result["mean"]["flow_hit_rate_2d"],
        "n_folds": 2,
        "holdout_skill_7d": result["holdout"]["skill_7d"],
    }


def test_zero_naive_error_and_no_monitor_are_reported_as_null(monkeypatch, config):
    frame = transactions(("2026-01-01", 20, "one-off"), ("2026-02-16", 0, "last"))
    monkeypatch.setattr(backtest, "load_transactions", lambda: frame)
    monkeypatch.setattr(backtest, "edges", None)
    config["backtest"].update(train_days=19, test_days=14, step_days=14, holdout_days=14)

    result = backtest.run_backtest()

    assert result["mean"]["mae_1d"] == 0
    assert result["mean"]["skill_1d"] is None
    assert result["std"]["skill_7d"] is None
    assert result["holdout"]["flow_hit_rate_2d"] is None
    assert result["holdout"]["n_retired"] is None


def test_backtest_comparison_uses_net_non_recurring_amount_per_calendar_day(monkeypatch, config):
    dates = pd.date_range("2026-01-01", periods=57)
    rows = [(date, 100, "weekly") for date in dates[::7]]
    rows += [(dates[1], 90, "one-off credit"), (dates[2], -15, "one-off debit")]
    rows += [(date, 5, f"one-off {i}") for i, date in enumerate(dates[15:])]
    frame = transactions(*rows)
    monkeypatch.setattr(backtest, "load_transactions", lambda: frame)
    config["backtest"].update(train_days=15, test_days=14, step_days=14, holdout_days=14)

    contract_before = backtest.run_backtest()
    summary_before = backtest.backtest_summary()
    result = backtest.run_backtest_comparison()

    first = result["folds"][0]
    assert first["non_recurring_daily_average"] == 5
    for h in (1, 7, 14):
        assert first[f"mae_{h}d"] == 0
        assert first[f"skill_{h}d"] == 1
        contract_fold = contract_before["folds"][0]
        assert first[f"naive_mae_{h}d"] == pytest.approx(
            contract_fold[f"mae_{h}d"] / (1 - contract_fold[f"skill_{h}d"])
        )
    assert result["holdout"]["non_recurring_daily_average"] == 5
    assert backtest.run_backtest() == contract_before
    assert backtest.backtest_summary() == summary_before


def test_comparison_forecast_is_unchanged_when_unseen_holdout_flows_change(config):
    dates = pd.date_range("2026-01-01", periods=57)
    rows = [(date, 100, "weekly") for date in dates[::7]]
    rows += [(dates[30], 150, "one-off before holdout"), (dates[-1], 0, "endpoint")]
    history = forecast._prepare(transactions(*rows))
    changed = forecast._prepare(transactions(*rows, (dates[-3], -10000, "unseen")))
    config["backtest"].update(train_days=15, test_days=14, step_days=14, holdout_days=14)

    _, holdout = backtest._evaluate(history, config, include_comparison=True)
    _, modified = backtest._evaluate(changed, config, include_comparison=True)

    assert holdout.comparison["non_recurring_daily_average"] == modified.comparison["non_recurring_daily_average"] == 10
    assert holdout.balances["comparison"].equals(modified.balances["comparison"])
    assert not holdout.balances["actual"].equals(modified.balances["actual"])
    assert (holdout.balances["comparison"] - holdout.balances["balance"]).tolist() == list(range(10, 141, 10))


def test_idle_cash_can_be_disabled(monkeypatch, config):
    def unexpected_load():
        pytest.fail("Disabled cash optimization should not load transactions")

    monkeypatch.setattr(forecast, "load_transactions", unexpected_load)
    config["cash_optimization"]["enabled"] = False
    assert forecast.cash_optimization() == {
        "enabled": False, "ladder": [], "total_investable": 0.0,
        "total_estimated_annual_gain": 0.0, "total_horizon_gain": 0.0,
        "buffer": None, "buffer_rule": "disabled",
        "rate": forecast._config()["cash_optimization"]["rate"], "edge": None,
    }


@pytest.fixture
def enabled_cash(config):
    config["cash_optimization"]["enabled"] = True


@pytest.mark.usefixtures("enabled_cash")
@pytest.mark.parametrize(("balance", "investable"), [(10_000, 9_000), (990, 0)])
def test_idle_cash_ladder_on_flat_balance(monkeypatch, config, balance, investable):
    frame = transactions(("2026-01-01", balance, "initial deposit"))
    monkeypatch.setattr(forecast, "load_transactions", lambda: frame)
    fold_minima = [1_001, 1_000, 1_200]
    folds = [SimpleNamespace(balances=pd.DataFrame({"balance": [low, 1_500]})) for low in fold_minima]
    monkeypatch.setattr(backtest, "_recurring_backtest", lambda *_: ({"mean": {"mae_7d": 500}}, folds))
    config["forecast"]["start_balance"] = None
    config["forecast"]["buffer"] = 200
    config["cash_optimization"].update(rate=0.05, k=2, buffer_rule="backtest_mae_7d")

    result = forecast.cash_optimization()

    assert result["enabled"] is True
    assert result["buffer"] == 1_000
    assert result["buffer_rule"] == "backtest_mae_7d"
    assert [rung["horizon_days"] for rung in result["ladder"]] == [90, 30, 7]
    assert [rung["amount"] for rung in result["ladder"]] == [investable, 0, 0]
    assert result["total_investable"] == investable
    assert result["total_estimated_annual_gain"] == investable * 0.05
    assert result["total_horizon_gain"] == pytest.approx(investable * 0.05 * 90 / 365)
    edge = result["edge"]
    assert set(edge) == {
        "edge_id", "type", "counterparty", "amount_at_stake", "probability", "expected_value",
        "source_tx_ids", "stats", "explanation_facts", "status",
    }
    assert edge["type"] == "idle_cash"
    assert edge["amount_at_stake"] == result["total_estimated_annual_gain"]
    assert edge["probability"] == pytest.approx(2 / 3)
    assert edge["expected_value"] == pytest.approx(edge["probability"] * edge["amount_at_stake"])
    assert edge["source_tx_ids"] == []


@pytest.mark.usefixtures("enabled_cash")
@pytest.mark.parametrize(("current_balance", "investable"), [(600, 100), (400, 0)])
def test_idle_cash_does_not_invest_tomorrows_receipts(monkeypatch, config, current_balance, investable):
    frame = transactions(
        ("2026-01-01", 1_000, "receipts"), ("2026-01-08", 1_000, "receipts"),
        ("2026-01-15", 1_000, "receipts"), ("2026-01-21", 0, "balance marker"),
    ).assign(balance=[None, None, None, current_balance])
    monkeypatch.setattr(forecast, "load_transactions", lambda: frame)
    config["forecast"]["buffer"] = 500

    result = forecast.cash_optimization()

    assert result["buffer"] == 500
    assert [rung["min_balance"] for rung in result["ladder"]] == [current_balance + 1_000] * 3
    assert [rung["amount"] for rung in result["ladder"]] == [investable, 0, 0]
    assert result["total_investable"] == investable


@pytest.mark.usefixtures("enabled_cash")
def test_idle_cash_uses_fallback_buffer_and_ladders_different_amounts(monkeypatch, config):
    frame = transactions(
        ("2026-01-01", -100, "regular outflow"), ("2026-01-11", -100, "regular outflow"),
        ("2026-01-21", -100, "regular outflow"), ("2026-01-21", -25, "one-off"),
    )
    monkeypatch.setattr(forecast, "load_transactions", lambda: frame)
    config["forecast"].update(start_balance=3_025, buffer=500)
    config["cash_optimization"]["rate"] = 0.045

    result = forecast.cash_optimization()

    assert result["buffer_rule"] == "config_buffer"
    assert result["buffer"] == 500
    assert result["edge"]["stats"]["buffer_window_start"] is None
    assert [rung["min_balance"] for rung in result["ladder"]] == [1_800, 2_400, 2_700]
    assert [rung["amount"] for rung in result["ladder"]] == [1_300, 600, 300]
    assert result["total_investable"] == 2_200
    assert result["total_estimated_annual_gain"] == pytest.approx(99)
    for rung in result["ladder"]:
        assert rung["estimated_gain"] == pytest.approx(rung["amount"] * 0.045 * rung["horizon_days"] / 365)
    assert result["edge"]["source_tx_ids"] == ["0", "1", "2"]
    assert result["edge"]["probability"] == 0


@pytest.mark.usefixtures("enabled_cash")
def test_idle_cash_explains_when_forecast_minimum_is_below_buffer(monkeypatch, config):
    frame = transactions(
        ("2026-01-01", -100, "weekly bill"), ("2026-01-08", -100, "weekly bill"),
        ("2026-01-15", -100, "weekly bill"),
    )
    monkeypatch.setattr(forecast, "load_transactions", lambda: frame)
    config["forecast"].update(start_balance=850, buffer=500)

    result = forecast.cash_optimization()

    assert result["total_investable"] == 0
    assert result["edge"]["explanation_facts"][0] == (
        "£0.00 is investable because the 7-day forecast minimum of £450.00 does not exceed the £500.00 buffer."
    )


@pytest.mark.usefixtures("enabled_cash")
def test_idle_cash_uses_monthly_outflow_if_mae_is_not_finite(monkeypatch, config):
    monkeypatch.setattr(forecast, "load_transactions", lambda: transactions(("2026-01-01", -40, "cost")))
    monkeypatch.setattr(backtest, "_recurring_backtest", lambda *_: ({"mean": {"mae_7d": float("nan")}}, [object()]))
    config["forecast"].update(start_balance=120, buffer=None)
    config["cash_optimization"]["buffer_rule"] = "backtest_mae_7d"

    result = forecast.cash_optimization()

    assert result["buffer_rule"] == "half_avg_monthly_outflow"
    assert result["buffer"] == 20
    assert result["total_investable"] == 60
    assert result["edge"]["stats"]["mae_7d"] is None


def test_idle_cash_uses_worst_complete_30_day_net_outflow(monkeypatch, config):
    frame = transactions(
        ("2026-01-01", 800, "receipt"), ("2026-01-03", 200, "other receipt"),
        ("2026-01-04", -700, "supplier"), ("2026-01-04", 50, "refund"),
        ("2026-01-31", 100, "client"), ("2026-02-02", -800, "rent"),
        ("2026-02-03", 200, "customer"), ("2026-02-05", 800, "late receipt"),
    )
    monkeypatch.setattr(forecast, "load_transactions", lambda: frame)

    result = forecast.cash_optimization()

    assert result["buffer"] == 1_350.0
    assert result["buffer_rule"] == "rolling_30d_max_outflow"
    assert result["edge"]["stats"]["buffer_window_start"] == "2026-01-04"
    assert result["edge"]["stats"]["buffer_window_end"] == "2026-02-02"


def test_supplier_payment_timing_matches_each_eligible_debit_once(monkeypatch):
    invoices = [
        _supplier_payments.SupplierInvoice(
            invoice_id, "Supplier Ltd", date(2026, 1, day), date(2026, 1, due),
            Decimal(amount), "GBP", f"{invoice_id}.pdf",
        )
        for invoice_id, day, due, amount in [
            ("A", 5, 15, "100.00"), ("B", 6, 10, "100.00"),
            ("C", 7, 18, "100.00"), ("D", 8, 20, "75.00"), ("E", 9, 20, "50.00"),
        ]
    ]
    frame = transactions(
        ("2026-01-13", -100, "supplier ltd"),
        ("2026-01-08", -100, "  SUPPLIER   LTD "),
        ("2026-01-08", -100, "other supplier"),
        ("2026-01-09", -100.01, "supplier ltd"),
        ("2026-01-08", 100, "supplier ltd"),
        ("2026-01-02", -75, "supplier ltd"),
    ).assign(source_file="bank.csv", source_row=lambda frame: frame.index + 2)
    monkeypatch.setattr(forecast, "load_supplier_invoices", lambda _: list(reversed(invoices)))
    monkeypatch.setattr(forecast, "load_transactions", lambda: frame)

    supplier, = forecast.supplier_payment_timing()["suppliers"]

    assert supplier["matched_count"] == 2
    assert supplier["average_days_from_due"] == -2
    assert [
        (m["invoice_id"], m["bank_line_id"], m["invoice_source_file"], m["bank_source_file"],
         m["bank_source_row"], m["invoice_date"], m["due_date"], m["payment_date"],
         m["days_from_due"], m["amount"])
        for m in supplier["matches"]
    ] == [
        ("A", "1", "A.pdf", "bank.csv", 3, "2026-01-05", "2026-01-15", "2026-01-08", -7, 100),
        ("B", "0", "B.pdf", "bank.csv", 2, "2026-01-06", "2026-01-10", "2026-01-13", 3, 100),
    ]
    assert [(m["invoice_id"], m["reason"]) for m in supplier["unmatched_invoices"]] == [
        ("C", "All eligible debits already matched to other invoices"),
        ("D", "Same-supplier exact debits precede the invoice date"),
        ("E", "No same-supplier debit in the same currency for the exact amount"),
    ]


def test_supplier_payment_timing_prioritizes_references_and_skips_other_invoice_debits(monkeypatch):
    invoices = [
        _supplier_payments.SupplierInvoice(
            invoice_id, "Pressmark Packaging Ltd", date(2026, 6, day), date(2026, 7, 10),
            Decimal(amount), "GBP", f"{invoice_id}.pdf",
        )
        for invoice_id, day, amount in [
            ("PM-2026-0601", 1, "1092.00"),
            ("PM-2026-0610", 10, "1092.00"),
            ("PM-2026-0620", 20, "500.00"),
        ]
    ]
    frame = transactions(
        ("2026-06-11", -1092, "pressmark packaging ltd"),
        ("2026-07-02", -1092, "pressmark packaging ltd"),
        ("2026-07-03", -1092, "pressmark packaging ltd"),
        ("2026-07-04", -500, "pressmark packaging ltd"),
    ).assign(
        description=["Pressmark PM-2026-0514", "Pressmark", "Pressmark", "Pressmark PM-2026-06201"],
        reference=[None, "[pm-2026-0610]", None, None],
        source_file="bank.csv", source_row=lambda frame: frame.index + 2,
    )
    monkeypatch.setattr(forecast, "load_supplier_invoices", lambda _: invoices)
    monkeypatch.setattr(forecast, "load_transactions", lambda: frame)

    supplier, = forecast.supplier_payment_timing()["suppliers"]

    assert [(m["invoice_id"], m["bank_line_id"], m["days_from_due"]) for m in supplier["matches"]] == [
        ("PM-2026-0601", "2", -7),
        ("PM-2026-0610", "1", -8),
    ]
    assert [(m["invoice_id"], m["reason"]) for m in supplier["unmatched_invoices"]] == [
        ("PM-2026-0620", "Eligible amount and date, but all debits reference other invoices"),
    ]


def test_idle_cash_backtest_decision_cannot_see_future_flows_or_balances(monkeypatch, config):
    frame = transactions(
        ("2026-01-01", -100, "rent"), ("2026-01-08", -100, "rent"),
        ("2026-01-15", -100, "rent"), ("2026-01-30", 0, "marker"), ("2026-02-06", 0, "marker"),
    ).assign(balance=float("nan"))
    shock = transactions(("2026-01-31", -10_000, "rent")).assign(balance=-50_000)
    config["forecast"]["start_balance"] = 1_000
    monkeypatch.setattr(backtest, "load_transactions", lambda: frame)
    before, = backtest.backtest_idle_cash()["decisions"]
    monkeypatch.setattr(backtest, "load_transactions", lambda: pd.concat([shock, frame], ignore_index=True))
    after, = backtest.backtest_idle_cash()["decisions"]

    for key in ("date", "buffer", "balance_at_decision", "forecast_balances", "amount_invested", "interest"):
        assert before[key] == after[key]
    assert after["date"] == "2026-01-30"
    assert after["buffer"] == 300
    assert after["forecast_balances"] == [700, 700, 700, 700, 700, 600, 600]
    assert after["amount_invested"] == 300
    assert after["min_available_balance"] == -50_300
    assert after["below_zero_dates"][0] == "2026-01-31"


def test_flow_hits_match_counterparty_and_sign_and_never_reuse_actual():
    flows = [(pd.Timestamp(date), party, amount) for date, party, amount in [
        ("2026-01-01", "payee", 1), ("2026-01-03", "payee", 1), ("2026-01-04", "other", 1),
    ]]
    actual = forecast._prepare(transactions(("2026-01-02", 1, "payee"), ("2026-01-04", -1, "other")))

    assert backtest._flow_hit_rate(flows, actual, 2) == pytest.approx(1 / 3)


def test_chart_functions_write_pngs(monkeypatch, config, tmp_path):
    frame = transactions(*[(date, 100, "weekly") for date in pd.date_range("2026-01-01", periods=15, freq="7D")])
    monkeypatch.setattr(plots, "load_transactions", lambda: frame)
    monkeypatch.setattr(plots, "OUTPUTS", tmp_path)
    config["backtest"].update(train_days=28, test_days=14, step_days=14, holdout_days=14)

    assert plots.plot_pattern("WEEKLY") == str(tmp_path / "pattern_weekly.png")
    assert plots.plot_backtest() == str(tmp_path / "backtest.png")
    for image in tmp_path.glob("*.png"):
        assert image.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
