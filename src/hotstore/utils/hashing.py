"""Hash utilities."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Iterable


def sha1_text(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def file_sha1(path: Path) -> str:
    h = hashlib.sha1()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def hash_id(*parts: Iterable[str | None] | str | None) -> str:
    """Create a stable hash id from multiple optional parts."""

    flattened: list[str] = []
    for part in parts:
        if part is None:
            continue
        if isinstance(part, tuple) or isinstance(part, list):
            flattened.extend([p for p in part if p])
        else:
            flattened.append(str(part))
    return sha1_text("::".join(flattened))


__all__ = ["sha1_text", "file_sha1", "hash_id"]
