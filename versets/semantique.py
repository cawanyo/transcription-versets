"""Recherche sémantique : retrouve le verset dont on parle sans en donner la référence."""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np

from .bible import DATA_DIR, Bible

DEFAULT_MODEL = "BAAI/bge-m3"


def embeddings_path(model_name: str) -> Path:
    return DATA_DIR / f"embeddings_{re.sub(r'[^A-Za-z0-9]+', '_', model_name)}.npy"


def load_model(model_name: str = DEFAULT_MODEL):
    import torch
    from sentence_transformers import SentenceTransformer

    device = "mps" if torch.backends.mps.is_available() else "cpu"
    model = SentenceTransformer(model_name, device=device)
    model.max_seq_length = 256
    return model


def _prefix(model_name: str, kind: str) -> str:
    return f"{kind}: " if "e5" in model_name.lower() else ""


def encode_passages(model, model_name: str, texts: list[str], batch_size: int = 64) -> np.ndarray:
    texts = [_prefix(model_name, "passage") + t for t in texts]
    emb = model.encode(texts, batch_size=batch_size, normalize_embeddings=True,
                       show_progress_bar=True, convert_to_numpy=True)
    return emb.astype(np.float16)


class VerseSearch:
    def __init__(self, bible: Bible, model_name: str = DEFAULT_MODEL):
        path = embeddings_path(model_name)
        if not path.exists():
            raise SystemExit(f"Index sémantique introuvable ({path}). Lancez : python construire_index.py")
        self.bible = bible
        self.model_name = model_name
        self.model = load_model(model_name)
        self.emb = np.load(path).astype(np.float32)
        self.keys = [(b, c, v) for b, c, v, _ in bible.rows]
        assert len(self.keys) == len(self.emb), "Index et texte biblique désynchronisés : reconstruisez l'index."

    def search(self, text: str, k: int = 3) -> list[tuple[float, tuple[int, int, int]]]:
        q = self.model.encode([_prefix(self.model_name, "query") + text],
                              normalize_embeddings=True, convert_to_numpy=True)[0].astype(np.float32)
        scores = self.emb @ q
        top = np.argpartition(-scores, k)[:k]
        top = top[np.argsort(-scores[top])]
        return [(float(scores[i]), self.keys[i]) for i in top]
