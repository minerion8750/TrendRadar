"""Git helper utilities."""

from __future__ import annotations

import subprocess


def current_commit_sha() -> str:
    try:
        return (
            subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=None, stderr=subprocess.DEVNULL)
            .decode()
            .strip()
        )
    except Exception:  # pragma: no cover - fallback when git unavailable
        return "unknown"


__all__ = ["current_commit_sha"]
