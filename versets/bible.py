"""Accès au texte biblique (Louis Segond 1910) stocké dans data/versets.json."""
from __future__ import annotations

import json
from pathlib import Path

from .references import BOOK_NAMES, Reference

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
VERSES_FILE = DATA_DIR / "versets.json"


class Bible:
    def __init__(self, path: Path = VERSES_FILE):
        if not path.exists():
            raise SystemExit(f"Texte biblique introuvable ({path}). Lancez d'abord : python construire_index.py")
        rows = json.loads(path.read_text(encoding="utf-8"))
        self.rows: list[tuple[int, int, int, str]] = [tuple(r) for r in rows]
        self.text = {(b, c, v): t for b, c, v, t in self.rows}
        self.max_verse: dict[tuple[int, int], int] = {}
        for b, c, v, _ in self.rows:
            self.max_verse[(b, c)] = max(self.max_verse.get((b, c), 0), v)

    def exists(self, ref: Reference) -> bool:
        mv = self.max_verse.get((ref.book, ref.chapter))
        if mv is None:
            return False
        return ref.v1 is None or ref.v1 <= mv

    def passage(self, ref: Reference, max_verses: int = 4) -> str:
        """Texte du passage (tronqué à max_verses versets)."""
        first = ref.v1 or 1
        last = ref.v2 or (ref.v1 or min(3, self.max_verse[(ref.book, ref.chapter)]))
        last = min(last, self.max_verse[(ref.book, ref.chapter)])
        parts = []
        for v in range(first, min(last, first + max_verses - 1) + 1):
            parts.append(f"[{v}] {self.text[(ref.book, ref.chapter, v)]}")
        if last > first + max_verses - 1 or (ref.v1 is None):
            parts.append("…")
        return " ".join(parts)

    @staticmethod
    def label(b: int, c: int, v: int) -> str:
        return f"{BOOK_NAMES[b - 1]} {c}:{v}"
