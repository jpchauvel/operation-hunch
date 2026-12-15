"""Fetcher/parser for the Tinka results archive (read-only, Principle III).

`fetch_source` accepts an http(s) URL or a local file path (recorded fixtures).
Two page shapes are supported:

- `parse_results_page` — the pinned single-table historical page
  (`<table id="historico">`, 7 columns);
- `parse_draw_index` + `parse_draw_page` — the live archive
  (tinkaresultados.com): an index page enumerating per-draw detail pages
  (`jugada-<n>-del-<d>-<m>-<yyyy>`) carrying the full draw record.

Missing cells arrive as "" or "—" and are interpreted by the normalizer as
explicitly absent (FR-002) — the parsers never guess.
"""

from __future__ import annotations

import re
from pathlib import Path

import requests
from bs4 import BeautifulSoup

DEFAULT_SOURCE_URL = "https://www.tinkaresultados.com/sorteos-historicos"
_DRAW_LINK_RE = re.compile(
    r"^(?:https?://[^/]+)?/sorteos-historicos/jugada-(\d+)-del-\d+-\d+-\d{4}$"
)
_USER_AGENT = "OperationHunch/0.1 (advisory harness; read-only public results)"

# canonical tier names per data-model.md TIER naming; "+ boliyapa" variants are
# kept as separately-named tiers (never merged into the canonical one)
_TIER_NAMES = {
    "6 aciertos": "Sena",
    "5 aciertos": "Cinco",
    "4 aciertos": "Cuatro",
    "3 aciertos": "Tres",
}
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


def parse_draw_index(html_text: str) -> list[str]:
    """Extract the per-draw detail-page URLs from an archive index page.

    Returns the raw hrefs in page order (newest first); empty when the page
    is not a draw index.
    """
    soup = BeautifulSoup(html_text, "html.parser")
    links: list[str] = []
    for a in soup.find_all("a", href=True):
        href = str(a.get("href", "")).strip()
        if _DRAW_LINK_RE.match(href) and href not in links:
            links.append(href)
    return links


def _parse_money(raw: str) -> str:
    """'S/ 13'329,424' → '13329424' (thousands separators only, no decimals)."""
    cleaned = raw.replace("S/", "").replace("'", "").replace(" ", "").strip()
    return cleaned.replace(",", "")


def parse_draw_page(html_text: str) -> dict[str, str] | None:
    """Parse one per-draw detail page into a raw row for the normalizer.

    Returns None when the page is not a draw page (index, 404, …). The live
    source publishes a 3-ball "Sí o sí" combo; the schema's single-int
    `si_o_si` field cannot represent it, so it is stored explicitly absent.
    """
    soup = BeautifulSoup(html_text, "html.parser")
    heading = soup.find("h1")
    if heading is None:
        return None
    match = re.search(r"Sorteo (\d+)", heading.get_text())
    if match is None:
        return None  # index/404 page — not a draw
    draw_number = match.group(1)

    meta_time = soup.find("time", attrs={"datetime": True})
    raw_datetime = str(meta_time.get("datetime", "")).strip() if meta_time is not None else ""
    if not raw_datetime:
        return None
    draw_date = raw_datetime  # already ISO (e.g. 2026-12-13)

    numbers = "—"
    boliyapa = "—"
    si_o_si = "—"
    balls_box = soup.find("div", class_="balls")
    if balls_box is not None:
        balls = [b.get_text(strip=True) for b in balls_box.select(".ball")]
        if balls:
            numbers = ",".join(balls)
    extras = soup.find("div", class_="result-extras")
    if extras is not None:
        for box in extras.find_all("div", recursive=False):
            label = box.find("strong")
            if label is None:
                continue
            name = label.get_text(strip=True).lower()
            if name == "boliyapa":
                bonus = box.select(".ball--bonus, .ball")
                if bonus:
                    boliyapa = bonus[0].get_text(strip=True)
            # "Sí o sí" publishes a 3-ball combo — not representable as one
            # int (FR-002: never guess); left explicitly absent.

    pozo = "—"
    prizes = "—"
    table = soup.find("table")
    if table is not None:
        tiers: list[str] = []
        for tr in table.find_all("tr"):
            cells = [td.get_text(strip=True) for td in tr.find_all("td")]
            if len(cells) < 3:
                continue  # header rows carry <th> only
            category, winners, prize = cells[0], cells[1], cells[2]
            if category.lower().startswith("sí o sí"):
                continue  # separate product, not a Tinka tier
            money = _parse_money(prize)
            if not money.replace(".", "", 1).isdigit():
                continue  # unparseable prize — skip, never guess
            base = _TIER_NAMES.get(category)
            if base:
                tier_name = base
            else:
                base_variant = _TIER_NAMES.get(category.replace("+ boliyapa", "").strip())
                tier_name = f"{base_variant} Boliyapa" if base_variant else category.title()
            tiers.append(f"{tier_name}: {winners or '—'} x {money}")
            if category == "6 aciertos":
                pozo = money  # the Sena prize IS the accumulated Pozo Millonario
        prizes = "; ".join(tiers) if tiers else "—"

    return {
        "draw_number": draw_number,
        "draw_date": draw_date,
        "numbers": numbers,
        "boliyapa": boliyapa,
        "si_o_si": si_o_si,
        "pozo_amount": pozo,
        "prizes": prizes,
    }
