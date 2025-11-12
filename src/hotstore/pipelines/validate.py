"""Validation utilities for Hotstore outputs."""

from __future__ import annotations

from pathlib import Path
from typing import Dict

try:  # pragma: no cover - optional dependency
    import pandas as pd
except Exception:  # pragma: no cover
    pd = None

from ..config import AppConfig
from ..utils.io import read_jsonl
from ..utils.logging import get_logger


class Validator:
    def __init__(self, app_config: AppConfig):
        self.app_config = app_config
        self.logger = get_logger()

    def _latest_run_meta(self) -> Path | None:
        meta_dir = self.app_config.output_dir / "meta"
        if not meta_dir.exists():
            return None
        metas = sorted(meta_dir.glob("run_meta_*.json"))
        return metas[-1] if metas else None

    def _check_schema(self, path: Path, required_columns: set[str]) -> bool:
        if pd is None:
            rows = read_jsonl(path.with_suffix(".jsonl")) if path.suffix != ".jsonl" else read_jsonl(path)
            if rows:
                missing = required_columns - set(rows[0].keys())
                if missing:
                    raise ValueError(f"Missing columns {missing} in {path}")
            return True
        df = pd.read_parquet(path)
        missing = required_columns - set(df.columns)
        if missing:
            raise ValueError(f"Missing columns {missing} in {path}")
        return True

    def validate_latest(self) -> Dict[str, str | int]:
        report: Dict[str, str | int] = {}
        meta_path = self._latest_run_meta()
        report["run_meta"] = str(meta_path) if meta_path else "missing"

        raw_dir = self.app_config.output_dir / "raw"
        silver_dir = self.app_config.output_dir / "silver"
        gold_dir = self.app_config.output_dir / "gold"
        report["raw_partitions"] = len(list(raw_dir.glob("date=*"))) if raw_dir.exists() else 0
        report["silver_partitions"] = len(list(silver_dir.glob("date=*"))) if silver_dir.exists() else 0
        report["gold_files"] = len(list(gold_dir.glob("*.parquet"))) if gold_dir.exists() else 0

        if silver_dir.exists():
            parquet_files = list(silver_dir.glob("date=*/silver_*.parquet"))
            jsonl_files = list(silver_dir.glob("date=*/silver_*.jsonl"))
            required = {"id", "platform", "title", "canonical_url", "source_name", "day", "matched_keywords"}
            for path in parquet_files:
                self._check_schema(path, required)
            for path in jsonl_files:
                rows = read_jsonl(path)
                if rows:
                    missing = required - set(rows[0].keys())
                    if missing:
                        raise ValueError(f"Missing columns {missing} in {path}")
        report["status"] = "ok"
        return report


__all__ = ["Validator"]
