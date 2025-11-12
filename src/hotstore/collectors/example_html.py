"""Example HTML collector that parses a static page."""

from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path
from typing import List

try:  # pragma: no cover - optional dependency
    from selectolax.parser import HTMLParser as SelectolaxParser
except Exception:  # pragma: no cover
    SelectolaxParser = None

from .base import RawItem, register_collector


class _SimpleHTMLParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.items: list[dict[str, str]] = []
        self._current: dict[str, str] | None = None
        self._capture_text = False
        self._text = ""

    def handle_starttag(self, tag, attrs):
        attrs_dict = dict(attrs)
        if tag == "li" and "data-rank" in attrs_dict:
            self._current = {
                "rank": attrs_dict.get("data-rank", "0"),
                "category": attrs_dict.get("data-category", ""),
            }
        if tag == "a" and self._current is not None:
            self._current["href"] = attrs_dict.get("href", "")
            self._capture_text = True
            self._text = ""

    def handle_endtag(self, tag):
        if tag == "a" and self._current is not None and self._capture_text:
            self._current["title"] = self._text.strip()
            self._capture_text = False
        if tag == "li" and self._current is not None:
            if self._current.get("title"):
                self.items.append(self._current)
            self._current = None

    def handle_data(self, data):
        if self._capture_text:
            self._text += data


class ExampleHTMLCollector:
    id = "example_html"

    def __init__(self, options: dict):
        page_path = options.get("page_path")
        if not page_path:
            raise ValueError("page_path is required for ExampleHTMLCollector")
        self.page_path = Path(page_path)
        if not self.page_path.exists():
            raise FileNotFoundError(f"HTML page not found: {self.page_path}")

    def _parse_with_selectolax(self, html: str, top_k: int) -> List[RawItem]:
        parser = SelectolaxParser(html)
        items: List[RawItem] = []
        for idx, node in enumerate(parser.css("li[data-rank]"), start=1):
            if idx > top_k:
                break
            title_node = node.css_first("a")
            if not title_node:
                continue
            title = title_node.text().strip()
            url = title_node.attributes.get("href", "")
            category = node.attributes.get("data-category")
            items.append(
                RawItem(
                    title=title,
                    url=url,
                    rank=int(node.attributes.get("data-rank", idx)),
                    category=category,
                )
            )
        return items

    def _parse_with_builtin(self, html: str, top_k: int) -> List[RawItem]:
        parser = _SimpleHTMLParser()
        parser.feed(html)
        items: List[RawItem] = []
        for idx, data in enumerate(parser.items[:top_k], start=1):
            items.append(
                RawItem(
                    title=data.get("title", ""),
                    url=data.get("href", ""),
                    rank=int(data.get("rank", idx)),
                    category=data.get("category"),
                )
            )
        return items

    def fetch(self, top_k: int) -> List[RawItem]:
        html = self.page_path.read_text(encoding="utf-8")
        if SelectolaxParser:
            return self._parse_with_selectolax(html, top_k)
        return self._parse_with_builtin(html, top_k)


@register_collector("example_html")
def _factory(options: dict) -> ExampleHTMLCollector:
    return ExampleHTMLCollector(options)


__all__ = ["ExampleHTMLCollector"]
