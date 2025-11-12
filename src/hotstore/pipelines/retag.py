"""Re-tag Silver records with a new keyword dictionary."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, List

import pandas as pd

from ..config import AppConfig, KeywordsConfig, load_keywords
from ..schemas import SilverItem
from ..utils.datetime import utc_now
from ..utils.io import ensure_dir
from ..utils.keywords import match_keywords
from ..utils.logging import get_logger


class RetagPipeline:
    def __init__(self, app_config: AppConfig, keywords_file: Path):
        self.app_config = app_config
        self.keywords_cfg = load_keywords(keywords_file)
        self.logger = get_logger()

    def _load_silver(self, day: str) -> pd.DataFrame:
        path = self.app_config.output_dir / "silver" / f"date={day}" / f"silver_{day}.parquet"
        if not path.exists():
            raise FileNotFoundError(f"No Silver data for {day}")
        return pd.read_parquet(path)

    def run(self, days: Iterable[str]) -> list[Path]:
        output_paths: list[Path] = []
        version = self.keywords_cfg.content_hash
        for day in days:
            df = self._load_silver(day)
            matched = []
            for title in df["title"].tolist():
                matched.append(
                    match_keywords(
                        title,
                        [group.model_dump() for group in self.keywords_cfg.groups],
                    )
                )
            new_column = f"matched_keywords_{version[:8]}"
            df[new_column] = matched
            output_dir = ensure_dir(self.app_config.output_dir / "silver" / "retag" / version / f"date={day}")
            path = output_dir / f"tags_{day}.parquet"
            df.to_parquet(path, index=False)
            output_paths.append(path)
        return output_paths


__all__ = ["RetagPipeline"]
