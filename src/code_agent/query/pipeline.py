"""Orchestrate search + LLM prompt + answer retrieval."""

from code_agent.config import Settings, get_settings
from code_agent.llm.client import LLMClient
from code_agent.search.engine import SearchEngine

SYSTEM_PROMPT = (
    "You are a helpful code-understanding assistant. You have access to code "
    "snippets from a software repository. Answer the user's question using ONLY "
    "the provided context. If the context does not contain enough information "
    "to answer, say exactly: 'I could not find this in the repository.' Do not "
    "guess or make up information. When citing code, include the file path and "
    "line number in the format [file:line]."
)


class QueryPipeline:
    """End-to-end query processing: search → prompt → LLM → answer."""

    def __init__(
        self,
        search_engine: SearchEngine,
        llm_client: LLMClient,
        settings: Settings | None = None,
    ):
        self.search_engine = search_engine
        self.llm_client = llm_client
        self.settings = settings or get_settings()

    def build_context(self, query: str) -> str:
        """Fetch relevant snippets and format as context block."""
        symbols = self.search_engine.search(query)
        if not symbols:
            return "No relevant code found in the repository."

        parts = []
        for sym in symbols:
            sig = f" {sym.signature}" if sym.signature else ""
            header = f"--- {sym.file}:{sym.line} | {sym.kind} {sym.name}{sig} ---"
            parts.append(f"{header}\n{sym.snippet.strip()}")
        return "\n\n".join(parts)

    def ask(self, query: str, history: list[dict[str, str]] | None = None) -> str:
        """Run full pipeline and return assistant response."""
        context = self.build_context(query)

        messages = [{"role": "system", "content": SYSTEM_PROMPT}]

        if history:
            # Include limited recent history
            recent = history[-self.settings.default_context_turns * 2 :]
            messages.extend(recent)

        user_content = f"Context:\n{context}\n\nQuestion: {query}"
        messages.append({"role": "user", "content": user_content})

        return self.llm_client.chat(messages)
