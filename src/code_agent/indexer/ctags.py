"""Ctags wrapper for indexing code repositories."""

import json
import logging
import subprocess
from pathlib import Path

from code_agent.indexer.models import Symbol

logger = logging.getLogger(__name__)

CTAGS_KIND_MAP: dict[str, str] = {
    "f": "function",
    "c": "class",
    "m": "method",
    "v": "variable",
    "i": "import",
    "I": "import",
    "M": "module",
    "p": "property",
    "C": "constant",
    "S": "struct",
    "e": "enum",
    "g": "enum_member",
    "t": "type",
    "u": "union",
    "d": "macro",
    "n": "namespace",
    "a": "alias",
    "l": "local",
    "x": "externvar",
    "z": "parameter",
    "L": "label",
    "D": "macro",
    "E": "event",
    "T": "trait",
    "w": "field",
    "r": "role",
}


def find_ctags() -> str:
    """Locate the universal-ctags binary."""
    for name in ["ctags", "uctags"]:
        proc = subprocess.run(
            [name, "--version"],
            capture_output=True,
            text=True,
        )
        if proc.returncode == 0 and "Universal" in proc.stdout:
            return name
    raise RuntimeError(
        "universal-ctags not found. Install it (e.g. brew install universal-ctags)"
    )


def index_repo(repo_path: str | Path) -> list[Symbol]:
    """Run ctags on the repository and return a list of symbols."""
    repo = Path(repo_path).resolve()
    if not repo.is_dir():
        raise ValueError(f"Path is not a directory: {repo}")

    ctags_bin = find_ctags()
    cmd = [
        ctags_bin,
        "--output-format=json",
        "--fields=+nKkS",
        "--extras=+r",
        "-R",
        str(repo),
    ]
    logger.info("Running ctags: %s", " ".join(cmd))

    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"ctags failed: {proc.stderr}")

    symbols: list[Symbol] = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue

        # skip tags for the tag file itself or unknown entries
        if "name" not in entry or "path" not in entry:
            continue

        sym = Symbol(
            name=entry.get("name", ""),
            kind=CTAGS_KIND_MAP.get(
                entry.get("kind", ""), entry.get("kind", "unknown")
            ),
            file=entry.get("path", ""),
            line=entry.get("line", 0),
            language=entry.get("language", ""),
            signature=entry.get("signature", ""),
            scope=entry.get("scope", ""),
        )
        symbols.append(sym)

    logger.info("Indexed %d symbols", len(symbols))
    return symbols
