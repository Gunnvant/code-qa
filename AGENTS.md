# AGENTS.md — Code Agent

Context for coding agents working on this codebase.

## Project purpose

Terminal chat application that indexes a code repository using Universal Ctags, searches it with fuzzy keyword matching, and answers natural-language questions about the codebase via a local LLM served by llama.cpp. 

No code generation expected. The agent only understands and explains existing code. If the answer is not in the retrieved context, the LLM must say: *"I could not find this in the repository."*

## Key architecture

Five modules under `src/code_agent/`:

| Module | Files | Responsibility |
|---|---|---|
| `indexer` | `models.py`, `ctags.py`, `store.py` | Run `ctags --output-format=json`, parse into `Symbol` dataclass, hold in-memory store with code snippets |
| `search` | `engine.py` | Fuzzy search over symbol names/kinds via `thefuzz.process.extract` |
| `llm` | `client.py` | OpenAI-compatible HTTP client (`httpx`) targeting llama.cpp `/v1/chat/completions` |
| `query` | `pipeline.py` | Orchestrate: search → build context prompt → call LLM → return answer |
| `chat` | `interface.py` | Terminal REPL via `rich` + `prompt_toolkit`; session UUID tracking; DB persistence per turn |

## Data flow

1. `main.py` parses CLI args, initializes SQLite DB via `db.init_db()`
2. On new session: `db.create_session(repo_path)` → runs `index_repo()` (ctags JSON) → `SymbolStore.load()` populates snippets → creates `SearchEngine` + `LLMClient` + `QueryPipeline` → launches `ChatInterface`
3. On resume: `db.get_session(uuid)` to fetch repo path → `db.get_messages(uuid)` for history → same pipeline setup with `loaded_history` passed to `ChatInterface`
4. Each user turn: `ChatInterface` calls `pipeline.ask(text, history)` → `SearchEngine.search()` returns top-8 symbols → `build_context()` reads snippets → sends prompt to `LLMClient.chat()` → renders answer
5. Every user + assistant pair is persisted via `db.save_message(session_uuid, role, content)`
6. `/clear` wipes in-memory history and calls `db.delete_session_messages(uuid)` to purge DB records for that session

## File reference

| File | Description |
|---|---|
| `src/code_agent/main.py` | CLI entry point; routes `--sessions`, `--resume`, `-k`, positional `repo` |
| `src/code_agent/config.py` | `pydantic-settings` singleton; reads `.env` and env vars |
| `src/code_agent/db.py` | SQLite persistence: schema init, CRUD for `sessions` and `messages` tables |
| `src/code_agent/indexer/models.py` | `Symbol` dataclass: name, kind, file, line, language, signature, scope, snippet |
| `src/code_agent/indexer/ctags.py` | `index_repo()` — runs ctags subprocess, parses JSON stream, maps ctags kind codes to human-readable strings via `CTAGS_KIND_MAP` |
| `src/code_agent/indexer/store.py` | `SymbolStore` — in-memory list of `Symbol`, fetches ±5 surrounding lines from disk as `snippet` |
| `src/code_agent/search/engine.py` | `SearchEngine` — pre-builds searchable strings, uses `thefuzz` token_set_ratio |
| `src/code_agent/llm/client.py` | `LLMClient` — `httpx` POST to `/v1/chat/completions`; handles ConnectError, HTTPError, malformed JSON |
| `src/code_agent/query/pipeline.py` | `QueryPipeline` — `SYSTEM_PROMPT`, `build_context(query)`, `ask(query, history)`; history sliced to `default_context_turns * 2` |
| `src/code_agent/chat/interface.py` | `ChatInterface` — REPL loop with `prompt_toolkit`; handles `/quit`, `/clear`; `start_new_session()` and `resume_session()` helpers |

## Dependency graph (who imports what)

```
main.py
  ├── config.py (get_settings)
  ├── db.py (init_db, list_sessions)
  └── chat/interface.py (start_new_session, resume_session)

chat/interface.py
  ├── config.py (Settings, get_settings)
  ├── db.py (save_message, delete_session_messages, create_session, get_messages, get_session)
  ├── indexer/ctags.py (index_repo)
  ├── indexer/store.py (SymbolStore)
  ├── search/engine.py (SearchEngine)
  ├── llm/client.py (LLMClient)
  └── query/pipeline.py (QueryPipeline)

query/pipeline.py
  ├── config.py (Settings, get_settings)
  ├── search/engine.py (SearchEngine)
  └── llm/client.py (LLMClient)

indexer/store.py
  ├── config.py (Settings, get_settings)
  └── indexer/models.py (Symbol)

search/engine.py
  ├── config.py (Settings, get_settings)
  └── indexer/models.py (Symbol)
```

## Persistence schema (SQLite)

```sql
sessions:  id | uuid (e.g. sess_a1b2c3d4) | repo_path | created_at | updated_at
messages:  id | session_id (FK) | role (user|assistant|system) | content | created_at
```

- Database defaults to `~/.local/share/code-agent/code-agent.db` or `$XDG_DATA_HOME/code-agent/code-agent.db`
- No ORM — raw `sqlite3` from the Python standard library
- `db_path` can be overridden via `DB_PATH` env var or `.env`

## Configuration (pydantic-settings)

| Setting | Default | Env var | Used by |
|---|---|---|---|
| `llama_base_url` | `http://localhost:8080` | `LLAMA_BASE_URL` | `LLMClient` |
| `llm_model` | `local-model` | `LLM_MODEL` | `LLMClient` |
| `repo_path` | `.` | — | `index_repo`, `SymbolStore` |
| `max_context_snippets` | `8` | — | `SearchEngine.search` |
| `snippet_surrounding_lines` | `5` | — | `SymbolStore._fetch_snippet` |
| `default_context_turns` | `4` | `DEFAULT_CONTEXT_TURNS` | `QueryPipeline.ask` (history slice) |
| `request_timeout` | `60` | — | `LLMClient` |
| `db_path` | `""` (auto-computed) | `DB_PATH` | `db.py` |

## External dependencies

- **llama.cpp server** — user-managed. Must be running independently. Project assumes OpenAI-compatible API at `LLAMA_BASE_URL`.
- **Universal Ctags** — system package (not pip). `ctags` binary must be on `$PATH` and report `Universal` in `--version`. Install via `brew install universal-ctags` or distro package manager.

## Build / formatting / linting

- `ruff` is the sole formatter and linter, declared in `[dependency-groups] dev`
- Pre-commit hook lives at `.git/hooks/pre-commit` — runs `ruff format` and `ruff check --fix` on all tracked `*.py` files via `git ls-files`, then re-stages changes
- Config lives in `pyproject.toml` under `[tool.ruff]`, `[tool.ruff.format]`, `[tool.ruff.lint]`
- No test suite exists yet. End-to-end verification is done via smoke scripts against a live llama.cpp server.

## Important constraints

- **In-memory only** — Symbol index is built on every startup (fast, handles code changes). No vector DB or incremental indexing.
- **No code generation** — The LLM system prompt explicitly forbids writing new code.
- **Session resume overwrites in-place** — There is no fork or branch feature. Resuming a session appends to the same message chain in the DB.
- **Fuzzy keyword search** — No stop-word removal or NLP keyword extraction. The raw user query is fed directly into `thefuzz` matching against symbol names + kinds + files.
- **Context window management** — Top 5–8 snippets per query, each 11 lines (±5 around symbol definition). History limited to `default_context_turns` recent turns.

## Common tasks for agents

- **Add a new CLI flag** — Update `main.py` argument parser, wire into `start_new_session` / `resume_session`, update config if persisted
- **Change fuzzy search behavior** — Modify `SearchEngine.search()` in `search/engine.py`
- **Change LLM prompt** — Edit `SYSTEM_PROMPT` or `ask()` in `query/pipeline.py`
- **Add DB migration** — Add `ALTER TABLE` logic guarded by `PRAGMA user_version` inside `init_db()` in `db.py`
- **Change snippet size** — Update `snippet_surrounding_lines` in config + `SymbolStore._fetch_snippet()`

## Tech stack reference

| Category | Library / Tool |
|---|---|
| Package manager | `uv` |
| HTTP client | `httpx` |
| Terminal UI | `rich` (output), `prompt_toolkit` (input) |
| Fuzzy search | `thefuzz` (wraps `rapidfuzz`) |
| Config / settings | `pydantic-settings` |
| Environment files | `python-dotenv` |
| Formatting / linting | `ruff` |
| LLM runtime | llama.cpp (external, user-managed) |
| Indexer | Universal Ctags (external, system package) |
| Database | `sqlite3` (stdlib) |
