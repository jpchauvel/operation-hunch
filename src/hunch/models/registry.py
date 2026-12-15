"""Model registry: maps model ids to factories (Gate-gated influence only)."""

from __future__ import annotations

from hunch.models.base import HunchModel, RandomModel
from hunch.store.store import POOL_SIZE

_REGISTRY: dict[str, type[HunchModel]] = {
    RandomModel.model_id: RandomModel,
}


def register(model_cls: type[HunchModel]) -> None:
    _REGISTRY[model_cls.model_id] = model_cls


def get(model_id: str) -> HunchModel | None:
    cls = _REGISTRY.get(model_id)
    return cls() if cls else None


def known_model_ids() -> list[str]:
    return sorted(_REGISTRY)
