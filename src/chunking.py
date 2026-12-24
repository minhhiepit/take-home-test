from __future__ import annotations

from dataclasses import dataclass

from src.models import CleanedArticle


@dataclass(frozen=True)
class ChunkEstimate:

    article_id: str
    slug: str
    token_count: int
    chunk_count: int


def build_chunking_config(max_tokens_per_chunk: int = 300, max_overlap_tokens: int = 50) -> dict:
    if max_tokens_per_chunk <= 0:
        raise ValueError("max_tokens_per_chunk must be > 0")
    if max_overlap_tokens < 0 or max_overlap_tokens >= max_tokens_per_chunk:
        raise ValueError("max_overlap_tokens must be >= 0 and < max_tokens_per_chunk")

    return {
        "white_space_config": {
            "max_tokens_per_chunk": max_tokens_per_chunk,
            "max_overlap_tokens": max_overlap_tokens,
        }
    }


def estimate_chunk_count(
    text: str,
    max_tokens_per_chunk: int = 300,
    max_overlap_tokens: int = 50,
) -> tuple[int, int]:
    if max_tokens_per_chunk <= 0:
        raise ValueError("max_tokens_per_chunk must be > 0")
    if max_overlap_tokens < 0 or max_overlap_tokens >= max_tokens_per_chunk:
        raise ValueError("max_overlap_tokens must be >= 0 and < max_tokens_per_chunk")

    tokens = text.split()
    total_tokens = len(tokens)
    if total_tokens == 0:
        return 0, 0
    if total_tokens <= max_tokens_per_chunk:
        return total_tokens, 1

    stride = max_tokens_per_chunk - max_overlap_tokens
    chunks = 0
    start = 0
    while start < total_tokens:
        chunks += 1
        end = start + max_tokens_per_chunk
        if end >= total_tokens:
            break
        start += stride

    return total_tokens, chunks


def estimate_articles_chunks(
    articles: list[CleanedArticle],
    max_tokens_per_chunk: int = 300,
    max_overlap_tokens: int = 50,
) -> tuple[list[ChunkEstimate], int]:
    estimates: list[ChunkEstimate] = []
    total_chunks = 0

    for article in articles:
        token_count, chunk_count = estimate_chunk_count(
            article.markdown,
            max_tokens_per_chunk=max_tokens_per_chunk,
            max_overlap_tokens=max_overlap_tokens,
        )
        estimates.append(
            ChunkEstimate(
                article_id=article.article_id,
                slug=article.slug,
                token_count=token_count,
                chunk_count=chunk_count,
            )
        )
        total_chunks += chunk_count

    return estimates, total_chunks
