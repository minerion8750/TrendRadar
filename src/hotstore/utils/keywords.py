"""Keyword tagging helpers."""

from __future__ import annotations

from typing import Iterable, List

from .hashing import sha1_text


def normalize_text(text: str) -> str:
    return text.lower()


def contains_all(text: str, words: Iterable[str]) -> bool:
    return all(word.lower() in text for word in words)


def contains_any(text: str, words: Iterable[str]) -> bool:
    words = list(words)
    if not words:
        return True
    return any(word.lower() in text for word in words)


def contains_none(text: str, words: Iterable[str]) -> bool:
    return all(word.lower() not in text for word in words)


def match_keywords(text: str, groups: Iterable[dict[str, list[str] | str | None]]) -> list[str]:
    text_norm = normalize_text(text)
    matched: List[str] = []
    for group in groups:
        must = group.get("must", []) or []
        any_words = group.get("any", []) or []
        exclude = group.get("exclude", []) or []
        if contains_all(text_norm, must) and contains_any(text_norm, any_words) and contains_none(
            text_norm, exclude
        ):
            group_id = group.get("id") or sha1_text("|".join(sorted(any_words)))
            matched.append(str(group_id))
    return matched


__all__ = ["match_keywords"]
