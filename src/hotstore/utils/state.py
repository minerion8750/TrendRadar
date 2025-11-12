"""State management stored in SQLite."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterator

from .datetime import ensure_utc


@dataclass(slots=True)
class ItemState:
    id: str
    first_seen: datetime
    last_seen: datetime
    seen_count: int


class StateStore:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS item_state (
                    id TEXT PRIMARY KEY,
                    first_seen TEXT NOT NULL,
                    last_seen TEXT NOT NULL,
                    seen_count INTEGER NOT NULL
                )
                """
            )
            conn.commit()

    def get(self, item_id: str) -> ItemState | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, first_seen, last_seen, seen_count FROM item_state WHERE id = ?",
                (item_id,),
            ).fetchone()
            if row is None:
                return None
            return ItemState(
                id=row["id"],
                first_seen=ensure_utc(datetime.fromisoformat(row["first_seen"])),
                last_seen=ensure_utc(datetime.fromisoformat(row["last_seen"])),
                seen_count=row["seen_count"],
            )

    def upsert(self, state: ItemState) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO item_state(id, first_seen, last_seen, seen_count)
                VALUES(?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    last_seen=excluded.last_seen,
                    seen_count=excluded.seen_count
                """,
                (
                    state.id,
                    ensure_utc(state.first_seen).isoformat(),
                    ensure_utc(state.last_seen).isoformat(),
                    state.seen_count,
                ),
            )
            conn.commit()


__all__ = ["StateStore", "ItemState"]
