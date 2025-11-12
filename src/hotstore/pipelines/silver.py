"""Transform Bronze records into standardized Silver records."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Dict, Iterable, List
from urllib.request import urlopen

try:  # pragma: no cover - optional dependency
    import httpx
except Exception:  # pragma: no cover
    httpx = None

try:  # pragma: no cover
    from readability import Document
except Exception:  # pragma: no cover
    Document = None

from ..config import AppConfig, SourceConfig
from ..schemas import BronzeItem, SilverItem
from ..utils.datetime import to_day
from ..utils.io import ensure_dir, read_jsonl, write_parquet
from ..utils.logging import get_logger
from ..utils.url import extract_site_name


def detect_language(text: str) -> str:
    chinese_chars = sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")
    if chinese_chars > len(text) / 4:
        return "zh"
    latin_chars = sum(1 for ch in text if ch.isalpha())
    if latin_chars:
        return "en"
    return "und"


class SilverBuilder:
    def __init__(self, app_config: AppConfig):
        self.app_config = app_config
        self.logger = get_logger()

    def _source_lookup(self) -> Dict[str, SourceConfig]:
        return {src.id: src for src in self.app_config.sources.sources}

    def _load_bronze(self, date: str) -> List[BronzeItem]:
        date_dir = self.app_config.output_dir / "raw" / f"date={date}"
        if not date_dir.exists():
            raise FileNotFoundError(f"No Bronze data for {date}")
        items: List[BronzeItem] = []
        for file in sorted(date_dir.glob("*.jsonl")):
            for row in read_jsonl(file):
                items.append(BronzeItem.model_validate(row))
        return items

    def _fetch_summary(self, url: str) -> str | None:
        if Document is None:
            return None
        try:
            if httpx:
                with httpx.Client(timeout=5.0) as client:
                    response = client.get(url)
                    response.raise_for_status()
                    html = response.text
            else:
                with urlopen(url, timeout=5.0) as resp:
                    html = resp.read().decode("utf-8", errors="ignore")
        except Exception:
            return None
        doc = Document(html)
        summary = doc.short_title()
        if not summary:
            return None
        return summary.strip()

    def _deduplicate(self, items: Iterable[BronzeItem]) -> List[SilverItem]:
        grouped: Dict[str, List[BronzeItem]] = defaultdict(list)
        for item in items:
            grouped[item.canonical_url or item.url].append(item)

        results: List[SilverItem] = []
        sources_by_id = self._source_lookup()

        for canonical, group in grouped.items():
            primary = min(group, key=lambda x: x.rank or 99999)
            source_id = primary.notes.get("collector") if primary.notes else None
            source_cfg = sources_by_id.get(source_id) if source_id else None
            source_name = source_cfg.platform if source_cfg else primary.platform
            summary = None
            if source_cfg and source_cfg.allow_summary_fetch:
                summary = self._fetch_summary(primary.canonical_url or primary.url)
            results.append(
                SilverItem(
                    **primary.model_dump(),
                    source_name=source_name,
                    source_section=source_cfg.section if source_cfg else None,
                    site_name=extract_site_name(primary.canonical_url or primary.url),
                    summary=summary,
                    lang=detect_language(primary.title),
                    day=to_day(primary.fetch_time),
                )
            )
        return results

    def run(self, date: str) -> dict:
        items = self._load_bronze(date)
        silver_records = self._deduplicate(items)
        output_dir = ensure_dir(self.app_config.output_dir / "silver" / f"date={date}")
        output_path = output_dir / f"silver_{date}.parquet"
        write_parquet(output_path, [record.model_dump(mode="python") for record in silver_records])
        if not output_path.exists() and output_path.with_suffix(".jsonl").exists():
            output_path = output_path.with_suffix(".jsonl")
        return {"records": silver_records, "output": str(output_path)}


__all__ = ["SilverBuilder"]
