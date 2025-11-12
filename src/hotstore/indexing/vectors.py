"""Vector indexing placeholder that stores metadata."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Iterable

from ..config import AppConfig
from ..utils.io import ensure_dir
from ..utils.logging import get_logger


class VectorIndexer:
    def __init__(self, app_config: AppConfig, meta_path: Path):
        self.app_config = app_config
        self.meta_path = meta_path
        ensure_dir(self.meta_path.parent)
        self.logger = get_logger()

    def build(self, days: Iterable[str], embedder_name: str) -> None:
        metadata = {
            "embedder_name": embedder_name,
            "days": list(days),
            "generated_at": datetime.utcnow().isoformat(),
            "status": "skipped",
            "reason": "vector generation not implemented",
        }
        self.meta_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")


__all__ = ["VectorIndexer"]
