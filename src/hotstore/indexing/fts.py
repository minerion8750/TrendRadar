"""Build SQLite FTS index from Silver data."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Iterable, List

import pandas as pd

from ..config import AppConfig
from ..schemas import SilverItem
from ..utils.io import ensure_dir
from ..utils.logging import get_logger


class FTSIndexer:
    def __init__(self, app_config: AppConfig, db_path: Path):
        self.app_config = app_config
        self.db_path = db_path
        ensure_dir(self.db_path.parent)
        self.logger = get_logger()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _load_silver(self, days: Iterable[str]) -> List[SilverItem]:
        records: List[SilverItem] = []
        for day in days:
            path = self.app_config.output_dir / "silver" / f"date={day}" / f"silver_{day}.parquet"
            if not path.exists():
                continue
            df = pd.read_parquet(path)
            for row in df.to_dict(orient="records"):
                records.append(SilverItem.model_validate(row))
        return records

    def build(self, days: Iterable[str]) -> None:
        records = self._load_silver(days)
        with self._connect() as conn:
            conn.execute("DROP TABLE IF EXISTS fts_items")
            conn.execute(
                """
                CREATE VIRTUAL TABLE IF NOT EXISTS fts_items USING fts5(
                    id UNINDEXED,
                    title,
                    summary,
                    source,
                    tokenize = 'unicode61'
                )
                """
            )
            conn.executemany(
                "INSERT INTO fts_items(id, title, summary, source) VALUES (?, ?, ?, ?)",
                [
                    (
                        record.id,
                        record.title,
                        record.summary or "",
                        record.source_name,
                    )
                    for record in records
                ],
            )
            conn.commit()


__all__ = ["FTSIndexer"]
