"""Hunch Model candidates (Gate-gated influence only, Principle II)."""

from __future__ import annotations

from hunch.models.base import HunchModel, RandomModel
from hunch.models.registry import get, known_model_ids, register


def _register_builtin() -> None:
    from hunch.models.rf import RandomForestModel

    register(RandomForestModel)


_register_builtin()

__all__ = ["HunchModel", "RandomModel", "get", "known_model_ids", "register"]
