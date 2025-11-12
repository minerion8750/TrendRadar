"""Mock collector that yields deterministic items for testing."""

from __future__ import annotations

from datetime import datetime, UTC
from typing import List

from .base import RawItem, register_collector


class MockCollector:
    id = "mock"

    def __init__(self, options: dict | None = None):
        self.items = options.get("items") if options else None

    def fetch(self, top_k: int) -> List[RawItem]:
        if self.items:
            values = self.items[:top_k]
        else:
            values = [
                {
                    "title": "Example hot topic",
                    "url": "https://example.com/a",
                    "rank": 1,
                    "category": "demo",
                },
                {
                    "title": "Example hot topic",
                    "url": "https://example.com/a?ref=dup",
                    "rank": 2,
                    "category": "demo",
                },
                {
                    "title": "Another topic",
                    "url": "https://example.com/b",
                    "rank": 3,
                    "category": "demo",
                },
            ][:top_k]
        return [RawItem(**value) for value in values]


@register_collector("mock")
def _factory(options: dict) -> MockCollector:
    return MockCollector(options)


__all__ = ["MockCollector"]
