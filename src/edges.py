import argparse
import hashlib
import json
from collections import deque
from dataclasses import dataclass

import numpy as np
import pandas as pd
import yaml

from .data import DEFAULT_CLIENT, ROOT, _normalize_counterparty, load_client_transactions, load_transactions


CONFIG_PATH = ROOT / "config.yaml"
FEEDBACK_PATH = ROOT / "data" / "feedback.json"
DAY = pd.Timedelta(days=1)


@dataclass
class Profile:
    source_ids: list[str]
    median_amount: float
    mad_amount: float
    sigma_amount: float
    median_interval: float
    mad_interval: float
    sigma_interval: float
    usual_day: float
    monthly: bool

    def expected_date(self, previous, interval=None):
        return _expected_date(previous, self.median_interval, self.usual_day, self.monthly, interval)


def _expected_date(previous, median_interval, usual_day, monthly, interval=None):
    if monthly and interval is None:
        expected = previous + pd.DateOffset(months=1)
        return expected.replace(day=min(round(usual_day), expected.days_in_month))
    return previous + (median_interval if interval is None else interval) * DAY


def _mad(values, center):
    return float(np.median(np.abs(values - center)))


def _profile(history, cfg):
    ids = history["ids"].sum() if not history.empty else []
    if len(ids) < cfg["min_occurrences"] or len(history) < 2:
        return None
    amounts = history["amount"].to_numpy()
    intervals = np.diff(history.index) / np.timedelta64(1, "D")
    median_amount = float(np.median(amounts))
    median_interval = float(np.median(intervals))
    mad_amount = _mad(amounts, median_amount)
    mad_interval = _mad(intervals, median_interval)
    months = history.index.to_period("M").asi8
    return Profile(
        ids, median_amount, mad_amount,
        max(cfg["mad_scale"] * mad_amount, cfg["sigma_floor_amount_pct"] * median_amount),
        median_interval, mad_interval,
        max(cfg["mad_scale"] * mad_interval, cfg["sigma_floor_days"]),
        float(np.median(history.index.day)), bool(np.all(np.diff(months) == 1)),
    )


def _profile_stats(profile):
    return {
        "median_amount": profile.median_amount, "mad_amount": profile.mad_amount,
        "sigma_eff_amount": profile.sigma_amount, "median_interval": profile.median_interval,
        "mad_interval": profile.mad_interval, "sigma_eff_days": profile.sigma_interval,
        "usual_day_of_month": profile.usual_day, "monthly_schedule": profile.monthly,
        "baseline_transactions": len(profile.source_ids),
    }


def _edge(kind, counterparty, stake, profile, observed_ids, facts, **stats):
    ids = list(dict.fromkeys([*profile.source_ids, *observed_ids]))
    identity = json.dumps([kind, counterparty, ids], separators=(",", ":"))
    return {
        "edge_id": hashlib.sha256(identity.encode()).hexdigest()[:20],
        "type": kind,
        "counterparty": counterparty,
        "amount_at_stake": float(stake),
        "source_tx_ids": ids,
        "stats": {**_profile_stats(profile), **stats},
        "explanation_facts": facts,
        "status": "open",
    }


def _daily_totals(group):
    return group.assign(amount=group["amount"].abs()).groupby("date").agg(
        amount=("amount", "sum"), ids=("tx_id", list),
    )


def _duplicates(cp, payments, profiling, cfg):
    window = profiling["rolling_window_days"] * DAY
    dates = payments["date"]
    for i, latest in enumerate(payments.itertuples(index=False)):
        cutoff = latest.date - cfg["max_gap_days"] * DAY
        start = dates.searchsorted(cutoff, side="right")
        for j in reversed(range(start, i)):
            earlier = payments.iloc[j]
            amount = abs(latest.amount)
            relative_difference = abs(amount - abs(earlier.amount)) / abs(earlier.amount)
            if relative_difference > cfg["amount_tolerance_pct"]:
                continue
            baseline_start = dates.searchsorted(earlier.date - window)
            profile = _profile(_daily_totals(payments.iloc[baseline_start:j + 1]), profiling)
            prior_end = dates.searchsorted(earlier.date)
            if profile is None and prior_end:
                prior_date = dates.iloc[prior_end - 1]
                baseline_start = dates.searchsorted(prior_date - window)
                profile = _profile(_daily_totals(payments.iloc[baseline_start:prior_end]), profiling)
            if profile is None or profile.median_interval <= cfg["min_median_interval_days"]:
                continue
            gap = int((latest.date - earlier.date).days)
            yield _edge(
                "duplicate", cp, amount,
                profile, [earlier.tx_id, latest.tx_id], [
                    f"Payments of £{abs(earlier.amount):.2f} and £{amount:.2f} posted {gap} days apart.",
                    f"Past payments were typically {profile.median_interval:g} days apart.",
                ], gap_days=gap, relative_amount_difference=relative_difference,
                observed_through=latest.date.date().isoformat(),
            )
            break


def _price_increase(cp, date, latest, profile, cfg):
    if profile is None:
        return None
    increase = latest.amount - profile.median_amount
    increase_pct = increase / profile.median_amount
    if increase_pct <= cfg["min_increase_pct"]:
        return None
    stake = increase * 365 / profile.median_interval
    notes = cfg.get("billed_spend_notes", {})
    return _edge(
        "price_increase", cp, stake, profile, latest.ids, [
            f"Outflow on {date.date()} was £{latest.amount:.2f}, versus a median of £{profile.median_amount:.2f}.",
            f"At the observed cadence, the {increase_pct:.1%} increase adds £{stake:.2f} annually.",
            *(notes[tx_id] for tx_id in latest.ids if tx_id in notes),
        ], latest_amount=float(latest.amount), increase_pct=increase_pct,
        observed_through=date.date().isoformat(),
    )


def _matched_invoices(group, invoices):
    return [(row, invoices[row.tx_id]) for row in group.itertuples(index=False) if row.tx_id in invoices]


def _verified_price(cp, profile, previous_match, latest_match, cash_alert):
    previous, baseline = previous_match
    latest, current = latest_match
    delta = current["usd_per_kg"] - baseline["usd_per_kg"]
    rejected = delta <= 0
    if rejected and cash_alert is None:
        return None
    fx = abs(latest.amount) / (current["kg"] * current["usd_per_kg"])
    stake = 0.0 if rejected else delta * current["kg"] * fx * 12
    if rejected:
        if delta == 0:
            rate = f"at a constant ${current['usd_per_kg']:.2f}/kg"
        else:
            rate = f"as the unit rate fell from ${baseline['usd_per_kg']:.2f} to ${current['usd_per_kg']:.2f}/kg"
        facts = [f"Rejected after invoice verification: volume changed from {baseline['kg']:,} to "
                 f"{current['kg']:,} kg {rate}."]
    else:
        facts = [
            f"{current['reference']} bills ${current['usd_per_kg']:.2f}/kg versus "
            f"${baseline['usd_per_kg']:.2f}/kg on {baseline['reference']}.",
            f"Annualized unit-price stake: ${delta:.2f}/kg × {current['kg']:,} kg/month × "
            f"£{fx:.6f}/USD × 12 = £{stake:,.2f}.",
        ]
        if "mix_note" in current:
            facts.append(current["mix_note"])
    for invoice in (baseline, current):
        if invoice.get("quoted_kg", invoice["kg"]) < invoice["kg"]:
            difference = invoice["kg"] * invoice["usd_per_kg"] - invoice["quoted_usd"]
            facts.append(f"{invoice['reference']}: {invoice['quoted_kg']:,} kg quoted, {invoice['kg']:,} kg billed "
                         f"(${difference:,.2f} more); quantity billed exceeds quantity quoted, check with supplier.")
    edge = _edge(
        "price_increase", cp, stake, profile, [previous.tx_id, latest.tx_id], facts,
        observed_through=latest.date.date().isoformat(), unit_price_baseline=baseline["usd_per_kg"],
        unit_price_usd=current["usd_per_kg"], quantity_kg=current["kg"], settlement_gbp_per_usd=fx,
        invoice_references=[baseline["reference"], current["reference"]],
    )
    if rejected:
        edge["status"] = "dismissed"
    return edge


def _client_drift(cp, daily, profiles, cfg):
    result = None
    cusum = 0.0
    ids, z_history = [], []
    for i in range(1, len(daily)):
        date = daily.index[i]
        if not cusum:
            profile = profiles[date]
            if profile is None:
                continue
            expected = daily.index[i - 1]
            signal_start = date
            ids, z_history = [], []
        expected = profile.expected_date(expected)
        delay = (date - expected) / DAY
        delay_z = max(0.0, delay / profile.sigma_interval)
        previous_cusum = cusum
        cusum = max(0.0, cusum + abs(delay_z) - cfg["cusum_delta"])
        ids.extend(daily.iloc[i].ids)
        z_history.append(float(delay_z))
        if previous_cusum <= cfg["cusum_threshold"] < cusum:
            result = _edge(
                "client_drift", cp, profile.median_amount, profile, ids, [
                    f"The receipt on {date.date()} arrived {delay:g} days after the baseline schedule.",
                    f"The late-payment CUSUM reached {cusum:.2f}; the typical receipt is £{profile.median_amount:.2f}.",
                ], delay_days=float(delay), cusum=float(cusum), z_history=z_history.copy(),
                signal_start=signal_start.date().isoformat(), observed_through=date.date().isoformat(),
            )
    return result


def _combined_signal(daily, i, stats, cfg):
    start = i - cfg["frequency_lookback"]
    if start < 0:
        return None
    date, previous = daily.index[i], daily.index[i - 1]
    expected = _expected_date(previous, stats["median_interval"], stats["usual_day_of_month"],
                              stats["monthly_schedule"])
    recent_gaps = np.diff(daily.index[start:i + 1]) / np.timedelta64(1, "D")
    z = {
        "amount": float((daily.iloc[i].amount - stats["median_amount"]) / stats["sigma_eff_amount"]),
        "delay": float((date - expected) / DAY / stats["sigma_eff_days"]),
        "frequency": float((recent_gaps.mean() - stats["median_interval"]) / stats["sigma_eff_days"]),
    }
    score = sum(cfg["weights"][key] * abs(value) for key, value in z.items())
    return z, score


def _combined_drift(cp, daily, profile, cfg):
    if profile is None:
        return None
    i = len(daily) - 1
    signal = _combined_signal(daily, i, _profile_stats(profile), cfg)
    if signal is None:
        return None
    z, score = signal
    if max(map(abs, z.values())) > cfg["z_threshold"] or score <= cfg["score_threshold"]:
        return None
    ids = daily["ids"].iloc[-(cfg["frequency_lookback"] + 1):].sum()
    return _edge(
        "combined_drift", cp, profile.median_amount, profile, ids, [
            f"On {daily.index[i].date()}, the combined amount, delay and frequency score was {score:.2f}.",
            f"The z-scores were {z['amount']:+.2f} for amount, {z['delay']:+.2f} for delay and "
            f"{z['frequency']:+.2f} for frequency; none exceeded {cfg['z_threshold']:g} in magnitude.",
        ], z_scores=z, combined_score=score, observed_through=daily.index[i].date().isoformat(),
    )


def _pattern_break(cp, daily, profiles, as_of, config, adjustment):
    cfg = config["pattern_monitor"]
    cusum_cfg = config["detectors"]["client_drift"]
    recent = deque(maxlen=cfg["watch_lookback"])
    state = "active"
    cusum = 0.0
    contributing = 0
    ids = []
    profile = None
    scheduled = None
    interval = None
    catch_up = False
    rearm_on = None
    rearm_includes_posting = False

    def observe(date, z, tx_ids, driver, previous, expected):
        nonlocal state, cusum, contributing
        missing = driver == "missing"
        recent.append((float(z), missing, date))
        ids.extend(tx_ids)
        cusum = max(0.0, cusum + abs(z) - cusum_cfg["cusum_delta"])
        if abs(z) > cusum_cfg["cusum_delta"]:
            contributing += 1
        elif contributing == 1 or not cusum:
            cusum = 0.0
            contributing = 0

        deviations = sum(abs(value) > cfg["watch_z"] or absent for value, absent, _ in recent)
        sharp = any(abs(value) > cfg["sharp_break_z"] for value, _, _ in recent)
        if deviations > 1 and (sharp or deviations >= cfg["watch_deviations"]):
            state = "retired"
        elif contributing > 1 and cusum > cusum_cfg["cusum_threshold"]:
            state = "retired"
        else:
            state = "watch" if deviations else "active"
        if state != "retired":
            return None
        evidence = (
            f"A scheduled payment was still absent on {date.date()}." if missing
            else f"The payment on {date.date()} deviated by {abs(z):.2f} effective standard deviations."
        )
        return _edge(
            "pattern_break", cp, profile.median_amount,
            profile, ids, [
                evidence,
                f"The pattern retired after {deviations} recent watch deviations with CUSUM {cusum:.2f}.",
                f"The baseline was £{profile.median_amount:.2f} every {interval or profile.median_interval:g} days.",
            ], pattern_state=state, z_history=[value for value, _, _ in recent],
            cusum=float(cusum), missing_payments=sum(absent for _, absent, _ in recent),
            signal_start=next((when for value, absent, when in recent
                               if absent or abs(value) > cusum_cfg["cusum_delta"]), date).date().isoformat(),
            observed_through=date.date().isoformat(), interval_override=interval,
            interval_anchor=previous.date().isoformat(), driver=driver, trigger_z=float(z),
            expected_on=expected.isoformat(),
        )

    for i in range(1, len(daily) + 1):
        previous = daily.index[i - 1]
        terminal = i == len(daily)
        date = as_of if terminal else daily.index[i]
        if rearm_on is not None:
            if date < rearm_on or (date == rearm_on and (terminal or not rearm_includes_posting)):
                continue
            rearm_on = None
            state, scheduled, cusum = "active", None, 0.0
            catch_up = False
            recent.clear()
        next_interval = (adjustment["interval_days"] if adjustment and
                         previous >= pd.Timestamp(adjustment["from_date"]) else None)
        if next_interval != interval:
            interval = next_interval
            state, scheduled, cusum = "active", None, 0.0
            catch_up = False
            recent.clear()
        if state == "active" and not cusum:
            profile = profiles[None if terminal else date]
            ids, cusum, contributing = [], 0.0, 0
            scheduled = None
        if profile is None:
            continue
        expected = scheduled if scheduled is not None else profile.expected_date(previous, interval)
        grace = cfg["missing_payment_sigma"] * profile.sigma_interval * DAY
        next_expected = profile.expected_date(expected, interval)
        skipped = False
        # Two postings by the newer slot's deadline fill both slots, one of them late.
        next_is_regular = (i + 1 < len(daily) and date >= next_expected and
                           daily.index[i + 1] <= next_expected + grace)
        while date > expected + grace and (terminal or date >= next_expected):
            if next_is_regular:
                break
            edge = observe(expected + grace, cfg["missing_payment_sigma"], [], "missing", previous, expected)
            if edge:
                rearm_on = _audit_follow_up(edge, daily, config)
                if rearm_on is None:
                    return edge
                rearm_includes_posting = False
                break
            skipped = True
            expected = next_expected
            next_expected = profile.expected_date(expected, interval)
        if not terminal and rearm_on is None:
            row = daily.iloc[i]
            time_z = 0.0 if catch_up else (date - expected) / DAY / profile.sigma_interval
            amount_z = (row.amount - profile.median_amount) / profile.sigma_amount
            driver, z = ("timing", time_z) if abs(time_z) >= abs(amount_z) else ("amount", amount_z)
            edge = observe(date, z, row.ids, driver, previous, expected)
            if edge:
                rearm_on = _audit_follow_up(edge, daily, config)
                if rearm_on is None:
                    return edge
                rearm_includes_posting = driver == "amount"
            scheduled = profile.expected_date(date, interval) if skipped else next_expected
            catch_up = next_is_regular
    return None


def _follow_up(edge, daily, limit, watch_z, drift_z, after=None):
    stats = edge["stats"]
    cutoff = pd.Timestamp(stats["observed_through"])
    if after is not None:
        cutoff = max(cutoff, after)
    future = daily.loc[daily.index > cutoff].head(limit)
    if future.empty:
        return [], future
    if edge["type"] == "client_drift":
        driver = "interval"
    else:
        driver = stats["driver"]
    if driver == "timing":
        expected = pd.Timestamp(stats["expected_on"])
        dates = daily.index[(daily.index > pd.Timestamp(stats["observed_through"])) &
                            (daily.index <= future.index[-1])]
        timing = {}
        schedule = (stats["median_interval"], stats["usual_day_of_month"],
                    stats["monthly_schedule"], stats["interval_override"])
        for date in dates:
            expected = _expected_date(expected, *schedule)
            next_expected = _expected_date(expected, *schedule)
            while date >= next_expected:
                expected, next_expected = next_expected, _expected_date(next_expected, *schedule)
            if date > cutoff:
                timing[date] = (date - expected) / DAY / stats["sigma_eff_days"]
        confirmed = pd.Series(timing).reindex(future.index) * np.sign(stats["trigger_z"]) > watch_z
    elif driver == "amount":
        z = (future["amount"] - stats["median_amount"]) / stats["sigma_eff_amount"]
        confirmed = z * np.sign(stats["trigger_z"]) > watch_z
    else:
        intervals = daily.index.to_series().diff() / DAY
        baseline = stats.get("interval_override") or stats["median_interval"]
        z = (intervals.reindex(future.index) - baseline) / stats["sigma_eff_days"]
        confirmed = z > (drift_z if driver == "interval" else watch_z)
    return confirmed.tolist(), future


def _audit_follow_up(edge, daily, config):
    monitor = config["pattern_monitor"]
    continued, future = _follow_up(edge, daily, monitor["watch_deviations"], monitor["watch_z"],
                                   config["detectors"]["client_drift"]["follow_up_drift_z"])
    if False in continued:
        return future.index[continued.index(False)]
    if continued:
        ids = future["ids"].sum()
        edge["stats"]["follow_up_ids"] = ids
        edge["stats"]["follow_up_through"] = future.index[-1].date().isoformat()
        edge["source_tx_ids"] = list(dict.fromkeys([*edge["source_tx_ids"], *ids]))
    return None


def _screen_edges(edges, daily, config):
    return [edge for edge in edges if (edge["status"] == "dismissed"
            or edge["amount_at_stake"] >= config["min_amount_at_stake"])
            and (edge["type"] != "client_drift" or _audit_follow_up(edge, daily, config) is None)]


def _same_change(pattern, primary):
    observed, trigger = pattern["stats"], primary["stats"]
    if primary["type"] == "price_increase":
        same_kind = observed["driver"] == "amount" and observed["trigger_z"] > 0
    else:
        same_kind = observed["driver"] == "missing" or (
            observed["driver"] == "timing" and observed["trigger_z"] > 0
        )
    return same_kind and max(
        observed.get("signal_start", observed["observed_through"]),
        trigger.get("signal_start", trigger["observed_through"]),
    ) <= min(
        observed.get("follow_up_through", observed["observed_through"]),
        trigger.get("follow_up_through", trigger["observed_through"]),
    )


def _merge_pattern_breaks(edges):
    primaries = {(edge["counterparty"], edge["stats"]["direction"]): edge for edge in edges
                 if edge["type"] in {"client_drift", "price_increase"}}
    visible = []
    for edge in edges:
        primary = primaries.get((edge["counterparty"], edge["stats"]["direction"]))
        if edge["type"] != "pattern_break" or primary is None or not _same_change(edge, primary):
            visible.append(edge)
            continue
        _merge_evidence(primary, edge)
        primary["explanation_facts"].append("The recurring payment pattern also retired.")
    return visible


def _merge_evidence(primary, secondary):
    primary["stats"][f"merged_{secondary['type']}"] = secondary["stats"]
    primary["source_tx_ids"] = list(dict.fromkeys([*primary["source_tx_ids"], *secondary["source_tx_ids"]]))
    if "source_rows" in secondary["stats"]:
        rows = [*primary["stats"]["source_rows"], *secondary["stats"]["source_rows"]]
        primary["stats"]["source_rows"] = list({row["tx_id"]: row for row in rows}.values())


def _merge_invoice_price_evidence(edges):
    verified_prices = {(edge["counterparty"], edge["stats"]["observed_through"]): edge for edge in edges
                       if edge["type"] == "price_increase"
                       and "unit_price_usd" in edge["stats"]}
    visible = []
    for edge in edges:
        key = (edge["counterparty"], edge["stats"]["observed_through"])
        if (edge["type"] == "combined_drift" and edge["stats"]["direction"] == "outflow"
                and (primary := verified_prices.get(key)) is not None):
            _merge_evidence(primary, edge)
            primary["explanation_facts"].append(edge["explanation_facts"][0])
        else:
            visible.append(edge)
    return visible


def _lead_lag(inflows, outflows, cfg):
    max_lag = cfg["max_lag_days"] * DAY
    minimum = cfg["min_occurrences"]
    if len(inflows) < minimum or len(outflows) < minimum:
        return None
    outgoing = outflows.loc[outflows.index > inflows.index[0]]
    incoming = inflows.loc[inflows.index >= outflows.index[0] - max_lag]
    if len(incoming) < minimum or len(outgoing) < minimum:
        return None

    pairs = {}
    for date, row in outgoing.iterrows():
        i = incoming.index.searchsorted(date) - 1
        if i >= 0:
            lag = date - incoming.index[i]
            if lag <= max_lag:
                pairs.setdefault(i, (float(lag / DAY), row.amount, row.ids))
    if len(pairs) < minimum or len(pairs) / max(len(incoming), len(outgoing)) < cfg["min_match_share"]:
        return None
    lags = [pair[0] for pair in pairs.values()]
    deviation = float(np.std(lags))
    if deviation > cfg["max_lag_std_days"]:
        return None
    ids = [tx_id for i, (_, _, outgoing_ids) in pairs.items()
           for tx_id in [*incoming.iloc[i].ids, *outgoing_ids]]
    return float(np.median(lags)), deviation, float(np.median([pair[1] for pair in pairs.values()])), ids, len(pairs)


def _cash_chain_risks(flows, profiles, drift_edges, as_of, config):
    cfg = config["detectors"]["cash_chain_risk"]
    grace_sigma = config["pattern_monitor"]["missing_payment_sigma"]
    drift_z = config["detectors"]["client_drift"]["follow_up_drift_z"]
    outgoing = {cp: flow for (cp, outflow), flow in flows.items() if outflow}
    for (lead, outflow), inflows in flows.items():
        if outflow or profiles[lead, outflow] is None:
            continue
        profile = profiles[lead, outflow]
        x_last = inflows.index[-1]
        x_due = profile.expected_date(x_last)
        missing = as_of > x_due + grace_sigma * profile.sigma_interval * DAY
        drifting = lead in drift_edges and (
            pd.Timestamp(drift_edges[lead]["stats"]["observed_through"]) == x_last
            or (x_last - inflows.index[-2]) / DAY > profile.median_interval + drift_z * profile.sigma_interval
        )
        if not (missing or drifting):
            continue
        for payee, outflows in outgoing.items():
            if payee == lead:
                continue
            link = _lead_lag(inflows, outflows.loc[outflows.index < x_due], cfg)
            if link is None:
                continue
            lag, dispersion, stake, ids, occurrences = link
            due = x_due + lag * DAY
            expired = as_of > due + cfg["max_overdue_intervals"] * profile.median_interval * DAY
            settled = (outflows.index >= due - cfg["max_lag_std_days"] * DAY).any()
            if stake < config["min_amount_at_stake"] or expired or settled:
                continue
            evidence = (
                f"The {lead} inflow expected around {x_due.date()} has not posted."
                if missing else f"Recent {lead} inflows have drifted; the next is due around {x_due.date()}."
            )
            yield _edge(
                "cash_chain_risk", payee, stake, profile,
                [*ids, *drift_edges.get(lead, {}).get("source_tx_ids", [])], [
                    f"{occurrences} historical payments to {payee} followed {lead} inflows by a median of {lag:g} days.",
                    evidence,
                    f"The next £{stake:.2f} payment to {payee} is at risk around {due.date()}; the timing link does not prove dependency.",
                ], direction="outflow", lead_counterparty=lead, lag_days=lag, lag_std_days=dispersion,
                linked_occurrences=occurrences, expected_inflow_on=x_due.date().isoformat(),
                outflow_due_on=due.date().isoformat(), observed_through=as_of.date().isoformat(),
            )


def _detect(frame, config, intervals):
    edges = []
    if frame.empty:
        return edges
    as_of = frame["date"].max()
    cfg = config["profiling"]
    window = cfg["rolling_window_days"] * DAY
    detectors = config["detectors"]
    flows, latest_profiles, drift_edges = {}, {}, {}
    for (cp, outflow), group in frame[frame["amount"].ne(0)].groupby(
        ["counterparty", frame["amount"].lt(0)]
    ):
        group = group.sort_values(["date", "tx_id"])
        daily = _daily_totals(group)
        profiles = {}
        # Compare the new posting with the rolling profile available before it arrived.
        profile = None
        for date in daily.index:
            profiles[date] = profile
            profile = _profile(daily[(daily.index >= date - window) & (daily.index <= date)], cfg)
        profiles[None] = profile
        flows[cp, outflow] = daily
        latest_profiles[cp, outflow] = profile
        pattern = None if cp == "stripe" and not outflow else _pattern_break(
            cp, daily, profiles, as_of, config, intervals.get(cp))
        if outflow:
            found = list(_duplicates(cp, group, cfg, detectors["duplicate"]))
            date = daily.index[-1]
            price_cfg = detectors["price_increase"]
            price = _price_increase(cp, date, daily.iloc[-1], profiles[date], price_cfg)
            invoices = price_cfg.get("verified_invoices", {}).get(cp, {})
            matches = _matched_invoices(group, invoices) if invoices else []
            if profiles[date] is not None and len(matches) >= 2 and matches[-1][0].date == date:
                verified_price = _verified_price(cp, profiles[date], *matches[-2:], price)
                if (verified_price is not None and verified_price["status"] == "dismissed" and pattern is not None
                        and _same_change(pattern, price)):
                    pattern = None
                price = verified_price
            found.append(price)
        else:
            found = [_client_drift(cp, daily, profiles, detectors["client_drift"])]
        found.append(pattern)
        found.append(_combined_drift(cp, daily, profiles[daily.index[-1]], detectors["combined_drift"]))
        eligible = _screen_edges((edge for edge in found if edge is not None), daily, config)
        for edge in eligible:
            edge["stats"]["direction"] = "outflow" if outflow else "inflow"
            if edge["type"] == "client_drift":
                drift_edges[cp] = edge
        edges.extend(eligible)

    edges.extend(_cash_chain_risks(flows, latest_profiles, drift_edges, as_of, config))
    if "source_ref" in frame:
        references = frame.set_index("tx_id")["source_ref"].to_dict()
    elif {"source_file", "source_row"} <= set(frame.columns):
        references = {r.tx_id: {"file": r.source_file, "row": r.source_row} for r in frame.itertuples()}
    else:
        references = None
    if references is not None:
        for edge in edges:
            edge["stats"]["source_rows"] = [
                {"tx_id": tx_id, **references[tx_id]}
                for tx_id in edge["source_tx_ids"]
            ]
    return edges


def _empty_feedback():
    return {"verdicts": {}, "exceptions": [], "intervals": {}}


def _load_feedback():
    if FEEDBACK_PATH.exists():
        return json.loads(FEEDBACK_PATH.read_text(encoding="utf-8"))
    return _empty_feedback()


def _calibration_outcome(edge, frame, cutoff, end, config):
    kind, stats = edge["type"], edge["stats"]
    matches = frame["counterparty"].eq(edge["counterparty"])
    sign = frame["amount"].lt(0) if stats["direction"] == "outflow" else frame["amount"].gt(0)
    flow = frame.loc[matches & sign & frame["date"].le(end)].sort_values(["date", "tx_id"])
    future = flow.loc[flow["date"].gt(cutoff)]
    monitor = config["pattern_monitor"]
    detectors = config["detectors"]
    if kind == "cash_chain_risk":
        due = pd.Timestamp(stats["outflow_due_on"])
        tolerance = detectors["cash_chain_risk"]["max_lag_std_days"] * DAY
        if end <= due + tolerance:
            return None
        if future["date"].between(due - tolerance, due + tolerance).any():
            return False
        if future["date"].gt(due + tolerance).any() or cutoff <= due + tolerance:
            return True
        return True if end >= cutoff + stats["median_interval"] * DAY else None
    if kind == "duplicate":
        if future.empty:
            return None
        cfg = detectors["duplicate"]
        for i, latest in enumerate(future.itertuples(index=False)):
            nearby = future.iloc[:i]
            nearby = nearby.loc[nearby["date"].gt(latest.date - cfg["max_gap_days"] * DAY)]
            earlier = nearby["amount"].abs()
            if ((earlier - abs(latest.amount)).abs() <= cfg["amount_tolerance_pct"] * earlier).any():
                return True
        return False if end >= future.iloc[0].date + cfg["max_gap_days"] * DAY else None

    daily = _daily_totals(flow)
    if kind == "price_increase":
        if "unit_price_usd" in stats:
            invoices = detectors["price_increase"]["verified_invoices"][edge["counterparty"]]
            prices = [invoice["usd_per_kg"] for _, invoice in _matched_invoices(future, invoices)]
            if not prices:
                return None
            return all(price > stats["unit_price_baseline"] for price in prices[:monitor["watch_deviations"]])
        amounts = daily.loc[daily.index > cutoff, "amount"].head(monitor["watch_deviations"])
        minimum = stats["median_amount"] * (1 + detectors["price_increase"]["min_increase_pct"])
        return bool(amounts.gt(minimum).all()) if not amounts.empty else None
    if kind == "combined_drift":
        cfg = detectors["combined_drift"]
        start = daily.index.searchsorted(cutoff, side="right")
        stop = min(len(daily), start + monitor["watch_deviations"])
        scores = [_combined_signal(daily, i, stats, cfg) for i in range(start, stop)]
        observed = [signal[1] for signal in scores if signal is not None]
        return all(score > cfg["score_threshold"] for score in observed) if observed else None

    continued, _ = _follow_up(edge, daily, monitor["watch_deviations"], monitor["watch_z"],
                              detectors["client_drift"]["follow_up_drift_z"], after=cutoff)
    if continued:
        return all(continued)
    if kind == "pattern_break" and stats["driver"] == "missing":
        expected = max(cutoff, pd.Timestamp(stats["observed_through"])) + (
            (stats.get("interval_override") or stats["median_interval"])
            + monitor["missing_payment_sigma"] * stats["sigma_eff_days"]
        ) * DAY
        if end > expected:
            return True
    return None


def _calibration_key(edge):
    return "verified_unit_price" if "unit_price_usd" in edge["stats"] else edge["type"]


def _calibrate(frame, config):
    outcomes = {}
    if frame.empty:
        return outcomes
    cfg = config["backtest"]
    cutoff = frame["date"].min() + (cfg["train_days"] - 1) * DAY
    last_date = frame["date"].max()
    seen = set()
    while cutoff < last_date:
        train = frame.loc[frame["date"].le(cutoff)]
        for edge in _detect(train, config, {}):
            if edge["status"] == "dismissed" or edge["edge_id"] in seen:
                continue
            seen.add(edge["edge_id"])
            days = max(cfg["test_days"], edge["stats"]["median_interval"] *
                       config["pattern_monitor"]["watch_deviations"])
            end = min(cutoff + days * DAY, last_date)
            confirmed = _calibration_outcome(edge, frame, cutoff, end, config)
            if confirmed is not None:
                key = _calibration_key(edge)
                hits, total = outcomes.get(key, (0, 0))
                outcomes[key] = hits + int(confirmed), total + 1
        cutoff += cfg["step_days"] * DAY
    return outcomes


def get_edges() -> list[dict]:
    return _rank_edges(load_transactions(), _load_feedback())


def get_insufficient_data_edges() -> list[dict]:
    return _edge_lists(load_transactions(), _load_feedback())[1]


def _rank_edges(frame, feedback):
    return _edge_lists(frame, feedback)[0]


def _edge_lists(frame, feedback):
    config = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    edges = _detect(frame, config, feedback["intervals"])
    calibration = _calibrate(frame, config)
    exceptions = {(entry["counterparty"], entry["rule"]) for entry in feedback["exceptions"]}
    candidates = []
    hidden_invoice_alerts = set()
    for edge in edges:
        verdict = feedback["verdicts"].get(edge["edge_id"], {}).get("verdict", "open")
        if edge["status"] == "dismissed":
            candidates.append(edge)
        elif (edge["counterparty"], edge["type"]) in exceptions:
            continue
        elif verdict != "dismissed":
            candidates.append({**edge, "status": verdict})
        elif _calibration_key(edge) == "verified_unit_price":
            hidden_invoice_alerts.add(edge["edge_id"])
            candidates.append(edge)
    ranked, insufficient = [], []
    for edge in _merge_invoice_price_evidence(_merge_pattern_breaks(candidates)):
        if edge["edge_id"] in hidden_invoice_alerts:
            continue
        hits, total = calibration.get(_calibration_key(edge), (0, 0))
        edge["stats"]["calibration"] = {"confirmed": hits, "evaluated": total}
        if _calibration_key(edge) == "verified_unit_price":
            edge["stats"]["probability_source"] = "invoice evidence"
            edge["probability"] = (0.0 if edge["status"] == "dismissed"
                                   else config["detectors"]["price_increase"]["verified_invoice_probability"])
        elif total:
            edge["probability"] = hits / total
        if "probability" in edge:
            edge["expected_value"] = edge["probability"] * edge["amount_at_stake"]
            ranked.append(edge)
        else:
            edge["calibration_status"] = "insufficient data"
            insufficient.append(edge)
    return sorted(ranked, key=lambda edge: (edge["status"] == "dismissed",
                                            -edge["expected_value"], edge["edge_id"])), insufficient


def apply_feedback(edge_id: str, feedback: dict) -> dict:
    transactions = load_transactions()
    stored = _load_feedback()
    ranked, insufficient = _edge_lists(transactions, stored)
    original = next((edge for edge in (*ranked, *insufficient)
                     if edge["edge_id"] == edge_id and edge["status"] != "dismissed"), None)
    if original is None:
        raise KeyError(edge_id)
    if "interval_days" in feedback:
        interval = feedback["interval_days"]
        if type(interval) is not int or interval <= 0:
            raise ValueError("interval_days must be a positive integer")
        cp = _normalize_counterparty(feedback["counterparty"])
        anchor = original["stats"].get("interval_anchor")
        if anchor is None or cp != original["counterparty"]:
            latest = transactions.loc[transactions["counterparty"].eq(cp), "date"].max()
            if pd.isna(latest):
                raise ValueError("unknown counterparty")
            anchor = latest.date().isoformat()
        stored["intervals"][cp] = {"interval_days": interval, "from_date": anchor}
    else:
        verdict = feedback["verdict"]
        if verdict not in {"confirmed", "dismissed"}:
            raise ValueError("verdict must be confirmed or dismissed")
        stored["verdicts"][edge_id] = {"verdict": verdict, "reason": feedback["reason"]}
        if verdict == "dismissed" and "exception" in feedback:
            entry = feedback["exception"]
            stored["exceptions"].append({"counterparty": _normalize_counterparty(entry["counterparty"]),
                                         "rule": entry["rule"]})

    FEEDBACK_PATH.parent.mkdir(parents=True, exist_ok=True)
    pending = FEEDBACK_PATH.with_suffix(".tmp")
    pending.write_text(json.dumps(stored, indent=2) + "\n", encoding="utf-8")
    pending.replace(FEEDBACK_PATH)
    if "interval_days" in feedback:
        ranked, insufficient = _edge_lists(transactions, stored)
        return next((edge for edge in (*ranked, *insufficient)
                     if edge["type"] == original["type"] and edge["counterparty"] == original["counterparty"]),
                    {**original, "status": "dismissed"})
    return {**original, "status": verdict}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Print the top ten treasury alerts.")
    parser.add_argument("--client", default=DEFAULT_CLIENT, help="Exact client ID in the starter JSONL")
    args = parser.parse_args(argv)
    if args.client == DEFAULT_CLIENT:
        ranked, insufficient = _edge_lists(load_transactions(), _load_feedback())
    else:
        frame = load_client_transactions(args.client)
        if frame.empty:
            parser.error(f"no bank lines for client {args.client!r}")
        ranked, insufficient = _edge_lists(frame, _empty_feedback())
    active = [edge for edge in ranked if edge["status"] != "dismissed"]
    dismissed = [edge for edge in ranked if edge["status"] == "dismissed"]
    for edge in active[:10]:
        print(f"{edge['type']} | {edge['counterparty']} | EV £{edge['expected_value']:,.2f}"
              f" | stake £{edge['amount_at_stake']:,.2f} | p={edge['probability']:.2f}")
        for fact in edge["explanation_facts"]:
            print(f"  {fact}")
        print(f"  Source IDs: {', '.join(edge['source_tx_ids'])}")
    if insufficient:
        print("\nUnranked: insufficient data")
        for edge in insufficient:
            print(f"{edge['type']} | {edge['counterparty']} | stake £{edge['amount_at_stake']:,.2f}")
            for fact in edge["explanation_facts"]:
                print(f"  {fact}")
            print(f"  Source IDs: {', '.join(edge['source_tx_ids'])}")
    if dismissed:
        print("\nDismissed after invoice verification")
        for edge in dismissed:
            print(f"{edge['type']} | {edge['counterparty']} | stake £{edge['amount_at_stake']:,.2f}"
                  f" | status={edge['status']}")
            for fact in edge["explanation_facts"]:
                print(f"  {fact}")
            print(f"  Source IDs: {', '.join(edge['source_tx_ids'])}")


if __name__ == "__main__":
    main()
