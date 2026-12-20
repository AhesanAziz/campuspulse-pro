"""Text embeddings behind one small interface.

Two backends, picked with the EMBEDDING_BACKEND setting:

* ``sentence-transformers`` (production): paraphrase-multilingual-MiniLM-L12-v2,
  384 dimensions, trained on 50+ languages including Bangla, so an English
  and a Bangla report about the same leak land close together.
* ``hashing`` (tests, CI, offline fallback): hashed character n-grams. No
  download, deterministic, but it only matches text that shares characters,
  so it cannot match English to Bangla. The evaluation reports both.
"""

import hashlib
import re
from functools import lru_cache
from typing import Protocol

import numpy as np

from app.core.config import get_settings

DIM = 384
ST_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


class Embedder(Protocol):
    name: str

    def encode(self, texts: list[str]) -> np.ndarray:
        """Return an (n, DIM) float32 array of L2-normalised vectors."""


def report_text(title: str, description: str) -> str:
    return f"{title.strip()}. {description.strip()}"


def _normalise(vectors: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return (vectors / norms).astype(np.float32)


class HashingEmbedder:
    name = "hashing-char-ngrams-v1"

    def __init__(self, ngram_range: tuple[int, int] = (2, 4)):
        self.lo, self.hi = ngram_range

    def _vector(self, text: str) -> np.ndarray:
        vec = np.zeros(DIM, dtype=np.float32)
        for word in re.findall(r"\w+", text.lower()):
            padded = f" {word} "
            for n in range(self.lo, self.hi + 1):
                for i in range(len(padded) - n + 1):
                    digest = hashlib.blake2b(padded[i : i + n].encode(), digest_size=8).digest()
                    h = int.from_bytes(digest, "little")
                    vec[h % DIM] += 1.0 if (h >> 63) & 1 else -1.0
        return np.sign(vec) * np.log1p(np.abs(vec))

    def encode(self, texts: list[str]) -> np.ndarray:
        return _normalise(np.stack([self._vector(t) for t in texts]))


class SentenceTransformerEmbedder:
    def __init__(self, model_name: str = ST_MODEL):
        from sentence_transformers import SentenceTransformer  # heavy import, lazy

        self.name = model_name
        self._model = SentenceTransformer(model_name, device="cpu")

    def encode(self, texts: list[str]) -> np.ndarray:
        vectors = self._model.encode(texts, batch_size=32, convert_to_numpy=True)
        return _normalise(np.asarray(vectors))


def make_embedder(backend: str) -> Embedder:
    if backend == "hashing":
        return HashingEmbedder()
    if backend == "sentence-transformers":
        return SentenceTransformerEmbedder()
    raise ValueError(f"Unknown embedding backend {backend!r}")


@lru_cache
def get_embedder() -> Embedder:
    return make_embedder(get_settings().embedding_backend)
