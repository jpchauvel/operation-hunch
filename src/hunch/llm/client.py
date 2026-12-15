"""Kilo/Globant LLM rationale layer (FR-013, constitution Principle I).

The LLM is a leaf: it receives only the plan's computed JSON and returns
rationale text. Every numeric token in the rationale is post-validated against
the computed values; ungrounded claims trigger one regeneration and then a hard
error. The API key comes exclusively from `KILO_API_KEY`; an unset key
degrades to the deterministic `llm_unavailable` rationale.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any

from hunch.errors import HunchError

DEFAULT_BASE_URL = "https://api.clients.globant.com/chat/completions"
DEFAULT_MODEL = "globant_dgx/GLM-5.3-Flash"
LLM_UNAVAILABLE = "llm_unavailable"

_NUMERIC_TOKEN = re.compile(r"\d+(?:[.,]\d+)?")

_PROMPT_TEMPLATE = (
    "You write a short rationale (2-3 sentences) for a recommended lottery play. "
    "You may ONLY cite numbers that appear in the JSON below; every quantitative "
    "claim must be traceable to a value in that JSON. Do not invent or compute "
    "new numbers. Do not add any numbers of your own.\n\n"
    "Computed values JSON:\n{computed}\n"
)


def is_available() -> bool:
    return bool(os.environ.get("KILO_API_KEY"))


def ungrounded_numeric_claims(text: str, computed_values: dict[str, float]) -> list[str]:
    """Return numeric tokens in `text` that do not appear in `computed_values`."""
    allowed: set[str] = set()
    for value in computed_values.values():
        value = float(value)
        allowed.add(str(int(value)) if value.is_integer() else str(round(value, 8)))
        allowed.add(f"{value:.2f}")
        allowed.add(f"{value:,.2f}")
        allowed.add(f"{value:.4f}")
        allowed.add(f"{value:.6f}")
        allowed.add(f"{value:.6f}".rstrip("0").rstrip("."))
        allowed.add(f"{value:.4f}".rstrip("0").rstrip("."))
    tokens = [t.replace(",", "") for t in _NUMERIC_TOKEN.findall(text)]
    return [t for t in tokens if t not in allowed]


def generate_rationale(computed_values: dict[str, float], computed_json: dict) -> str:
    """Generate a rationale grounded in `computed_json`; validates numeric claims.

    One regeneration is attempted on ungrounded claims; a second violation
    aborts with exit 1 (HunchError). Caller falls back to "llm_unavailable"
    when KILO_API_KEY is unset.
    """
    from openai import OpenAI

    client = OpenAI(
        api_key=os.environ["KILO_API_KEY"],
        base_url=os.environ.get("KILO_BASE_URL", DEFAULT_BASE_URL),
    )
    model = os.environ.get("KILO_MODEL", DEFAULT_MODEL)
    messages = [
        {
            "role": "user",
            "content": _PROMPT_TEMPLATE.format(computed=json.dumps(computed_json, sort_keys=True)),
        }
    ]
    last_offenders: list[str] = []
    typed_messages: list[Any] = list(messages)
    for _attempt in range(2):  # one regeneration (FR-013)
        response = client.chat.completions.create(
            model=model,
            temperature=0,
            messages=typed_messages,
        )
        text = (response.choices[0].message.content or "").strip()
        last_offenders = ungrounded_numeric_claims(text, computed_values)
        if not last_offenders:
            return text
        typed_messages.append({"role": "assistant", "content": text})
        typed_messages.append(
            {
                "role": "user",
                "content": "Your rationale cited numbers not present in the computed values: "
                f"{last_offenders}. Rewrite it citing only values from the JSON.",
            }
        )
    raise HunchError(
        "LLM rationale contained ungrounded numeric claims after one regeneration: "
        + ", ".join(last_offenders)
    )
