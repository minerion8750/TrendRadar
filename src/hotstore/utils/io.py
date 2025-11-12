"""File system helpers."""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable, List

try:  # pragma: no cover - optional dependency
    import pandas as pd
except Exception:  # pragma: no cover
    pd = None


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    ensure_dir(path.parent)
    def _default(obj: Any):
        if isinstance(obj, (datetime, date)):
            return obj.isoformat()
        if isinstance(obj, set):
            return list(obj)
        raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")

    with path.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False, default=_default) + "\n")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def write_parquet(path: Path, rows: List[dict[str, Any]]) -> None:
    ensure_dir(path.parent)
    if pd is None:  # pragma: no cover - fallback to JSONL
        write_jsonl(path.with_suffix(".jsonl"), rows)
        return
    df = pd.DataFrame(rows)
    df.to_parquet(path, index=False)


def list_files(root: Path) -> list[Path]:
    return sorted([p for p in root.iterdir() if p.is_file()])


__all__ = ["ensure_dir", "write_jsonl", "read_jsonl", "write_parquet", "list_files"]
