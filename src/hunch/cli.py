"""CLI entry point (constitution Principle IV): one subcommand per capability,
results on stdout, errors on stderr, `--json` for structured output.

Exit codes: 0 success; 1 runtime error; 2 usage error; 3 unmet precondition.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Sequence
from datetime import date

from hunch.errors import HunchError, PreconditionError, UsageError
from hunch.ingest import ingest_source
from hunch.models import known_model_ids
from hunch.store.store import Store
from hunch.strategy.selection import known_strategy_ids

EXIT_OK = 0
EXIT_RUNTIME = 1
EXIT_USAGE = 2
EXIT_PRECONDITION = 3

__all__ = ["HunchError", "PreconditionError", "UsageError", "main"]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hunch", description="Operation Hunch: La Tinka advisory harness"
    )
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")

    p_ingest = sub.add_parser(
        "ingest", help="Update the canonical store from the official results source"
    )
    p_ingest.add_argument(
        "--from-scratch", action="store_true", help="re-ingest from the beginning"
    )
    p_ingest.add_argument(
        "--source-url", default=None, help="override the official results source URL"
    )
    p_ingest.add_argument("--json", action="store_true", help="structured JSON output on stdout")
    p_ingest.set_defaults(func=cmd_ingest)

    p_report = sub.add_parser("report", help="Generate the statistical report")
    p_report.add_argument("--from", dest="from_date", default=None, metavar="DATE")
    p_report.add_argument("--to", dest="to_date", default=None, metavar="DATE")
    p_report.add_argument("--regime", type=int, default=None, metavar="ID")
    p_report.add_argument("--format", choices=["md", "json"], default="md")
    p_report.add_argument("--json", action="store_true", help="shorthand for --format json")
    p_report.set_defaults(func=cmd_report)

    p_plan = sub.add_parser("plan", help="Generate the Play Plan for a target draw")
    p_plan.add_argument("--draw", required=True, metavar="YYYY-MM-DD")
    p_plan.add_argument("--budget", type=float, default=None, metavar="MONEY")
    p_plan.add_argument("--stake", type=float, default=None, metavar="MONEY")
    p_plan.add_argument("--plays", type=int, default=None, metavar="N")
    p_plan.add_argument("--seed", type=int, default=None, metavar="INT")
    p_plan.add_argument("--allow-retrospective", action="store_true")
    p_plan.add_argument("--json", action="store_true")
    p_plan.set_defaults(func=cmd_plan)

    p_backtest = sub.add_parser("backtest", help="Run the walk-forward Backtest + Gate evaluation")
    group = p_backtest.add_mutually_exclusive_group(required=True)
    group.add_argument("--model", default=None, metavar="ID")
    group.add_argument("--strategy", default=None, choices=["default"])
    p_backtest.add_argument("--from", dest="from_date", default=None, metavar="DATE")
    p_backtest.add_argument("--seed", type=int, default=None, metavar="INT")
    p_backtest.add_argument("--json", action="store_true")
    p_backtest.set_defaults(func=cmd_backtest)

    p_log = sub.add_parser("log", help="Record and query the Play Log")
    log_sub = p_log.add_subparsers(dest="log_command", metavar="ACTION", required=True)

    p_add = log_sub.add_parser("add", help="Record a play the human already purchased")
    p_add.add_argument("--draw", required=True, metavar="YYYY-MM-DD")
    p_add.add_argument("--numbers", required=True, metavar="N,N,N,N,N,N")
    p_add.add_argument("--stake", type=float, default=None, metavar="MONEY")
    p_add.add_argument("--plan-id", default=None, metavar="ID")
    p_add.add_argument("--purchased-at", default=None, metavar="DATE")
    p_add.set_defaults(func=cmd_log_add)

    p_list = log_sub.add_parser("list", help="List Play Log entries")
    p_list.add_argument("--draw", default=None, metavar="YYYY-MM-DD")
    p_list.add_argument("--json", action="store_true")
    p_list.set_defaults(func=cmd_log_list)

    p_settle = log_sub.add_parser(
        "settle", help="Settle entries against the ingested official result"
    )
    p_settle.add_argument("--draw", required=True, metavar="YYYY-MM-DD")
    p_settle.add_argument("--json", action="store_true")
    p_settle.set_defaults(func=cmd_log_settle)

    p_perf = log_sub.add_parser(
        "performance", help="Cumulative performance vs plan and theoretical EV"
    )
    p_perf.add_argument("--json", action="store_true")
    p_perf.set_defaults(func=cmd_log_performance)

    p_metrics = sub.add_parser("metrics", help="Emit must-have computed metrics (machine-friendly)")
    p_metrics.add_argument(
        "--kind", required=True, choices=["frequency", "gaps", "spreads", "rollover", "payout"]
    )
    p_metrics.add_argument("--window", type=int, default=None, metavar="N")
    p_metrics.add_argument("--json", action="store_true", default=True)
    p_metrics.set_defaults(func=cmd_metrics)

    p_multi = sub.add_parser(
        "multiplay", help="Multi-Play cost/coverage analysis for a 7-15 number selection"
    )
    p_multi.add_argument(
        "--numbers",
        default=None,
        metavar="N,N,...",
        help="user-supplied selection: 7-15 comma-separated distinct pool numbers",
    )
    p_multi.add_argument(
        "--strategy",
        default=None,
        choices=known_strategy_ids(),
        help="built-in selection strategy proposing the selection",
    )
    p_multi.add_argument(
        "--model",
        default=None,
        choices=known_model_ids(),
        help="registered Hunch Model proposing the selection (Gate verdict shown)",
    )
    p_multi.add_argument("--from", dest="from_date", default=None, metavar="DATE")
    p_multi.add_argument("--to", dest="to_date", default=None, metavar="DATE")
    p_multi.add_argument("--stake", type=float, default=None, metavar="MONEY")
    p_multi.add_argument(
        "--seed",
        type=int,
        default=None,
        metavar="INT",
        help="reproducibility seed; valid only for stochastic strategies/models",
    )
    p_multi.add_argument("--format", choices=["md", "json"], default="md")
    p_multi.add_argument("--json", action="store_true", help="shorthand for --format json")
    p_multi.set_defaults(func=cmd_multiplay)

    return parser


# -- Subcommand handlers --------------------------------------------------------


ADVISORY_NOTICE = "This analysis never alters Play Plan recommendations."


def _multiplay_window(args: argparse.Namespace) -> tuple[date | None, date | None]:
    def _parse(flag: str, raw: str | None) -> date | None:
        if not raw:
            return None
        try:
            return date.fromisoformat(raw)
        except ValueError as exc:
            raise UsageError(f"invalid {flag} date '{raw}' (expected YYYY-MM-DD)") from exc

    return _parse("--from", args.from_date), _parse("--to", args.to_date)


def _windowed_draws(store: Store, args: argparse.Namespace) -> list:
    from_date, to_date = _multiplay_window(args)
    draws = store.list_draws(from_date=from_date, to_date=to_date)
    if not any(d.prize_tiers for d in draws):
        raise PreconditionError("store has no draws with prize tiers for the requested window")
    return draws


def _render_multiplay_markdown(payload: dict) -> str:
    sel = payload["selection"]
    source = sel["source"]
    if source == "user":
        origin = "source: user"
    elif source == "strategy":
        origin = f"source: strategy '{sel['strategy_id']}'"
    else:
        origin = f"source: model '{sel['model_id']}'"
    if sel["seed"] is not None:  # FR-002/FR-007: the human form records the seed too
        origin += f", seed {sel['seed']}"
    lines = [
        "# Multi-Play Analysis",
        "",
        f"Selection {sel['numbers']} ({origin}) over {payload['draws_analyzed']} draws.",
        "",
        f"- Cost: S/ {payload['cost']:.2f} ({payload['size']} numbers = "
        f"{payload['size']} six-number plays x S/ {payload['cost'] / payload['size']:.2f})",
        f"- Realized return: S/ {payload['multi_play_return']:.2f}",
        f"- Best simple-play return: S/ {payload['simple_play_return_best']:.2f} "
        f"(simple-play cost S/ {payload['simple_play_cost']:.2f})",
        f"- Comparison vs simple play: S/ {payload['comparison_vs_simple']:+.2f}",
        "",
    ]
    if source == "model":  # FR-008: the verdict (or its absence) is always shown
        verdict = payload.get("gate_verdict") or "never evaluated"
        lines.append(f"Model '{sel['model_id']}' — latest Gate verdict: {verdict}.")
        lines.append(payload["noise_disclaimer"])
        lines.append("")
    lines.append(f"{ADVISORY_NOTICE}")
    lines.append("")
    return "\n".join(lines)


def cmd_multiplay(args: argparse.Namespace) -> int:

    from hunch import models as models_pkg
    from hunch.errors import UsageError
    from hunch.gate.verdict import NOISE_DISCLAIMER
    from hunch.metrics.multiplay import analyze_multiplay
    from hunch.rng import make_rng
    from hunch.strategy import selection as sel_mod
    from hunch.strategy.bankroll import CHEAPEST_SIMPLE_PLAY
    from hunch.strategy.selection import MultiPlaySelection

    store = _open_store()
    if not store.list_draws():
        raise PreconditionError("store has no Draws — run `hunch ingest` first")

    sources = [bool(args.numbers), bool(args.strategy), bool(args.model)]
    if sum(sources) != 1:
        raise UsageError("provide exactly one of --numbers, --strategy, --model")
    if args.numbers is not None and args.seed is not None:
        raise UsageError("--seed requires a stochastic strategy or model source")

    if args.strategy is not None:
        strategy = sel_mod.get(args.strategy)
        if strategy is None:
            raise UsageError(
                f"unknown strategy '{args.strategy}' "
                f"(available: {', '.join(sel_mod.known_strategy_ids())})"
            )
        if args.seed is not None and not strategy.stochastic:
            raise UsageError(
                f"--seed is not valid for strategy '{args.strategy}' (no randomness involved)"
            )
        selection = strategy.make_selection(_windowed_draws(store, args), seed=args.seed)
    elif args.model is not None:
        model = models_pkg.get(args.model)
        if model is None:
            raise UsageError(
                f"unknown model '{args.model}' (available: {', '.join(models_pkg.known_model_ids())})"
            )
        rng, seed_used = make_rng(args.seed)
        numbers = model.propose_selection(_windowed_draws(store, args), rng)
        selection = MultiPlaySelection(
            numbers=tuple(numbers), source="model", model_id=model.model_id, seed=seed_used
        )
    else:
        try:
            selection = MultiPlaySelection(
                numbers=tuple(int(x) for x in args.numbers.split(",")), source="user"
            )
        except ValueError as exc:
            raise UsageError(str(exc)) from exc

    from_date, to_date = _multiplay_window(args)
    analysis = analyze_multiplay(
        store,
        tuple(selection.numbers),
        stake=args.stake if args.stake is not None else CHEAPEST_SIMPLE_PLAY,
        from_date=from_date,
        to_date=to_date,
    )
    payload = {
        "selection": {
            "numbers": list(selection.numbers),
            "source": selection.source,
            "strategy_id": selection.strategy_id,
            "model_id": selection.model_id,
            "seed": selection.seed,
        },
        "size": analysis["size"],
        "cost": analysis["cost"],
        "multi_play_return": analysis["multi_play_return"],
        "simple_play_return_best": analysis["simple_play_return_best"],
        "simple_play_cost": analysis["simple_play_cost"],
        "comparison_vs_simple": analysis["comparison_vs_simple"],
        "draws_analyzed": analysis["draws_analyzed"],
        "window": {"from": args.from_date, "to": args.to_date},
        "gate_verdict": None,
        "noise_disclaimer": None,
        "advisory_notice": ADVISORY_NOTICE,
    }
    if selection.source == "model" and selection.model_id:
        evaluation = store.latest_gate_evaluation(selection.model_id)
        payload["gate_verdict"] = evaluation["verdict"] if evaluation else None
        payload["noise_disclaimer"] = NOISE_DISCLAIMER

    if args.json or args.format == "json":
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        print(_render_multiplay_markdown(payload))
    return EXIT_OK


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)  # usage errors exit with code 2
    if getattr(args, "func", None) is None:
        parser.print_usage(sys.stderr)
        return 2
    try:
        return int(args.func(args))
    except PreconditionError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_PRECONDITION
    except UsageError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE
    except HunchError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_RUNTIME


# -- Subcommand handlers --------------------------------------------------------


def _open_store() -> Store:
    return Store(os.environ.get("HUNCH_DB", "data/hunch.sqlite3"))


def cmd_ingest(args: argparse.Namespace) -> int:
    store = _open_store()
    result = ingest_source(store, source=args.source_url, from_scratch=args.from_scratch)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for gap in result["gaps"]:
            print(f"gap: draw {gap['draw_number']} — {gap['reason']}")
        for warning in result.get("warnings", []):
            print(f"warning: {warning}")
        for change in result["regime_changes"]:
            print(
                f"regime: {change['name']} (pool {change['pool_size']}, "
                f"{change['draws_per_week']}/week from {change['effective_from']})"
            )
        print(
            f"Ingested {result['draws_ingested']} new draws, "
            f"{len(result['gaps'])} gaps recorded, "
            f"{result['validation']['matched']}/{result['validation']['sampled']} draws validated (spot-check)"
        )
    if (
        result["validation"]["sampled"] > 0
        and result["validation"]["matched"] < result["validation"]["sampled"]
    ):
        print(
            f"error: validation spot-check matched {result['validation']['matched']}"
            f"/{result['validation']['sampled']} — 100% match required (FR-004)",
            file=sys.stderr,
        )
        return EXIT_PRECONDITION
    return EXIT_OK


def cmd_report(args: argparse.Namespace) -> int:
    from datetime import date as _date

    from hunch.reports.render import build_report, render_json, render_markdown

    store = _open_store()
    from_date = _date.fromisoformat(args.from_date) if args.from_date else None
    to_date = _date.fromisoformat(args.to_date) if args.to_date else None
    report = build_report(store, from_date=from_date, to_date=to_date, regime_id=args.regime)
    if args.json or args.format == "json":
        print(render_json(report))
    else:
        print(render_markdown(report))
    return EXIT_OK


def cmd_metrics(args: argparse.Namespace) -> int:
    from hunch.metrics.frequencies import number_frequencies
    from hunch.metrics.gaps import last_seen_gaps
    from hunch.metrics.payout import implied_payout_ratios
    from hunch.metrics.rollover import rollover_history
    from hunch.metrics.spreads import spread_distributions

    store = _open_store()
    draws = store.list_draws()
    if not draws:
        raise PreconditionError("store has no Draws — run `hunch ingest` first")
    if args.window:
        draws = sorted(draws, key=lambda d: d.draw_number)[-args.window :]

    if args.kind == "frequency":
        payload = number_frequencies(draws, windows=(args.window,) if args.window else ())
    elif args.kind == "gaps":
        payload = last_seen_gaps(draws)
    elif args.kind == "spreads":
        payload = spread_distributions(draws)
    elif args.kind == "rollover":
        payload = rollover_history(draws)
    else:
        payload = implied_payout_ratios(draws)
    print(json.dumps(payload, indent=2, sort_keys=True))
    return EXIT_OK


def cmd_plan(args: argparse.Namespace) -> int:
    from datetime import date as _date

    from hunch.plan.compose import compose_plan
    from hunch.strategy.bankroll import CHEAPEST_SIMPLE_PLAY, StrategyConfiguration

    store = _open_store()
    config = StrategyConfiguration(
        weekly_budget=args.budget if args.budget is not None else 10 * CHEAPEST_SIMPLE_PLAY,
        per_draw_stake=args.stake,
    )
    plan = compose_plan(
        store,
        _date.fromisoformat(args.draw),
        config,
        seed=args.seed,
        explicit_plays=args.plays,
        allow_retrospective=args.allow_retrospective,
    )
    if args.json:
        print(json.dumps(plan, indent=2, sort_keys=True))
    else:
        print(f"Play Plan {plan['plan_id']} for draw {plan['draw_date']} (seed {plan['seed']})")
        if plan["retrospective"]:
            print("RETROSPECTIVE PLAN — computed only from data preceding the draw")
        print(f"EV-Timing: {plan['ev_flag']}")
        ev = plan["ev_assessment"]
        if ev.get("annotation"):
            print(f"  note: {ev['annotation']}")
        else:
            print(f"  expected value: S/ {ev['expected_value']} at stake S/ {ev['stake']}")
            print(
                f"  break-even pozo: S/ {ev['break_even_pozo']:.2f}; "
                f"distance: S/ {ev['pozo_distance_to_break_even']:+.2f}"
            )
        consulted = ", ".join(plan["models_consulted"]) or "none"
        print(f"models consulted: {consulted}")
        for i, rec in enumerate(plan["recommendations"], start=1):
            print(f"{i}. {' '.join(str(n) for n in rec['numbers'])} — stake S/ {rec['stake']:.2f}")
            print(f"   rationale: {rec['rationale']}")
            print(f"   {rec['split_risk_note']}")
    return EXIT_OK


def cmd_backtest(args: argparse.Namespace) -> int:
    from datetime import date as _date

    from hunch.gate import run_gate
    from hunch.models import registry

    store = _open_store()
    if args.model:
        if args.model not in registry.known_model_ids():
            raise HunchError(
                f"unknown model: {args.model!r} (known: {', '.join(registry.known_model_ids())})"
            )
        model = registry.get(args.model)
        subject_id = args.model
    else:
        # `--strategy default`: the advisory strategy itself (split-risk-compliant
        # uniform selection) evaluated against the raw uniform-random baseline.
        from hunch.models.base import RandomModel

        model = RandomModel()
        subject_id = "default"

    from_date = _date.fromisoformat(args.from_date) if args.from_date else None
    result = run_gate(
        store, model=model, from_date=from_date, seed=args.seed, subject_id=subject_id
    )

    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"Backtest: {result['subject']}/{result['subject_id']} (seed {result['seed']})")
        print(f"  mean model return:    S/ {result['mean_model_return']}")
        print(f"  mean baseline return: S/ {result['mean_baseline_return']}")
        print(f"  margin: S/ {result['margin']}")
        sig = result["significance"]
        print(
            f"  significance: {sig['method']} @ {sig['level']:.0%} → {sig['verdict']} "
            f"(CI [{sig['ci_lower']}, {sig['ci_upper']}])"
        )
        print(f"  verdict: {result['overall'].upper()}")
        print(f"  low confidence: {result['low_confidence']}")
        print(f"  simulated: {result['simulated_draws']} draws ({result['duration_seconds']}s)")
        print(f"  noise disclaimer: {result['noise_disclaimer']}")
    return EXIT_OK


def cmd_log_add(args: argparse.Namespace) -> int:
    from datetime import date as _date

    from hunch.playlog.store import PlayLogStore

    store = _open_store()
    numbers = tuple(int(n) for n in args.numbers.split(","))
    purchased_at = _date.fromisoformat(args.purchased_at) if args.purchased_at else None
    entry_id = PlayLogStore(store).add(
        draw_number=resolve_draw_number(store, args.draw),
        numbers=numbers,
        stake=args.stake if args.stake is not None else 3.0,
        purchased_at=purchased_at,
        plan_ref=args.plan_id,
        source="plan" if args.plan_id else "human",
    )
    print(f"recorded play {entry_id} for draw {args.draw}")
    return EXIT_OK


def cmd_log_list(args: argparse.Namespace) -> int:
    from hunch.playlog.store import PlayLogStore

    store = _open_store()
    log = PlayLogStore(store)
    draw_number = _draw_number_for_date(store, args.draw) if args.draw else None
    entries = log.list_entries(draw_number=draw_number)
    if args.json:
        print(json.dumps(entries, indent=2, sort_keys=True))
    else:
        if not entries:
            print("no plays recorded")
        for e in entries:
            realized = e["realized"]
            suffix = (
                f" → {realized['matches']} matches, S/ {realized['prize']}"
                if realized
                else " (not settled)"
            )
            print(
                f"{e['entry_id']} draw {e['draw_number']} "
                f"{' '.join(str(n) for n in e['numbers'])} "
                f"S/ {e['stake']:.2f} [{e['source']}, {e['status']}]{suffix}"
            )
    return EXIT_OK


def cmd_log_settle(args: argparse.Namespace) -> int:
    from hunch.playlog.store import PlayLogStore

    store = _open_store()
    settled = PlayLogStore(store).settle(_draw_number_for_date(store, args.draw))
    print(f"settled {settled} play(s) for draw {args.draw}")
    return EXIT_OK


def cmd_log_performance(args: argparse.Namespace) -> int:
    from hunch.playlog.performance import performance_summary

    summary = performance_summary(_open_store())
    if args.json:
        print(json.dumps(summary, indent=2, sort_keys=True))
    else:
        print(f"cumulative staked:   S/ {summary['cumulative_staked']:.2f}")
        print(f"realized return:     S/ {summary['realized_return']:.2f}")
        print(f"net:                 S/ {summary['net']:+.2f}")
        print(f"actual net per play: S/ {summary['actual_net_per_play']:+.4f}")
        print(f"theoretical EV/play: S/ {summary['theoretical_ev_per_play']:+.4f}")
        print(f"variance vs theory:  S/ {summary['variance_vs_theoretical_ev']:+.4f}")
        print(f"plays with plan:     {summary['plays_with_plan']}")
        print(f"plan-expected prize: S/ {summary['plan_expected_prize']:.2f}")
        print(f"variance vs plan:    S/ {summary['variance_vs_plan']:+.2f}")
        print(f"pending entries:     {summary['pending_entries']}")
    return EXIT_OK


def _draw_number_for_date(store: Store, draw_date: str) -> int:
    """Resolve a draw date to its stored draw number (exit 3 when absent)."""
    from datetime import date as _date

    from hunch.errors import PreconditionError

    target = _date.fromisoformat(draw_date)
    for draw in store.list_draws():
        if draw.draw_date == target:
            return draw.draw_number
    raise PreconditionError(
        f"official result for draw {draw_date} is not in the store — run `hunch ingest` first"
    )


def resolve_draw_number(store: Store, draw_date: str) -> int:
    """Resolve a draw date to its stored draw number; next-number fallback for
    a draw whose official result is not ingested yet (log add precedes settle)."""
    from datetime import date as _date

    target = _date.fromisoformat(draw_date)
    draws = store.list_draws()
    for draw in draws:
        if draw.draw_date == target:
            return draw.draw_number
    return max(d.draw_number for d in draws) + 1


if __name__ == "__main__":
    raise SystemExit(main())
