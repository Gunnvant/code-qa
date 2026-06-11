"""Fuzzy search engine over indexed symbols."""

from thefuzz import fuzz, process

from code_agent.config import Settings, get_settings
from code_agent.indexer.models import Symbol


class SearchEngine:
    """Fuzzy keyword search over repository symbols."""

    def __init__(self, symbols: list[Symbol], settings: Settings | None = None):
        self.symbols = symbols
        self.settings = settings or get_settings()
        # Pre-build a list of searchable strings: "name kind file"
        self._choices = [
            (sym, f"{sym.name} {sym.kind} {sym.file} {sym.scope}") for sym in symbols
        ]

    def search(self, query: str) -> list[Symbol]:
        """Return top-k matching symbols ordered by fuzzy score."""
        if not self._choices:
            return []

        raw_results = process.extract(
            query,
            self._choices,
            processor=lambda x: x[1] if isinstance(x, tuple) else x,
            scorer=fuzz.token_set_ratio,
            limit=self.settings.max_context_snippets,
        )

        # raw_results = [(choice_tuple, score), ...]
        seen = set()
        results: list[Symbol] = []
        for choice_tuple, score in raw_results:
            sym = choice_tuple[0]
            key = (sym.file, sym.line)
            if key not in seen:
                seen.add(key)
                results.append(sym)
        return results
