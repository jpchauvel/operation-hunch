"""Fetcher/parser for the official Tinka results pages (read-only, Principle III).

`fetch_source` accepts an http(s) URL or a local file path (recorded fixtures);
`parse_results_page` turns a results page into raw row dicts for the normalizer.
"""

from __future__ import annotations

from pathlib import Path

import requests
from bs4 import BeautifulSoup

DEFAULT_SOURCE_URL = "https://www.tinka.pe/resultados-historicos"
_USER_AGENT = "OperationHunch/0.1 (advisory harness; read-only public results)"


def fetch_source(source: str) -> str:
    """Return the page text for an http(s) URL or a local file path."""
    if source.startswith(("http://", "https://")):
        response = requests.get(source, timeout=30, headers={"User-Agent": _USER_AGENT})
        response.raise_for_status()
        return response.text
    return Path(source).read_text(encoding="utf-8")


def parse_results_page(html_text: str) -> list[dict[str, str]]:
    """Parse the historical results table into raw cell strings.

    Missing cells arrive as "" or "—" and are interpreted by the normalizer as
    explicitly absent (FR-002) — the parser never guesses.
    """
    soup = BeautifulSoup(html_text, "html.parser")
    table = soup.find("table", id="historico") or soup.find("table")
    if table is None:
        return []
    body = table.find("tbody") or table
    rows: list[dict[str, str]] = []
    for tr in body.find_all("tr"):
        cells = [td.get_text(strip=True) for td in tr.find_all("td")]
        if len(cells) < 7:
            continue  # header or malformed layout row — not a draw
        rows.append(
            {
                "draw_number": cells[0],
                "draw_date": cells[1],
                "numbers": cells[2],
                "boliyapa": cells[3],
                "si_o_si": cells[4],
                "pozo_amount": cells[5],
                "prizes": cells[6],
            }
        )
    return rows
