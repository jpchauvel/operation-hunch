"""Settlement arithmetic + performance summary (US5, T048, FR-014).

Pure logic: matches→tier→prize mapping, cumulative staked/returned totals, and
variance versus the theoretical EV reference line.
"""

from __future__ import annotations

from hunch.store.store import PrizeTier, Store

TIER_MATCHES = {"Sena": 6, "Cinco": 5, "Cuatro": 4, "Tres": 3}


def matches_to_tier(matches: int) -> str | None:
    """Match count → tier name; below 3 matches wins nothing."""
    return {v: k for k, v in TIER_MATCHES.items()}.get(matches)


def prize_for_matches(prize_tiers: tuple[PrizeTier, ...] | None, matches: int) -> float:
    """Prize money for a match count on a draw's official prize tiers (0 if none)."""
    tier_name = matches_to_tier(matches)
    if tier_name is None or not prize_tiers:
        return 0.0
    for tier in prize_tiers:
        if tier.tier_name == tier_name and tier.prize_amount is not None:
            return float(tier.prize_amount)
    return 0.0


def cumulative_totals(entries: list[dict]) -> dict:
    """Cumulative staked, realized return and net over Play Log entries."""
    staked = sum(e["stake"] for e in entries)
    realized = sum((e["realized"] or {}).get("prize", 0.0) or 0.0 for e in entries)
    settled = sum(1 for e in entries if e["realized"] is not None)
    return {
        "cumulative_staked": round(staked, 2),
        "realized_return": round(realized, 2),
        "net": round(realized - staked, 2),
        "settled_entries": settled,
        "pending_entries": len(entries) - settled,
    }


def variance_vs_theoretical_ev(entries: list[dict], theoretical_ev_per_play: float) -> dict:
    """Actual net per play vs the theoretical EV reference (FR-014)."""
    totals = cumulative_totals(entries)
    settled = [e for e in entries if e["realized"] is not None]
    realized = sum((e["realized"] or {}).get("prize", 0.0) or 0.0 for e in settled)
    actual_net_per_play = (
        (realized - sum(e["stake"] for e in settled)) / len(settled) if settled else 0.0
    )
    return {
        "cumulative_staked": totals["cumulative_staked"],
        "realized_return": totals["realized_return"],
        "net": totals["net"],
        "actual_net_per_play": round(actual_net_per_play, 6),
        "theoretical_ev_per_play": theoretical_ev_per_play,
        "variance_vs_theoretical_ev": round(actual_net_per_play - theoretical_ev_per_play, 6),
        "pending_entries": totals["pending_entries"],
    }


def variance_vs_plan(store: Store, entries: list[dict]) -> dict:
    """Realized outcomes for plan-linked plays vs the Play Plan's expectation
    (FR-014, US5/AC1): the plan's expected prize for a play is the per-play
    `expected_value` recorded in its ev_assessment (0 when absent)."""
    linked = [e for e in entries if e["plan_ref"]]
    realized = sum(
        (e["realized"] or {}).get("prize", 0.0) or 0.0 for e in linked if e["realized"] is not None
    )
    plan_expected = 0.0
    plans: dict[str, dict | None] = {}
    for entry in linked:
        plan_id = entry["plan_ref"]
        if plan_id not in plans:
            plans[plan_id] = store.get_play_plan(plan_id)
        stored = plans[plan_id]
        if stored is None:
            continue  # plan not in store — cannot compare
        assessment = stored.get("ev_assessment") or {}
        plan_expected += float(assessment.get("expected_value") or 0.0)
    return {
        "plays_with_plan": len(linked),
        "plan_expected_prize": round(plan_expected, 2),
        "realized_prize_plan": round(realized, 2),
        "variance_vs_plan": round(realized - plan_expected, 2),
    }


def performance_summary(store: Store, theoretical_ev: float | None = None) -> dict:
    """Cumulative staked, realized returns, variance vs plan and theoretical EV."""
    from hunch.playlog.store import PlayLogStore

    entries = PlayLogStore(store).list_entries()
    summary = cumulative_totals(entries)
    if theoretical_ev is None:
        from hunch.gate import theoretical_ev_reference

        theoretical_ev = theoretical_ev_reference(store)["net_expected_value"]
    summary.update(variance_vs_theoretical_ev(entries, theoretical_ev))
    summary.update(variance_vs_plan(store, entries))
    return summary
