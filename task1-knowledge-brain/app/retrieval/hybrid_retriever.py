import re
from dataclasses import dataclass
from typing import List, Optional
from sqlalchemy.orm import Session
from app.embeddings.embedder import cosine_similarity, embed_text
from app.models.db_models import Article, ArticleChunk

TOKEN_RE = re.compile(r"[a-z0-9]+")
STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "how", "can", "i", "to",
    "in", "on", "of", "for", "and", "or", "with", "do", "does", "what", "my",
    "it", "this", "that", "be", "from", "by", "as", "at",
}


@dataclass
class RetrievedChunk:
    chunk_id: str
    article_id: str
    article_title: str
    url: str
    heading: Optional[str]
    content: str
    source_type: str
    category: Optional[str]
    has_image_context: bool
    semantic_score: float
    keyword_score: float
    combined_score: float


def _keyword_tokens(text: str) -> set[str]:
    return {t for t in TOKEN_RE.findall(text.lower()) if t not in STOPWORDS and len(t) > 1}


def retrieve_chunks(
    db: Session,
    query: str,
    top_k: int = 5,
    include_images: bool = True,
    category: Optional[str] = None,
    source_type: Optional[str] = None,
) -> tuple[List[RetrievedChunk], float]:
    """
    Hybrid semantic + keyword retrieval over active chunks.
    Returns (top_chunks, calibrated_confidence).
    """
    q_vec = embed_text(query)
    q_tokens = _keyword_tokens(query)

    stmt = (
        db.query(ArticleChunk, Article)
        .join(Article, ArticleChunk.article_id == Article.id)
        .filter(ArticleChunk.is_active.is_(True), Article.is_active.is_(True))
    )
    if category:
        stmt = stmt.filter(Article.category == category)
    if source_type:
        stmt = stmt.filter(Article.source_type == source_type)

    rows = stmt.all()
    if not rows:
        return [], 0.0

    scored: List[RetrievedChunk] = []
    for chunk, article in rows:
        if not include_images and chunk.has_image_context and "[Screenshot:" in chunk.content and len(chunk.content) < 250:
            continue

        sem_score = max(0.0, cosine_similarity(q_vec, chunk.embedding_json or []))

        chunk_tokens = _keyword_tokens(f"{article.title} {chunk.heading or ''} {chunk.content}")
        if q_tokens:
            overlap = len(q_tokens & chunk_tokens) / len(q_tokens)
            # Exact phrase boost
            phrase_boost = 0.15 if query.lower().strip() in chunk.content.lower() else 0.0
            kw_score = min(1.0, overlap + phrase_boost)
        else:
            kw_score = 0.0

        # Hybrid score: 65% semantic cosine + 35% keyword overlap
        combined = 0.65 * sem_score + 0.35 * kw_score
        scored.append(
            RetrievedChunk(
                chunk_id=chunk.id,
                article_id=article.id,
                article_title=article.title,
                url=article.url,
                heading=chunk.heading,
                content=chunk.content,
                source_type=article.source_type,
                category=article.category,
                has_image_context=chunk.has_image_context,
                semantic_score=round(sem_score, 4),
                keyword_score=round(kw_score, 4),
                combined_score=round(combined, 4),
            )
        )

    scored.sort(key=lambda c: c.combined_score, reverse=True)

    # Deduplicate near-identical sections from the same article
    selected: List[RetrievedChunk] = []
    seen_keys: set[tuple[str, Optional[str]]] = set()
    for item in scored:
        key = (item.article_id, item.heading)
        if key in seen_keys and len(selected) >= 2:
            continue
        seen_keys.add(key)
        selected.append(item)
        if len(selected) >= top_k:
            break

    if not selected:
        return [], 0.0

    # Documented confidence calibration (hybrid_retrieval_score_v1):
    # Weighted blend of top-1 score (60%) and mean of top-3 scores (40%), scaled to [0, 0.99]
    top1 = selected[0].combined_score
    top3_mean = sum(c.combined_score for c in selected[:3]) / min(3, len(selected))
    raw_conf = 0.60 * top1 + 0.40 * top3_mean
    # Stretch realistic hybrid scores (0.20..0.75) into intuitive [0.0..0.99]
    calibrated = max(0.0, min(0.99, round(raw_conf * 1.35, 2)))
    return selected, calibrated
