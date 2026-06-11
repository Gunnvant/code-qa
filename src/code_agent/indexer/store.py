"""In-memory symbol storage and snippet retrieval."""

from pathlib import Path

from code_agent.config import Settings, get_settings
from code_agent.indexer.models import Symbol


class SymbolStore:
    """Simple in-memory store for repository symbols."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self.symbols: list[Symbol] = []

    def load(self, symbols: list[Symbol]) -> None:
        """Load symbols (after indexing) and fetch snippet text."""
        self.symbols = []
        for sym in symbols:
            snippet = self._fetch_snippet(sym)
            self.symbols.append(
                Symbol(
                    name=sym.name,
                    kind=sym.kind,
                    file=sym.file,
                    line=sym.line,
                    language=sym.language,
                    signature=sym.signature,
                    scope=sym.scope,
                    snippet=snippet,
                )
            )

    def _fetch_snippet(self, symbol: Symbol) -> str:
        """Read surrounding lines from the source file."""
        file_path = Path(self.settings.repo_path) / symbol.file
        if not file_path.exists():
            return ""
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as fh:
                lines = fh.readlines()
        except OSError:
            return ""

        total = len(lines)
        start = max(0, symbol.line - self.settings.snippet_surrounding_lines - 1)
        end = min(total, symbol.line + self.settings.snippet_surrounding_lines)
        snippet_lines = lines[start:end]
        return "".join(snippet_lines)

    def all(self) -> list[Symbol]:
        return self.symbols
