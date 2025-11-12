"""Gold layer metrics and aggregations."""

from __future__ import annotations

import json
import math
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Iterable, List, Sequence

try:  # pragma: no cover - optional dependency
    import pandas as pd
except Exception:  # pragma: no cover
    pd = None

from ..config import AppConfig
from ..schemas import GoldItem, GoldMeta, GoldTopic, SilverItem
from ..utils.datetime import utc_now
from ..utils.io import ensure_dir, read_jsonl, write_jsonl
from ..utils.logging import get_logger


def daterange(start: datetime, end: datetime) -> List[str]:
    if start > end:
        start, end = end, start
    if pd is None:
        delta = (end.date() - start.date()).days
        return [(start.date() + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(delta + 1)]
    rng = pd.date_range(start=start, end=end, freq="D")
    return [dt.strftime("%Y-%m-%d") for dt in rng]


class GoldBuilder:
    def __init__(self, app_config: AppConfig):
        self.app_config = app_config
        self.logger = get_logger()

    def _load_silver(self, days: Sequence[str]) -> List[SilverItem]:
        records: List[SilverItem] = []
        for day in days:
            parquet_path = self.app_config.output_dir / "silver" / f"date={day}" / f"silver_{day}.parquet"
            json_path = parquet_path.with_suffix(".jsonl")
            if parquet_path.exists() and pd is not None:
                df = pd.read_parquet(parquet_path)
                rows = df.to_dict(orient="records")
            elif json_path.exists():
                rows = read_jsonl(json_path)
            else:
                continue
            for row in rows:
                records.append(SilverItem.model_validate(row))
        return records

    def _platform_stats(self, items: Iterable[SilverItem]) -> dict[str, dict[str, float]]:
        per_platform: dict[str, dict[str, float]] = {}
        grouped: dict[str, list[SilverItem]] = defaultdict(list)
        for item in items:
            grouped[item.platform].append(item)
        for platform, group in grouped.items():
            ranks = [item.rank for item in group if item.rank is not None]
            hot_values = [item.hot_value for item in group if item.hot_value is not None]
            per_platform[platform] = {
                "max_rank": max(ranks) if ranks else None,
                "min_hot": min(hot_values) if hot_values else None,
                "max_hot": max(hot_values) if hot_values else None,
            }
        return per_platform

    def _score_rank(self, rank: int | None, max_rank: float | None) -> float | None:
        if rank is None or not max_rank:
            return None
        return max(0.0, (max_rank - (rank - 1)) / max_rank)

    def _score_hot(self, value: float | None, stats: dict[str, float]) -> float | None:
        if value is None or stats.get("min_hot") is None or stats.get("max_hot") is None:
            return None
        min_hot = stats["min_hot"]
        max_hot = stats["max_hot"]
        if max_hot == min_hot:
            return 1.0
        return (value - min_hot) / (max_hot - min_hot)

    def _compute_items(self, items: List[SilverItem], weights: tuple[float, float, float]) -> List[GoldItem]:
        stats = self._platform_stats(items)
        gold_items: List[GoldItem] = []
        for item in items:
            platform_stats = stats.get(item.platform, {})
            rank_norm = self._score_rank(item.rank, platform_stats.get("max_rank"))
            hot_norm = self._score_hot(item.hot_value, platform_stats)
            freq_score = math.log1p(item.seen_count)
            score_total = (
                (weights[0] * (rank_norm or 0.0))
                + (weights[1] * freq_score)
                + (weights[2] * (hot_norm or 0.0))
            )
            gold_items.append(
                GoldItem(
                    id=item.id,
                    canonical_url=item.canonical_url,
                    platform=item.platform,
                    source_name=item.source_name,
                    matched_keywords=item.matched_keywords,
                    score_rank_norm=rank_norm,
                    score_freq=freq_score,
                    score_hot_norm=hot_norm,
                    score_total=score_total,
                    platform_coverage=1,
                    persistence_hours=(item.last_seen - item.first_seen).total_seconds() / 3600
                    if item.last_seen and item.first_seen
                    else None,
                    first_seen=item.first_seen,
                    last_seen=item.last_seen,
                )
            )
        return gold_items

    def _topics(self, items: List[GoldItem]) -> List[GoldTopic]:
        grouped: dict[tuple[str, ...], list[GoldItem]] = defaultdict(list)
        for item in items:
            key = tuple(sorted(item.matched_keywords)) or ("unlabeled",)
            grouped[key].append(item)
        topics: List[GoldTopic] = []
        for key, group in grouped.items():
            by_day: dict[str, list[GoldItem]] = defaultdict(list)
            for item in group:
                day = item.first_seen.strftime("%Y-%m-%d")
                by_day[day].append(item)
            for day, items_in_day in by_day.items():
                topics.append(
                    GoldTopic(
                        key="|".join(key),
                        day=day,
                        score=sum(item.score_total for item in items_in_day),
                        new_items=sum(1 for item in items_in_day if item.first_seen == item.last_seen),
                    )
                )
        return topics

    def run(
        self,
        start: datetime,
        end: datetime,
        weights: tuple[float, float, float],
        cluster_threshold: float,
    ) -> dict:
        days = daterange(start, end)
        if not days:
            return {"items": [], "topics": [], "items_path": "", "topics_path": "", "meta_path": ""}
        silver_records = self._load_silver(days)
        gold_items = self._compute_items(silver_records, weights)
        topics = self._topics(gold_items)

        gold_dir = ensure_dir(self.app_config.output_dir / "gold")
        items_path = gold_dir / f"items_{days[0]}_{days[-1]}.parquet"
        topics_path = gold_dir / f"topics_{days[0]}_{days[-1]}.parquet"
        if pd is not None:
            pd.DataFrame([item.model_dump() for item in gold_items]).to_parquet(items_path, index=False)
            pd.DataFrame([topic.model_dump() for topic in topics]).to_parquet(topics_path, index=False)
        else:
            write_jsonl(items_path.with_suffix(".jsonl"), [item.model_dump() for item in gold_items])
            write_jsonl(topics_path.with_suffix(".jsonl"), [topic.model_dump() for topic in topics])
            items_path = items_path.with_suffix(".jsonl")
            topics_path = topics_path.with_suffix(".jsonl")

        meta = GoldMeta(
            weights=weights,
            cluster_threshold=cluster_threshold,
            score_hot_strategy="minmax",
            keyword_dict_version=self.app_config.keywords.content_hash,
            silver_version=self.app_config.sources.sources[0].adapter_version if self.app_config.sources.sources else "unknown",
            generated_at=utc_now(),
        )
        meta_path = gold_dir / "gold_meta.json"
        meta_path.write_text(json.dumps(meta.model_dump(mode="json"), indent=2, ensure_ascii=False), encoding="utf-8")

        return {
            "items_path": str(items_path),
            "topics_path": str(topics_path),
            "meta_path": str(meta_path),
            "items": gold_items,
            "topics": topics,
        }


__all__ = ["GoldBuilder"]
