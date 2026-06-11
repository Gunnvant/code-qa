"""Terminal chat interface using rich and prompt_toolkit."""

import sys

from prompt_toolkit import PromptSession
from prompt_toolkit.history import InMemoryHistory
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel

from code_agent.config import Settings, get_settings
from code_agent.db import delete_session_messages, save_message
from code_agent.indexer.ctags import index_repo
from code_agent.indexer.store import SymbolStore
from code_agent.llm.client import LLMClient
from code_agent.query.pipeline import QueryPipeline
from code_agent.search.engine import SearchEngine

console = Console()

WELCOME = """# Code Agent

Ask questions about your repository. The agent will search the codebase and
answer using a local language model.

Commands:
- `/quit` or `exit` — stop the session
- `/clear` — clear chat history
"""

WELCOME_RESUME = """# Code Agent — Session Resumed

Continuing previous session. Type `/quit` when done.
"""


class ChatInterface:
    """Interactive terminal chat session with DB persistence."""

    def __init__(
        self,
        pipeline: QueryPipeline,
        session_uuid: str,
        loaded_history: list[dict[str, str]] | None = None,
    ):
        self.pipeline = pipeline
        self.session_uuid = session_uuid
        self.history: list[dict[str, str]] = list(loaded_history or [])
        self.session = PromptSession(history=InMemoryHistory())

    def run(self) -> None:
        welcome = WELCOME_RESUME if self.history else WELCOME
        console.print(Markdown(welcome))
        while True:
            try:
                text = self.session.prompt(">>> ", multiline=False)
            except (EOFError, KeyboardInterrupt):
                console.print("\nGoodbye!")
                break

            text = text.strip()
            if not text:
                continue

            if text.lower() in ("/quit", "exit", "/exit"):
                console.print("Goodbye!")
                break

            if text.lower() == "/clear":
                self.history.clear()
                delete_session_messages(self.session_uuid)
                console.print("[dim]Chat history cleared.[/dim]")
                continue

            with console.status("[bold green]Thinking..."):
                try:
                    answer = self.pipeline.ask(text, self.history)
                except RuntimeError as exc:
                    console.print(Panel(str(exc), title="Error", border_style="red"))
                    continue

            # Render assistant response
            console.print(
                Panel(Markdown(answer), title="Assistant", border_style="blue")
            )

            # Persist to DB
            save_message(self.session_uuid, "user", text)
            save_message(self.session_uuid, "assistant", answer)

            # Append to in-memory history
            self.history.append({"role": "user", "content": text})
            self.history.append({"role": "assistant", "content": answer})


def _index_and_build_pipeline(repo_path: str, settings: Settings) -> QueryPipeline:
    """Index repo and assemble the query pipeline."""
    console.print(f"[dim]Indexing {repo_path} ...[/dim]")
    try:
        raw_symbols = index_repo(repo_path)
    except RuntimeError as exc:
        console.print(f"[red]Failed to index repository: {exc}[/red]")
        sys.exit(1)

    store = SymbolStore(settings=settings)
    store.load(raw_symbols)
    console.print(f"[dim]Indexed {len(store.symbols)} symbols.[/dim]\n")

    search_engine = SearchEngine(store.all(), settings=settings)
    llm_client = LLMClient(settings=settings)
    return QueryPipeline(search_engine, llm_client, settings=settings), llm_client


def start_new_session(
    repo_path: str,
    llama_url: str | None = None,
    model: str | None = None,
    context_turns: int | None = None,
) -> None:
    """Create a new DB session, index repo, and launch chat."""
    from code_agent.db import create_session

    settings = get_settings()
    settings.repo_path = repo_path
    if llama_url:
        settings.llama_base_url = llama_url
    if model:
        settings.llm_model = model
    if context_turns is not None:
        settings.default_context_turns = context_turns

    session_uuid = create_session(repo_path, db_path=settings.db_path or None)
    pipeline, llm_client = _index_and_build_pipeline(repo_path, settings)

    chat = ChatInterface(pipeline, session_uuid)
    chat.run()
    llm_client.close()


def resume_session(
    session_uuid: str,
    llama_url: str | None = None,
    model: str | None = None,
    context_turns: int | None = None,
) -> None:
    """Resume an existing session: load history, re-index repo, launch chat."""
    from code_agent.db import get_messages, get_session

    settings = get_settings()
    if llama_url:
        settings.llama_base_url = llama_url
    if model:
        settings.llm_model = model
    if context_turns is not None:
        settings.default_context_turns = context_turns

    session = get_session(session_uuid, db_path=settings.db_path or None)
    if session is None:
        console.print(f"[red]Session {session_uuid} not found.[/red]")
        sys.exit(1)

    repo_path = session["repo_path"]
    settings.repo_path = repo_path

    loaded_history = get_messages(session_uuid, db_path=settings.db_path or None)
    console.print(
        f"[dim]Resuming session {session_uuid} ({len(loaded_history)} messages).[/dim]"
    )

    pipeline, llm_client = _index_and_build_pipeline(repo_path, settings)

    chat = ChatInterface(pipeline, session_uuid, loaded_history=loaded_history)
    chat.run()
    llm_client.close()
