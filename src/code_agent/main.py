"""Entry point for the code-agent CLI."""

import argparse
import logging

from rich.console import Console
from rich.table import Table

from code_agent.chat.interface import resume_session, start_new_session
from code_agent.config import get_settings
from code_agent.db import init_db, list_sessions

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

console = Console()


def _show_sessions(db_path: str | None) -> None:
    sessions = list_sessions(db_path)
    if not sessions:
        console.print("[dim]No saved sessions found.[/dim]")
        return

    table = Table(title="Chat Sessions")
    table.add_column("UUID", style="cyan", no_wrap=True)
    table.add_column("Repository", style="green")
    table.add_column("Messages", justify="right")
    table.add_column("Last Active", style="dim")

    for s in sessions:
        table.add_row(
            s["uuid"],
            s["repo_path"],
            str(s["message_count"]),
            s["updated_at"],
        )
    console.print(table)


def main():
    parser = argparse.ArgumentParser(
        description="Chat with your code repository using a local LLM."
    )
    parser.add_argument(
        "repo",
        nargs="?",
        default=".",
        help="Path to the repository to index (default: current directory)",
    )
    parser.add_argument(
        "--llama-url",
        default=None,
        help="URL of the llama.cpp server (default: http://localhost:8080)",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="Model name to send in API requests (default: local-model)",
    )
    parser.add_argument(
        "--context-turns",
        "-k",
        type=int,
        default=None,
        help="Number of recent conversation turns to include as context (default: 4)",
    )
    parser.add_argument(
        "--sessions",
        action="store_true",
        help="List all saved sessions and exit",
    )
    parser.add_argument(
        "--resume",
        type=str,
        default=None,
        help="Resume a previous session by its UUID",
    )
    args = parser.parse_args()

    settings = get_settings()
    db_path = settings.db_path or None
    init_db(db_path)

    if args.sessions:
        _show_sessions(db_path)
        return

    if args.resume:
        resume_session(
            args.resume,
            llama_url=args.llama_url,
            model=args.model,
            context_turns=args.context_turns,
        )
        return

    start_new_session(
        args.repo,
        llama_url=args.llama_url,
        model=args.model,
        context_turns=args.context_turns,
    )
