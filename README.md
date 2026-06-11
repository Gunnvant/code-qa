# code-agent

Chat with your code repository using a local LLM served by [llama.cpp](https://github.com/ggml-org/llama.cpp). The agent indexes your repository with Universal Ctags, searches it with fuzzy keyword matching, and answers questions about your codebase with natural language.

No code generation — only repository understanding.

## Prerequisites

- Python >= 3.12
- [uv](https://docs.astral.sh/uv/) package manager
- [Universal Ctags](https://github.com/universal-ctags/ctags) installed on your system
- A running llama.cpp server with your model (e.g. Gemma 4 E2B 4-bit)

## Installation

```bash
git clone <repo-url>
cd code-agent
uv sync
uv pip install -e .
```

## Quick start

1. Start your llama.cpp server:

   ```bash
   llama-server -m gemma-4-e2b-Q4.gguf --port 8080
   ```

2. Start a chat session on any repository:

   ```bash
   code-agent /path/to/your/repo
   ```

3. Ask questions:

   ```
   >>> How is user authentication handled?
   >>> Where is the database connection configured?
   >>> Summarize the main modules.
   ```

## CLI reference

```bash
code-agent /path/to/repo                    # New session (auto-saved)
code-agent --sessions                       # List all saved sessions
code-agent --resume sess_abc123             # Resume a session (re-indexes repo)
code-agent --resume sess_abc123 -k 2        # Resume, only use last 2 turns as context
code-agent --llama-url http://host:8080     # Override server URL
code-agent --model gemma-4b                 # Override model name
```

## Environment variables

Create a `.env` file in the project root or export these directly:

| Variable | Default | Description |
|---|---|---|
| `LLAMA_BASE_URL` | `http://localhost:8080` | llama.cpp server URL |
| `LLM_MODEL` | `local-model` | Model name sent in API requests |
| `DEFAULT_CONTEXT_TURNS` | `4` | Recent conversation turns to include |
| `DB_PATH` | `~/.local/share/code-agent/code-agent.db` | SQLite database path |

## Session management

Sessions are persisted in a local SQLite database automatically. Each run creates a new session unless you resume.

- **Start new:** `code-agent /repo` → creates UUID `sess_xxxx`
- **List:** `code-agent --sessions`
- **Resume:** `code-agent --resume sess_xxxx` — loads full history, re-indexes repo
- **Clear inside chat:** `/clear` — wipes in-memory history **and** all DB messages for that session
- **Context limit on resume:** `-k N` to override how many past turns the LLM sees

> **Note:** Resuming a session overwrites it in-place. There is no fork/branch feature yet.

## Example session

```bash
$ code-agent ~/projects/myapp
[dim]Indexing /Users/me/projects/myapp ...[/dim]
[dim]Indexed 2,847 symbols.[/dim]

# Code Agent

Ask questions about your repository. The agent will search the codebase and
answer using a local language model.

Commands:
- /quit or exit — stop the session
- /clear — clear chat history

>>> Where is the auth logic?
┌──────────────────────────────────────────────────────────┐
│ Assistant                                                │
├──────────────────────────────────────────────────────────┤
│ The authentication logic is primarily in                 │
│ `auth/middleware.py` and `auth/service.py`.              │
│                                                          │
│ In `auth/middleware.py:42`, the `verify_token` function  │
│ checks the Bearer header. In `auth/service.py:88`,       │
│ `authenticate_user` validates credentials against the    │
│ database.                                                │
└──────────────────────────────────────────────────────────┘

>>> What about the database config?
[Assistant answers...]

>>> /quit
Goodbye!
```

Later, resume the conversation:

```bash
$ code-agent --resume sess_a3f9b2d1
[dim]Resuming session sess_a3f9b2d1 (6 messages).[/dim]
[dim]Indexing /Users/me/projects/myapp ...[/dim]
[dim]Indexed 2,847 symbols.[/dim]

# Code Agent — Session Resumed

Continuing previous session. Type /quit when done.

>>> Summarize what we discussed.
[Assistant recalls previous context...]
```

## Architecture (brief)

```
Repository → Ctags indexer → In-memory symbol store
                                     ↓
User query → Fuzzy search → Relevant code snippets
                                     ↓
                    LLM prompt (context + question)
                                     ↓
                    llama.cpp OpenAI-compatible API
                                     ↓
                        Terminal chat UI (rich)
```

## Development

Format and lint with ruff. A pre-commit hook is installed in `.git/hooks/pre-commit` that runs automatically on every commit:

```bash
uv run ruff format src/ tests/
uv run ruff check --fix src/ tests/
```

## License

MIT
