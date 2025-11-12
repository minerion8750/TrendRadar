"""Pydantic models for Bronze/Silver/Gold layers."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class BronzeItem(BaseModel):
    id: str
    platform: str
    platform_item_id: str | None = None
    title: str
    url: str
    canonical_url: str
    rank: int | None = None
    category: str | None = None
    hot_value: float | None = None
    fetch_time: datetime
    publish_time: datetime | None = None
    first_seen: datetime
    last_seen: datetime
    seen_count: int
    is_new: bool
    matched_keywords: list[str] = Field(default_factory=list)
    keyword_dict_version: str
    source_adapter_version: str
    code_commit_sha: str
    notes: dict[str, Any] | None = None


class SilverItem(BronzeItem):
    source_name: str
    source_section: str | None = None
    site_name: str | None = None
    summary: str | None = None
    lang: str | None = None
    day: str


class GoldItem(BaseModel):
    id: str
    canonical_url: str
    platform: str
    source_name: str
    matched_keywords: list[str]
    score_rank_norm: float | None = None
    score_freq: float | None = None
    score_hot_norm: float | None = None
    score_total: float
    platform_coverage: int
    persistence_hours: float | None = None
    first_seen: datetime
    last_seen: datetime


class GoldTopic(BaseModel):
    key: str
    day: str
    score: float
    new_items: int


class GoldMeta(BaseModel):
    weights: tuple[float, float, float]
    cluster_threshold: float
    score_hot_strategy: Literal["minmax", "zscore"]
    keyword_dict_version: str
    silver_version: str
    generated_at: datetime


__all__ = ["BronzeItem", "SilverItem", "GoldItem", "GoldTopic", "GoldMeta"]
