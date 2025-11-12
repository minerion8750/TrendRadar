"""Run metadata helpers."""

from __future__ import annotations

import json
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

from .datetime import utc_now
from .io import ensure_dir


@dataclass
class RunMeta:
    command: str
    started_at: str
    finished_at: str
    success: bool
    stats: Dict[str, Any]


def write_run_meta(output_dir: Path, command: str, stats: Dict[str, Any], success: bool) -> Path:
    ensure_dir(output_dir)
    now = utc_now().isoformat()
    meta = RunMeta(
        command=command,
        started_at=stats.get("run_time", now),
        finished_at=now,
        success=success,
        stats=stats,
    )
    path = output_dir / f"run_meta_{now.replace(':', '').replace('-', '')}.json"
    path.write_text(json.dumps(asdict(meta), indent=2, ensure_ascii=False), encoding="utf-8")
    return path


__all__ = ["write_run_meta"]
