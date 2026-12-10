import hashlib
import math
import re
from typing import List
import httpx
import numpy as np
from app.core.config import get_settings

TOKEN_RE = re.compile(r"[a-z0-9]+")


def _local_feature_hash_embedding(text: str, dim: int = 384) -> List[float]:
    """Deterministic L2-normalized dense embedding using word unigrams, bigrams, and char trigrams."""
    vec = np.zeros(dim, dtype=np.float32)
    tokens = TOKEN_RE.findall(text.lower())
    if not tokens:
        return vec.tolist()

    features: list[tuple[str, float]] = []
    for tok in tokens:
        features.append((f"w:{tok}", 1.0))
        if len(tok) >= 4:
            for i in range(len(tok) - 2):
                features.append((f"c:{tok[i:i+3]}", 0.35))
    for i in range(len(tokens) - 1):
        features.append((f"b:{tokens[i]}_{tokens[i+1]}", 1.25))

    for feat, weight in features:
        digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
        h = int.from_bytes(digest, "little")
        idx = h % dim
        sign = 1.0 if ((h >> 8) & 1) == 0 else -1.0
        vec[idx] += sign * weight

    norm = float(np.linalg.norm(vec))
    if norm > 0:
        vec /= norm
    return vec.tolist()


def embed_text(text: str) -> List[float]:
    """Generate an embedding vector using configured provider (local_tfidf default, optional openai)."""
    settings = get_settings()
    if settings.EMBEDDING_PROVIDER == "openai" and settings.OPENAI_API_KEY.strip():
        try:
            resp = httpx.post(
                "https://api.openai.com/v1/embeddings",
                headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                json={"model": "text-embedding-3-small", "input": text[:8000]},
                timeout=15.0,
            )
            resp.raise_for_status()
            return resp.json()["data"][0]["embedding"]
        except Exception:
            # Fall back safely to local deterministic embeddings
            pass
    return _local_feature_hash_embedding(text, dim=settings.EMBEDDING_DIM)


def cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    a = np.asarray(vec_a, dtype=np.float32)
    b = np.asarray(vec_b, dtype=np.float32)
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0.0 or math.isnan(denom):
        return 0.0
    return float(np.dot(a, b) / denom)
