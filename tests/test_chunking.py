from __future__ import annotations

import pytest

from src.chunking import (
    build_chunking_config,
    estimate_articles_chunks,
    estimate_chunk_count,
)
from src.models import CleanedArticle


def test_build_chunking_config_schema_and_validation() -> None:
    cfg = build_chunking_config(max_tokens_per_chunk=300, max_overlap_tokens=50)
    assert cfg == {
        "white_space_config": {
            "max_tokens_per_chunk": 300,
            "max_overlap_tokens": 50,
        }
    }
    with pytest.raises(ValueError):
        build_chunking_config(max_tokens_per_chunk=0, max_overlap_tokens=0)
    with pytest.raises(ValueError):
        build_chunking_config(max_tokens_per_chunk=100, max_overlap_tokens=100)


def test_estimate_chunk_count_sliding_window() -> None:
    assert estimate_chunk_count("   ", 300, 50) == (0, 0)
    assert estimate_chunk_count("one two three", 300, 50) == (3, 1)

    exact = " ".join(["w"] * 300)
    assert estimate_chunk_count(exact, 300, 50) == (300, 1)

    just_over = " ".join(["w"] * 301)
    assert estimate_chunk_count(just_over, 300, 50) == (301, 2)

    longer = " ".join(["w"] * 600)
    assert estimate_chunk_count(longer, 300, 50) == (600, 3)


def test_estimate_articles_chunks_totals() -> None:
    a1 = CleanedArticle("1", "A1", "a1", "https://ex.com/1", "", " ".join(["w"] * 100), "h1")
    a2 = CleanedArticle("2", "A2", "a2", "https://ex.com/2", "", " ".join(["w"] * 550), "h2")
    estimates, total = estimate_articles_chunks([a1, a2], 300, 50)

    assert [e.chunk_count for e in estimates] == [1, 2]
    assert total == 3
