"""Configuration loading for Hotstore."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Dict, List

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .utils.hashing import file_sha1


class KeywordRule(BaseModel):
    """Representation of a keyword rule set."""

    id: str
    description: str | None = None
    must: List[str] = Field(default_factory=list)
    any: List[str] = Field(default_factory=list)
    exclude: List[str] = Field(default_factory=list)

    model_config = ConfigDict(extra="ignore")


class KeywordsConfig(BaseModel):
    """Keyword collection used for tagging."""

    groups: List[KeywordRule]

    @property
    def content_hash(self) -> str:
        return file_sha1(self._source_path)

    def set_source_path(self, path: Path) -> None:
        self._source_path = path


class TimeActive(BaseModel):
    start: str | date | None = None
    end: str | date | None = None

    def model_post_init(self, __context: Any) -> None:
        if isinstance(self.start, date):
            self.start = self.start.isoformat()
        if isinstance(self.end, date):
            self.end = self.end.isoformat()


class SourceConfig(BaseModel):
    """Configuration for a single source adapter."""

    id: str
    type: str
    enabled: bool = True
    top_k: int = 50
    respect_robots: bool = True
    rate_limit: float | None = None
    headers: Dict[str, str] = Field(default_factory=dict)
    time_active: TimeActive | None = None
    sort_semantics: str | None = None
    allow_summary_fetch: bool = False
    platform: str
    section: str | None = None
    adapter_version: str = "0.1"
    options: Dict[str, Any] = Field(default_factory=dict)

    model_config = ConfigDict(extra="ignore")


class SourcesConfig(BaseModel):
    """Configuration wrapper for all sources."""

    sources: List[SourceConfig]

    def enabled_sources(self) -> List[SourceConfig]:
        return [src for src in self.sources if src.enabled]


@dataclass(slots=True)
class AppConfig:
    """Top level configuration for CLI commands."""

    config_dir: Path
    output_dir: Path
    keywords: KeywordsConfig
    sources: SourcesConfig


def load_yaml(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def load_keywords(path: Path) -> KeywordsConfig:
    data = load_yaml(path)
    try:
        cfg = KeywordsConfig.model_validate(data)
    except ValidationError as exc:  # pragma: no cover - exceptional
        raise ValueError(f"Invalid keywords config at {path}: {exc}") from exc
    cfg.set_source_path(path)
    return cfg


def load_sources(path: Path) -> SourcesConfig:
    data = load_yaml(path)
    try:
        return SourcesConfig.model_validate(data)
    except ValidationError as exc:  # pragma: no cover
        raise ValueError(f"Invalid sources config at {path}: {exc}") from exc


def load_app_config(config_dir: Path, output_dir: Path | None = None) -> AppConfig:
    config_dir = config_dir.resolve()
    keywords_path = config_dir / "keywords.yaml"
    sources_path = config_dir / "sources.yaml"
    keywords = load_keywords(keywords_path)
    sources = load_sources(sources_path)
    if output_dir is None:
        output_dir = config_dir.parent / "output"
    output_dir = output_dir.resolve()
    return AppConfig(config_dir=config_dir, output_dir=output_dir, keywords=keywords, sources=sources)


__all__ = [
    "AppConfig",
    "KeywordsConfig",
    "KeywordRule",
    "SourceConfig",
    "SourcesConfig",
    "load_app_config",
    "load_keywords",
    "load_sources",
]
