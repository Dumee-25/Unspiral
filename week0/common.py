"""Shared helpers for the Week-0 validation scripts."""

import sys
from functools import cache
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "api"))

RESULTS_DIR = Path(__file__).resolve().parent / "results"
RESULTS_DIR.mkdir(exist_ok=True)


@cache
def embedder():
    from sentence_transformers import SentenceTransformer

    from app.config import settings

    return SentenceTransformer(settings.embedding_model)


def embed(texts: list[str]) -> np.ndarray:
    return embedder().encode(texts, normalize_embeddings=True)


def cosine_matrix(vectors: np.ndarray) -> np.ndarray:
    return vectors @ vectors.T
