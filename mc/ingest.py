"""Scan a project folder and build a compact, recency-ranked context blob.

The context is what Claude reads before the call so it understands what the user
has been working on. Files are ranked by git recency (recent commits + uncommitted
changes) and then modification time, so the blob reflects "recent work" first.
"""
from __future__ import annotations

import os
import subprocess
import time
from dataclasses import dataclass

# Text/code files we read: .md plus common code/config extensions.
TEXT_EXTS = {
    ".md", ".markdown", ".txt", ".rst",
    ".py", ".js", ".ts", ".tsx", ".jsx", ".go", ".rs", ".java", ".kt",
    ".rb", ".swift", ".c", ".cpp", ".h", ".hpp", ".cs", ".php", ".sh",
    ".sql", ".json", ".yaml", ".yml", ".toml", ".html", ".css", ".vue",
}

# Directories we never descend into.
SKIP_DIRS = {
    ".git", "node_modules", "dist", "build", "target", ".venv", "venv",
    "__pycache__", ".next", "vendor", "Pods", "DerivedData", ".idea",
    ".mypy_cache", ".pytest_cache", "coverage", ".cache",
}


@dataclass
class FileEntry:
    path: str       # relative to the project root
    abspath: str
    size: int
    mtime: float
    score: float = 0.0


@dataclass
class Context:
    root: str
    files: list[FileEntry]
    blob: str


def _git_recent_ranks(root: str) -> dict[str, int]:
    """Map {relpath: rank} from git, higher rank = more recently worked on.

    Empty dict if `root` is not a git repo or git is unavailable.
    """
    def run(args: list[str]):
        return subprocess.run(
            ["git", "-C", root, *args],
            capture_output=True, text=True, timeout=10,
        )

    try:
        if run(["rev-parse", "--is-inside-work-tree"]).returncode != 0:
            return {}
    except (OSError, subprocess.SubprocessError):
        return {}

    ranks: dict[str, int] = {}
    rank = 1_000_000

    # Uncommitted / staged changes are the strongest "working on it now" signal.
    try:
        for line in run(["status", "--porcelain"]).stdout.splitlines():
            p = line[3:].strip()
            if p and p not in ranks:
                ranks[p] = rank
                rank -= 1
    except subprocess.SubprocessError:
        pass

    # Then files touched by recent commits, newest first.
    try:
        for p in run(["log", "--name-only", "--pretty=format:", "-n", "50"]).stdout.splitlines():
            p = p.strip()
            if p and p not in ranks:
                ranks[p] = rank
                rank -= 1
    except subprocess.SubprocessError:
        pass

    return ranks


def _looks_binary(abspath: str) -> bool:
    try:
        with open(abspath, "rb") as f:
            return b"\x00" in f.read(8192)
    except OSError:
        return True


def _age_str(mtime: float) -> str:
    secs = max(0.0, time.time() - mtime)
    if secs < 3600:
        return f"{int(secs // 60)}m ago"
    if secs < 86400:
        return f"{int(secs // 3600)}h ago"
    return f"{int(secs // 86400)}d ago"


def scan(root: str, max_files: int = 40, max_file_bytes: int = 256_000) -> list[FileEntry]:
    """Return the highest-priority files under `root`, most-recent first."""
    root = os.path.abspath(root)
    git_ranks = _git_recent_ranks(root)
    entries: list[FileEntry] = []

    for dirpath, dirnames, filenames in os.walk(root):
        # Prune noise directories and hidden directories in place.
        dirnames[:] = [
            d for d in dirnames
            if d not in SKIP_DIRS and not d.startswith(".")
        ]
        for name in filenames:
            if os.path.splitext(name)[1].lower() not in TEXT_EXTS:
                continue
            abspath = os.path.join(dirpath, name)
            try:
                st = os.stat(abspath)
            except OSError:
                continue
            if st.st_size == 0 or st.st_size > max_file_bytes:
                continue
            if _looks_binary(abspath):
                continue
            rel = os.path.relpath(abspath, root)
            # git rank dominates; mtime breaks ties and ranks non-git folders.
            score = float(git_ranks.get(rel, 0)) + st.st_mtime / 1e9
            entries.append(FileEntry(rel, abspath, st.st_size, st.st_mtime, score))

    entries.sort(key=lambda e: e.score, reverse=True)
    return entries[:max_files]


def build_context(
    root: str,
    budget_chars: int = 120_000,
    max_file_chars: int = 8_000,
    **scan_kwargs,
) -> Context:
    """Read the top-ranked files into a single bounded context blob."""
    entries = scan(root, **scan_kwargs)
    parts: list[str] = []
    included: list[FileEntry] = []
    used = 0

    for e in entries:
        try:
            with open(e.abspath, "r", encoding="utf-8", errors="replace") as f:
                text = f.read(max_file_chars)
        except OSError:
            continue
        chunk = f"===== FILE: {e.path} ({_age_str(e.mtime)}) =====\n{text}\n"
        if used + len(chunk) > budget_chars and included:
            break
        parts.append(chunk)
        used += len(chunk)
        included.append(e)

    blob = "".join(parts) if parts else "(no readable project files found)"
    return Context(root=os.path.abspath(root), files=included, blob=blob)
