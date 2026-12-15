"""Regenerate the pinned fixture snapshots in tests/fixtures/ deterministically.

Run once (already committed); re-run only when the fixture contract itself changes:
    uv run python scripts/generate_fixtures.py

The fixture models La Tinka history with:
- two regimes (1 draw/week, then 2 draws/week),
- one cancelled draw number (recorded as a gap by ingestion),
- draws with explicitly-absent optional fields (pozo, boliyapa, si_o_si, prize tiers).
"""

from __future__ import annotations

import html
import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np

FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures"
POOL_SIZE = 53
START_NUMBER = 1001

REGIMES = [
    {
        "name": "classic",
        "pool_size": POOL_SIZE,
        "draws_per_week": 1,
        "effective_from": "2024-01-03",
        "effective_to": "2024-02-21",
    },
    {
        "name": "expanded",
        "pool_size": POOL_SIZE,
        "draws_per_week": 2,
        "effective_from": "2024-02-28",
        "effective_to": None,
    },
]


def draw_dates() -> list[date]:
    # Regime 1: one draw per week on Wednesdays.
    dates = [date(2024, 1, 3) + timedelta(weeks=i) for i in range(7)]
    # Regime 2: Wednesdays + Sundays until end of August 2024.
    day = date(2024, 2, 28)
    while day <= date(2024, 8, 31):
        if day.weekday() in (2, 6):  # Wednesday, Sunday
            dates.append(day)
        day += timedelta(days=1)
    return dates


def main() -> None:
    rng = np.random.Generator(np.random.PCG64(2026))
    cancelled_numbers = {1040}
    no_pozo = {1003, 1017, 1049}
    no_boliyapa = {1005, 1031}
    no_si_o_si = {1009, 1053}
    no_prizes = {1012, 1037, 1058}

    draws = []
    number = START_NUMBER
    for day in draw_dates():
        if number in cancelled_numbers:
            number += 1
            continue
        numbers = sorted(
            int(n) for n in rng.choice(np.arange(1, POOL_SIZE + 1), size=6, replace=False)
        )
        pozo = None if number in no_pozo else round(float(rng.uniform(500_000, 15_000_000)), 2)
        tiers = None
        if number not in no_prizes:
            tiers = [
                {
                    "tier": "Sena",
                    "winners": int(rng.integers(0, 2)),
                    "prize": round(float(rng.uniform(100_000, 2_000_000)), 2),
                },
                {
                    "tier": "Cinco",
                    "winners": int(rng.integers(0, 8)),
                    "prize": round(float(rng.uniform(5_000, 50_000)), 2),
                },
                {
                    "tier": "Cuatro",
                    "winners": int(rng.integers(20, 120)),
                    "prize": round(float(rng.uniform(100, 800)), 2),
                },
                {
                    "tier": "Tres",
                    "winners": int(rng.integers(500, 3000)),
                    "prize": round(float(rng.uniform(10, 60)), 2),
                },
            ]
        draws.append(
            {
                "draw_number": number,
                "draw_date": day.isoformat(),
                "numbers": numbers,
                "boliyapa": None if number in no_boliyapa else int(rng.integers(1, POOL_SIZE + 1)),
                "si_o_si": None if number in no_si_o_si else int(rng.integers(1, POOL_SIZE + 1)),
                "pozo_amount": pozo,
                "prize_tiers": tiers,
            }
        )
        number += 1

    snapshot = {"regimes": REGIMES, "draws": draws}
    FIXTURES.mkdir(parents=True, exist_ok=True)
    (FIXTURES / "history.json").write_text(json.dumps(snapshot, indent=2) + "\n")

    rows = []
    for d in draws:
        tiers = d["prize_tiers"]
        tiers_cell = (
            "; ".join(f"{t['tier']}: {t['winners']} x {t['prize']:,.2f}" for t in tiers)
            if tiers
            else "—"
        )
        pozo_cell = f"{d['pozo_amount']:,.2f}" if d["pozo_amount"] is not None else "—"
        boliyapa_cell = str(d["boliyapa"]) if d["boliyapa"] is not None else "—"
        siosi_cell = str(d["si_o_si"]) if d["si_o_si"] is not None else "—"
        rows.append(
            "<tr>"
            f"<td>{d['draw_number']}</td>"
            f"<td>{d['draw_date']}</td>"
            f"<td>{html.escape(', '.join(str(n) for n in d['numbers']))}</td>"
            f"<td>{boliyapa_cell}</td>"
            f"<td>{siosi_cell}</td>"
            f"<td>{pozo_cell}</td>"
            f"<td>{html.escape(tiers_cell)}</td>"
            "</tr>"
        )
    page = (
        '<!DOCTYPE html>\n<html lang="es">\n<head><meta charset="utf-8">'
        "<title>Tinka - Resultados históricos</title></head>\n<body>\n"
        "<h1>Resultados Tinka</h1>\n"
        '<table id="historico">\n<thead><tr><th>Sorteo</th><th>Fecha</th><th>Números</th>'
        "<th>Boliyapa</th><th>Sí o Sí</th><th>Pozo Millonario (S/)</th><th>Premios</th></tr></thead>\n"
        f"<tbody>\n{'\n'.join(rows)}\n</tbody>\n</table>\n</body>\n</html>\n"
    )
    (FIXTURES / "results-page.html").write_text(page)
    print(f"wrote {len(draws)} draws to {FIXTURES}")


if __name__ == "__main__":
    main()
