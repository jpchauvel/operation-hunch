"""Report rendering (FR-006/FR-007): build the full report dict from the store
and render it as Markdown or JSON. Deterministic — identical inputs yield
byte-identical output (SC-006); no wall-clock timestamps in the report body.
"""

from __future__ import annotations

import json
from datetime import date
from typing import Any

from hunch.errors import PreconditionError
from hunch.metrics.frequencies import number_frequencies
from hunch.metrics.gaps import last_seen_gaps
from hunch.metrics.multiplay import analyze_multiplay
from hunch.metrics.payout import implied_payout_ratios
from hunch.metrics.rollover import rollover_history
from hunch.metrics.spreads import spread_distributions
from hunch.stats.uniformity import uniformity_test
from hunch.store.store import Store


def build_report(
    store: Store,
    from_date: date | None = None,
    to_date: date | None = None,
    regime_id: int | None = None,
) -> dict[str, Any]:
    draws = store.list_draws(from_date=from_date, to_date=to_date, regime_id=regime_id)
    if not draws:
        raise PreconditionError("store has no Draws — run `hunch ingest` first")

    frequencies = number_frequencies(draws)
    gaps = last_seen_gaps(draws)
    spreads = spread_distributions(draws)
    rollover = rollover_history(draws)
    payout = implied_payout_ratios(draws)
    uniformity = uniformity_test([frequencies["full"][str(n)] for n in range(1, 54)])
    # Multi-Play analysis is report-only (FR-017): computed on the 7 most
    # frequent numbers of the window and never fed into Play Plan composition.
    top7 = tuple(
        int(n)
        for n, _ in sorted(frequencies["full"].items(), key=lambda kv: (-kv[1], int(kv[0])))[:7]
    )
    multiplay = analyze_multiplay(store, selection=top7)

    return {
        "meta": {
            "draws_considered": len(draws),
            "from": from_date.isoformat() if from_date else None,
            "to": to_date.isoformat() if to_date else None,
            "regime_id": regime_id,
        },
        "frequencies": frequencies,
        "gaps": gaps,
        "spreads": spreads,
        "rollover": rollover,
        "payout": payout,
        "uniformity": uniformity,
        "multiplay": multiplay,
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines: list[str] = ["# Statistical Report", ""]

    meta = report["meta"]
    lines.append(f"Draws considered: {meta['draws_considered']}")
    if meta["from"] or meta["to"]:
        lines.append(f"Window: {meta['from'] or 'start'} to {meta['to'] or 'latest'}")
    if meta["regime_id"] is not None:
        lines.append(f"Regime: {meta['regime_id']}")
    lines.append("")

    lines += ["## Frequencies (full history)", ""]
    full = report["frequencies"]["full"]
    lines.append("| Number | Frequency |")
    lines.append("|--------|-----------|")
    for number in sorted(full, key=int):
        lines.append(f"| {number} | {full[number]} |")
    lines.append("")

    lines += ["## Last-seen gaps", ""]
    gaps = report["gaps"]["gaps"]
    lines.append("| Number | Draws since last seen |")
    lines.append("|--------|----------------------|")
    for number in sorted(gaps, key=int):
        lines.append(f"| {number} | {gaps[number]} |")
    lines.append("")

    lines += ["## Spreads", ""]
    spreads = report["spreads"]
    lines.append(
        f"Sum: min {spreads['sums']['min']}, max {spreads['sums']['max']}, mean {spreads['sums']['mean']}"
    )
    lines.append(f"Odd-even distribution: {spreads['odd_even']}")
    lines.append(f"Low-high distribution (low = 1-26): {spreads['low_high']}")
    lines.append("")

    lines += ["## Rollover & Pozo Millonario growth", ""]
    rollover = report["rollover"]
    lines.append(
        f"{len(rollover['history'])} draws with published pozo; {rollover['excluded_draws']} excluded (data absent)"
    )
    lines.append("")
    lines.append("| Draw | Date | Pozo (S/) | Change |")
    lines.append("|------|------|-----------|--------|")
    for entry in rollover["history"]:
        change = entry["change"]
        lines.append(
            f"| {entry['draw_number']} | {entry['draw_date']} | {entry['pozo_amount']:.2f} | "
            f"{'—' if change is None else f'{change:+.2f}'} |"
        )
    lines.append("")

    lines += ["## Implied payout ratio per draw (House Edge)", ""]
    payout = report["payout"]
    lines.append(
        f"{len(payout['per_draw'])} draws with complete prize data; {payout['excluded_draws']} excluded (data absent)"
    )
    lines.append("")
    lines.append("| Draw | Total prizes (S/) | Pozo (S/) | Payout ratio | House edge |")
    lines.append("|------|-------------------|-----------|--------------|------------|")
    for entry in payout["per_draw"]:
        lines.append(
            f"| {entry['draw_number']} | {entry['total_prizes']:.2f} | {entry['pozo_amount']:.2f} "
            f"| {entry['payout_ratio']} | {entry['house_edge']} |"
        )
    lines.append("")

    u = report["uniformity"]
    lines += ["## Uniformity", ""]
    lines.append(f"Verdict: **{u['verdict']}**")
    lines.append(
        f"Chi-square statistic {u['statistic']} on {u['degrees_of_freedom']} degrees of freedom, "
        f"p-value {u['p_value']} (alpha {u['alpha']}); expected frequency per number {u['expected_frequency']}."
    )
    if u["verdict"] == "no_significant_deviation":
        lines.append("No significant deviation from uniform randomness was found.")
    else:
        lines.append("A statistically significant deviation from uniform randomness was found.")
    lines.append("")

    mp = report["multiplay"]
    lines += ["## Multi-Play (report-only)", ""]
    lines.append(
        "Multi-Play analysis is informative only and never alters Play Plan "
        "recommendations (FR-017)."
    )
    lines.append(
        f"Selection {mp['numbers']}: cost S/ {mp['cost']:.2f}, realized return "
        f"S/ {mp['multi_play_return']:.2f} vs best simple-play return "
        f"S/ {mp['simple_play_return_best']:.2f} over {mp['draws_analyzed']} draws "
        f"(comparison vs simple: S/ {mp['comparison_vs_simple']:+.2f})."
    )
    lines.append("")

    return "\n".join(lines)


def render_json(report: dict[str, Any]) -> str:
    return json.dumps(report, indent=2, sort_keys=True)
