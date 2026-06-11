"""Data models for repository symbols."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Symbol:
    """A code symbol extracted via ctags."""

    name: str
    kind: str
    file: str
    line: int
    language: str
    signature: str = ""
    scope: str = ""
    snippet: str = ""
