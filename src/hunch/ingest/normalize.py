"""Normalizer: raw results-page rows → Draw records.

Honours data-model.md `Draw.numbers` (6 distinct pool values) and the
explicit-absence semantics of FR-002: unpublished cells ("", "—") become None,
never a guess or a default. A row without a usable draw identity or numbers is
a partially scraped draw and is rejected (never stored).
"""

from __future__ import annotations

from datetime import date

from hunch.store.store import POOL_SIZE, Draw, PrizeTier, validate_numbers

ABSENT_MARKERS = {"", "—", "-"}


class PartialDrawError(ValueError):
    """The source row does not contain a complete, valid draw."""


def _clean(value: str) -> str:
    return value.strip()


def _is_absent(value: str) -> bool:
    return _clean(value) in ABSENT_MARKERS


def _optional_int(value: str) -> int | None:
    if _is_absent(value):
        return None
    return int(_clean(value))


def _optional_money(value: str) -> float | None:
    if _is_absent(value):
        return None
    return float(_clean(value).replace(",", ""))


def parse_prize_tiers(raw: str) -> tuple:
    """Parse 'Sena: 0 x 500,000.00; Tres: 900 x 20.00' — any component may be absent."""
    if _is_absent(raw):
        return ()
    tiers = []
    for part in raw.split(";"):
        part = part.strip()
        if not part:
            continue
        name, _, rest = part.partition(":")
        winners_raw, _, prize_raw = rest.partition("x")
        tiers.append((name.strip(), _optional_int(winners_raw), _optional_money(prize_raw)))
    return tuple(tiers)


def normalize_draw(
    raw: dict[str, str], regime_id: int | None = None, pool_size: int = POOL_SIZE
) -> Draw:
    """Normalize one raw row; raises PartialDrawError for incomplete/invalid draws."""
    try:
        draw_number = int(_clean(raw["draw_number"]))
    except (KeyError, ValueError) as exc:
        raise PartialDrawError(
            f"missing or invalid draw number: {raw.get('draw_number')!r}"
        ) from exc
    try:
        draw_date = date.fromisoformat(_clean(raw["draw_date"]))
    except (KeyError, ValueError) as exc:
        raise PartialDrawError(f"missing or invalid draw date: {raw.get('draw_date')!r}") from exc

    raw_numbers = _clean(raw.get("numbers", ""))
    if _is_absent(raw_numbers):
        raise PartialDrawError(
            f"draw {draw_number}: winning numbers not published (partial scrape)"
        )
    try:
        numbers = tuple(int(n) for n in raw_numbers.split(","))
    except ValueError as exc:
        raise PartialDrawError(f"draw {draw_number}: unparseable numbers {raw_numbers!r}") from exc
    try:
        validate_numbers(numbers, pool_size)
    except ValueError as exc:
        raise PartialDrawError(f"draw {draw_number}: {exc}") from exc

    return Draw(
        draw_number=draw_number,
        draw_date=draw_date,
        numbers=tuple(sorted(numbers)),
        boliyapa=_optional_int(raw.get("boliyapa", "—")),
        si_o_si=_optional_int(raw.get("si_o_si", "—")),
        pozo_amount=_optional_money(raw.get("pozo_amount", "—")),
        prize_tiers=tuple(
            PrizeTier(tier_name=name, winners=winners, prize_amount=prize)
            for name, winners, prize in parse_prize_tiers(raw.get("prizes", "—"))
        ),
    )
