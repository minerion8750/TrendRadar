"""Collector interfaces and registry."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Protocol


@dataclass(slots=True)
class RawItem:
    title: str
    url: str
    rank: int | None = None
    category: str | None = None
    hot_value: float | None = None
    platform_item_id: str | None = None
    publish_time: str | None = None
    extra: dict[str, str | int | float | None] = field(default_factory=dict)


class BaseCollector(Protocol):
    id: str

    def fetch(self, top_k: int) -> List[RawItem]:
        ...


CollectorFactory = Callable[[dict], BaseCollector]
_REGISTRY: Dict[str, CollectorFactory] = {}


def register_collector(type_name: str) -> Callable[[CollectorFactory], CollectorFactory]:
    def decorator(factory: CollectorFactory) -> CollectorFactory:
        _REGISTRY[type_name] = factory
        return factory

    return decorator


def create_collector(type_name: str, options: dict) -> BaseCollector:
    try:
        factory = _REGISTRY[type_name]
    except KeyError as exc:  # pragma: no cover - configuration error
        raise ValueError(f"Unknown collector type: {type_name}") from exc
    return factory(options)


def available_collectors() -> List[str]:
    return sorted(_REGISTRY.keys())


__all__ = ["RawItem", "BaseCollector", "register_collector", "create_collector", "available_collectors"]
