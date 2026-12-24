from __future__ import annotations

from pathlib import Path

from src.cleaner import (
    clean_article,
    html_to_markdown,
    normalize_markdown,
    save_articles,
    slugify,
)
from src.models import RawArticle


def test_slugify_basic_and_collision_safe() -> None:
    assert slugify("How to Use YouTube with OptiSigns!") == "how-to-use-youtube-with-optisigns"
    assert slugify("   ---   ", fallback="article-123") == "article-123"
    long_title = "a" * 120
    assert len(slugify(long_title)) == 80


def test_html_to_markdown_strips_noise_and_preserves_structure() -> None:
    html = """
    <nav class="navbar">Top Menu</nav>
    <div class="ad-banner ads">Buy Now!</div>
    <script>alert('xss')</script>
    <iframe src="https://ads.example.com"></iframe>
    <div class="article-votes">Was this helpful?</div>
    <h2>Setup Guide</h2>
    <p>Jump to <a href="#Step1">Step 1</a> or <a href="/hc/en-us/articles/123">Related Doc</a>.</p>
    <p>Ignore <a href="javascript:void(0)">bad link</a>.</p>
    <pre><code class="language-json">{\n  "ok": true\n}</code></pre>
    <table class="wysiwyg-table">
      <tr><th>Key</th><th>Value</th></tr>
      <tr><td>Mode</td><td>Auto</td></tr>
    </table>
    <footer>Footer Copyright</footer>
    """
    md = html_to_markdown(html)

    assert "Top Menu" not in md
    assert "Buy Now!" not in md
    assert "alert('xss')" not in md
    assert "Was this helpful?" not in md
    assert "Footer Copyright" not in md
    assert "## Setup Guide" in md
    assert "[Step 1](#Step1)" in md
    assert "[Related Doc](/hc/en-us/articles/123)" in md
    assert "javascript:" not in md
    assert "bad link" in md
    assert "```json\n{\n  \"ok\": true\n}\n```" in md
    assert "| Key | Value |" in md
    assert "| Mode | Auto |" in md


def test_normalize_markdown_preserves_code_block_whitespace() -> None:
    raw = "Line 1\n\n\n\n\nLine 2   \n\n```python\ndef f():\n    return 1\n\n\n    # inside\n```\n"
    normalized = normalize_markdown(raw)

    assert "Line 1\n\n\nLine 2" in normalized
    assert "    return 1\n\n\n    # inside" in normalized
    assert "Line 2   " not in normalized


def test_clean_article_hash_ignores_updated_at_and_deduplicates_slug() -> None:
    raw_v1 = RawArticle(
        article_id="100",
        title="Same Title",
        html_url="https://support.optisigns.com/hc/en-us/articles/100",
        body_html="<p>Hello world</p>",
        updated_at="2026-01-01T00:00:00Z",
    )
    raw_v2_same_body = RawArticle(
        article_id="100",
        title="Same Title",
        html_url="https://support.optisigns.com/hc/en-us/articles/100",
        body_html="<p>Hello world</p>",
        updated_at="2026-12-01T00:00:00Z",
    )
    raw_v3_changed = RawArticle(
        article_id="100",
        title="Same Title",
        html_url="https://support.optisigns.com/hc/en-us/articles/100",
        body_html="<p>Hello updated world</p>",
        updated_at="2026-12-02T00:00:00Z",
    )
    raw_duplicate_title = RawArticle(
        article_id="200",
        title="Same Title",
        html_url="https://support.optisigns.com/hc/en-us/articles/200",
        body_html="<p>Other doc</p>",
        updated_at="2026-12-02T00:00:00Z",
    )

    used: set[str] = set()
    c1 = clean_article(raw_v1, used_slugs=used)
    c2 = clean_article(raw_v2_same_body, used_slugs=used)
    c3 = clean_article(raw_v3_changed, used_slugs=used)
    c_dup = clean_article(raw_duplicate_title, used_slugs=used)

    assert "Article URL: https://support.optisigns.com/hc/en-us/articles/100" in c1.markdown
    assert c1.content_hash == c2.content_hash
    assert c1.content_hash != c3.content_hash
    assert c1.slug == "same-title"
    assert c_dup.slug == "same-title-200"


def test_save_articles_writes_markdown_files(tmp_path: Path) -> None:
    raw = RawArticle(
        article_id="360051014713",
        title="How to Use YouTube",
        html_url="https://support.optisigns.com/hc/en-us/articles/360051014713",
        body_html="<h2>Steps</h2><p>Paste link.</p>",
        updated_at="2026-11-25T18:07:32Z",
    )
    saved = save_articles([raw], tmp_path)

    assert len(saved) == 1
    out_file = tmp_path / "how-to-use-youtube.md"
    assert out_file.exists()
    content = out_file.read_text(encoding="utf-8")
    assert content.startswith("# How to Use YouTube\n\nArticle URL: ")
    assert saved[0].file_path == out_file
