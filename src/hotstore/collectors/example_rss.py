"""Example RSS collector using feedparser with graceful fallback."""

from __future__ import annotations

from pathlib import Path
from typing import List
from xml.etree import ElementTree

try:  # pragma: no cover - optional dependency
    import feedparser
except Exception:  # pragma: no cover
    feedparser = None

from .base import RawItem, register_collector


class ExampleRSSCollector:
    id = "example_rss"

    def __init__(self, options: dict):
        feed_path = options.get("feed_path")
        if not feed_path:
            raise ValueError("feed_path is required for ExampleRSSCollector")
        self.feed_path = Path(feed_path)
        if not self.feed_path.exists():
            raise FileNotFoundError(f"Feed file not found: {self.feed_path}")

    def _parse_with_feedparser(self, top_k: int) -> List[RawItem]:
        parsed = feedparser.parse(self.feed_path.as_posix())
        items: List[RawItem] = []
        for idx, entry in enumerate(parsed.entries[:top_k], start=1):
            category = None
            if getattr(entry, "tags", None):
                first_tag = entry.tags[0]
                category = getattr(first_tag, "term", None)
            items.append(
                RawItem(
                    title=entry.title,
                    url=entry.link,
                    rank=idx,
                    category=category,
                    hot_value=None,
                    platform_item_id=getattr(entry, "id", None),
                    publish_time=getattr(entry, "published", None),
                )
            )
        return items

    def _parse_with_etree(self, top_k: int) -> List[RawItem]:
        tree = ElementTree.parse(self.feed_path)
        root = tree.getroot()
        items: List[RawItem] = []
        for idx, item in enumerate(root.findall(".//item")[:top_k], start=1):
            title = item.findtext("title", default="")
            link = item.findtext("link", default="")
            guid = item.findtext("guid")
            pubdate = item.findtext("pubDate")
            category = item.findtext("category")
            items.append(
                RawItem(
                    title=title,
                    url=link,
                    rank=idx,
                    category=category,
                    hot_value=None,
                    platform_item_id=guid,
                    publish_time=pubdate,
                )
            )
        return items

    def fetch(self, top_k: int) -> List[RawItem]:
        if feedparser:
            return self._parse_with_feedparser(top_k)
        return self._parse_with_etree(top_k)


@register_collector("example_rss")
def _factory(options: dict) -> ExampleRSSCollector:
    return ExampleRSSCollector(options)


__all__ = ["ExampleRSSCollector"]
