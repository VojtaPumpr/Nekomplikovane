"""Embeddings for few-shot retrieval. Always local (never an external API)."""

from __future__ import annotations

import hashlib
import math
import threading
from typing import Protocol


class Embedder(Protocol):
    name: str
    dim: int

    def embed(self, text: str, kind: str = "passage") -> list[float]: ...


def _normalize(v: list[float]) -> list[float]:
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


class FakeEmbedder:
    """Deterministic bag-of-words hashing embedding (tests; no model download)."""

    def __init__(self, dim: int = 64):
        self.dim = dim
        self.name = f"fake-hash-{dim}"

    def embed(self, text: str, kind: str = "passage") -> list[float]:
        v = [0.0] * self.dim
        for tok in text.lower().split():
            h = int.from_bytes(hashlib.sha1(tok.encode("utf-8")).digest()[:8], "big")
            v[h % self.dim] += 1.0 if (h >> 32) & 1 else -1.0
        return _normalize(v)


class SentenceTransformerEmbedder:
    """multilingual-e5 via sentence-transformers; long text -> chunks -> mean pooling + norm."""

    def __init__(self, model: str = "intfloat/multilingual-e5-large", chunk_tokens: int = 480):
        from sentence_transformers import SentenceTransformer  # lazy: optional dependency

        self._model = SentenceTransformer(model)
        self.name = model.split("/")[-1]
        self.dim = int(self._model.get_sentence_embedding_dimension())
        self.chunk_words = max(50, int(chunk_tokens * 0.6))  # Czech: ~1.6 tokens per word
        self._lock = threading.Lock()  # one model shared by parallel analysis jobs

    def embed(self, text: str, kind: str = "passage") -> list[float]:
        words = text.split()
        chunks = [" ".join(words[i : i + self.chunk_words]) for i in range(0, max(len(words), 1), self.chunk_words)]
        prefix = "query: " if kind == "query" else "passage: "
        with self._lock:
            vecs = self._model.encode([prefix + c for c in chunks], normalize_embeddings=True)
        mean = [float(sum(col) / len(vecs)) for col in zip(*vecs)]
        return _normalize(mean)


def make_embedder(cfg: dict) -> Embedder:
    emb = cfg.get("embedding", {})
    if emb.get("provider") == "fake":
        return FakeEmbedder(int(emb.get("dim", 64)))
    return SentenceTransformerEmbedder(emb.get("model", "intfloat/multilingual-e5-large"), int(emb.get("chunk_tokens", 480)))
