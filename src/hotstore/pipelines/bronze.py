"""Bronze pipeline: collect raw items and maintain append-only storage."""

from __future__ import annotations

from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Dict, Iterable, List

from ..collectors.base import RawItem, create_collector
from ..config import AppConfig, SourceConfig
from ..schemas import BronzeItem
from ..utils.datetime import format_ts, to_day, utc_now
from ..utils.git import current_commit_sha
from ..utils.hashing import hash_id
from ..utils.io import ensure_dir, write_jsonl
from ..utils.keywords import match_keywords
from ..utils.logging import get_logger
from ..utils.state import ItemState, StateStore
from ..utils.url import normalize_url


class BronzeCollector:
    """Orchestrates collectors and maintains Bronze storage."""

    def __init__(self, app_config: AppConfig, state_store: StateStore):
        self.app_config = app_config
        self.state_store = state_store
        self.logger = get_logger()

    def _select_sources(self, source_ids: Iterable[str] | None = None) -> List[SourceConfig]:
        enabled = self.app_config.sources.enabled_sources()
        if not source_ids or "all" in source_ids:
            return enabled
        lookup = {src.id: src for src in enabled}
        return [lookup[sid] for sid in source_ids if sid in lookup]

    def _parse_publish_time(self, value: str | None) -> datetime | None:
        if not value:
            return None
        try:
            parsed = parsedate_to_datetime(value)
        except (TypeError, ValueError):
            return None
        if parsed is None:
            return None
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=UTC)
        return parsed.astimezone(UTC)

    def _normalize(
        self, source: SourceConfig, raw: RawItem, fetched_at: datetime, keyword_hash: str
    ) -> BronzeItem:
        canonical = normalize_url(raw.url)
        item_id = hash_id(source.platform, canonical or raw.title)

        state = self.state_store.get(item_id)
        is_new = state is None
        if state is None:
            state = ItemState(id=item_id, first_seen=fetched_at, last_seen=fetched_at, seen_count=1)
        else:
            state.last_seen = fetched_at
            state.seen_count += 1
        self.state_store.upsert(state)

        matched = match_keywords(
            raw.title,
            [group.model_dump() for group in self.app_config.keywords.groups],
        )

        bronze = BronzeItem(
            id=item_id,
            platform=source.platform,
            platform_item_id=raw.platform_item_id,
            title=raw.title,
            url=raw.url,
            canonical_url=canonical,
            rank=raw.rank,
            category=raw.category,
            hot_value=raw.hot_value,
            fetch_time=fetched_at,
            publish_time=self._parse_publish_time(raw.publish_time),
            first_seen=state.first_seen,
            last_seen=state.last_seen,
            seen_count=state.seen_count,
            is_new=is_new,
            matched_keywords=matched,
            keyword_dict_version=keyword_hash,
            source_adapter_version=source.adapter_version,
            code_commit_sha=current_commit_sha(),
            notes={"collector": source.id, **raw.extra} if raw.extra else {"collector": source.id},
        )
        return bronze

    def run(
        self,
        source_ids: Iterable[str] | None,
        top_k: int | None,
        allow_summary_fetch: bool,
    ) -> dict:
        fetched_at = utc_now()
        keyword_hash = self.app_config.keywords.content_hash
        selected = self._select_sources(source_ids)
        batch_records: List[BronzeItem] = []
        dedup_by_url: Dict[str, BronzeItem] = {}
        dedup_by_key: Dict[tuple[str, str], BronzeItem] = {}
        raw_count = 0

        for source in selected:
            collector = create_collector(source.type, source.options)
            limit = top_k or source.top_k
            raw_items = collector.fetch(limit)
            raw_count += len(raw_items)
            for raw in raw_items:
                canonical = normalize_url(raw.url)
                key = canonical or ""
                if key and key in dedup_by_url:
                    continue
                if key:
                    dedup_by_url[key] = None  # type: ignore
                if not key:
                    pt_key = (source.platform, raw.title)
                    if pt_key in dedup_by_key:
                        continue
                    dedup_by_key[pt_key] = None  # type: ignore
                bronze = self._normalize(source, raw, fetched_at, keyword_hash)
                batch_records.append(bronze)

        day_str = to_day(fetched_at)
        batch_name = f"news_{format_ts(fetched_at)}.jsonl"
        output_dir = ensure_dir(self.app_config.output_dir / "raw" / f"date={day_str}")
        output_path = output_dir / batch_name
        write_jsonl(output_path, [rec.model_dump(mode="json") for rec in batch_records])

        stats = {
            "fetched": raw_count,
            "written": len(batch_records),
            "new": sum(1 for rec in batch_records if rec.is_new),
            "keyword_dict_version": keyword_hash,
            "run_time": fetched_at.isoformat(),
            "sources": [source.id for source in selected],
            "output": str(output_path),
            "allow_summary_fetch": allow_summary_fetch,
        }
        return {"records": batch_records, "stats": stats, "output": str(output_path)}


__all__ = ["BronzeCollector"]
