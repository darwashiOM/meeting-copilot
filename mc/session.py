"""The running meeting transcript — what's been said so far this call."""
from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass


@dataclass
class Turn:
    speaker: str   # "Other" (captured audio) | "Me" (suggested reply)
    t: str         # elapsed time, HH:MM:SS
    text: str


class Session:
    def __init__(self) -> None:
        self.turns: list[Turn] = []
        self._start = time.time()

    def _elapsed(self) -> str:
        s = int(time.time() - self._start)
        return f"{s // 3600:02d}:{(s % 3600) // 60:02d}:{s % 60:02d}"

    def add(self, speaker: str, text: str) -> Turn:
        turn = Turn(speaker, self._elapsed(), text.strip())
        self.turns.append(turn)
        return turn

    def recent_text(self, n: int = 12) -> str:
        """Last `n` turns as labeled, timestamped lines for the prompt."""
        return "\n".join(f"[{t.t}] {t.speaker}: {t.text}" for t in self.turns[-n:])

    def save(self, path: str) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump([asdict(t) for t in self.turns], f, indent=2)
