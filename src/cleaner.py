from __future__ import annotations

import hashlib
import re
import unicodedata
from pathlib import Path

from bs4 import BeautifulSoup, Tag
from markdownify import MarkdownConverter

from src.models import CleanedArticle, RawArticle

NOISE_TAGS = (
    "script",
    "style",
    "noscript",
    "nav",
    "footer",
    "aside",
    "form",
    "button",
    "svg",
    "iframe",
)

NOISE_CLASS_OR_ID_PATTERN = re.compile(
    r"\b("
    r"ad|ads|advert|advertisement|promo|promotion|"
    r"nav|navbar|navigation|sidebar|breadcrumb|breadcrumbs|"
    r"footer|social|share|sharing|vote|voting|feedback|"
    r"article-votes|article-comments|related-articles|cookie"
    r")\b",
    re.IGNORECASE,
)

class _HelpCenterMarkdownConverter(MarkdownConverter):

    def convert_pre(self, el: Tag, text: str, parent_tags: set[str]) -> str:
        code_tag = el.find("code")
        language = ""
        raw_code = code_tag.get_text() if code_tag else el.get_text()
        if code_tag:
            for cls in code_tag.get("class", []):
                if cls.startswith("language-"):
                    language = cls.removeprefix("language-").strip()
                    break
                if cls.startswith("lang-"):
                    language = cls.removeprefix("lang-").strip()
                    break
        code_body = raw_code.rstrip("\n")
        return f"\n\n```{language}\n{code_body}\n```\n\n"

    def convert_a(self, el: Tag, text: str, parent_tags: set[str]) -> str:
        href = (el.get("href") or "").strip()
        label = text.strip()
        if not href or href.lower().startswith(("javascript:", "mailto:void")):
            return label
        if not label:
            return href
        return f"[{label}]({href})"

def slugify(text: str, fallback: str = "article") -> str:
    normalized = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", normalized.lower()).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)
    if not slug:
        return fallback
    return slug[:80].rstrip("-") or fallback

def _is_noise_element(tag: Tag) -> bool:
    if not isinstance(tag, Tag):
        return False
    attrs_to_check: list[str] = []
    if tag.get("id"):
        attrs_to_check.append(str(tag.get("id")))
    classes = tag.get("class")
    if isinstance(classes, list):
        attrs_to_check.extend(str(c) for c in classes)
    elif isinstance(classes, str):
        attrs_to_check.append(classes)
    role = tag.get("role")
    if role:
        attrs_to_check.append(str(role))

    combined = " ".join(attrs_to_check)
    return bool(combined and NOISE_CLASS_OR_ID_PATTERN.search(combined))


def _strip_noise(soup: BeautifulSoup) -> None:
    for tag in soup.find_all(NOISE_TAGS):
        tag.decompose()

    for tag in list(soup.find_all(True)):
        if tag.parent is None:
            continue
        if _is_noise_element(tag):
            tag.decompose()

    for tag in list(soup.find_all(["p", "div", "span"])):
        if tag.parent is None:
            continue
        if tag.find(["img", "pre", "code", "table", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6"]):
            continue
        if not tag.get_text(strip=True):
            tag.decompose()

def normalize_markdown(markdown: str) -> str:
    lines = markdown.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    cleaned_lines: list[str] = []
    in_code_block = False
    blank_count = 0

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```"):
            in_code_block = not in_code_block
            blank_count = 0
            cleaned_lines.append(line.rstrip())
            continue

        if in_code_block:
            cleaned_lines.append(line.rstrip())
            continue

        line = line.replace("\u00a0", " ").rstrip()
        if not line.strip():
            blank_count += 1
            if blank_count <= 2:
                cleaned_lines.append("")
        else:
            blank_count = 0
            cleaned_lines.append(line)

    return "\n".join(cleaned_lines).strip()

def html_to_markdown(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    _strip_noise(soup)

    converter = _HelpCenterMarkdownConverter(
        heading_style="ATX",
        bullets="-",
        strip=["font"],
    )
    rendered = converter.convert_soup(soup)
    return normalize_markdown(rendered)


def compute_content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def clean_article(raw: RawArticle, used_slugs: set[str] | None = None) -> CleanedArticle:
    base_slug = slugify(raw.title, fallback=f"article-{raw.article_id}")
    slug = base_slug
    if used_slugs is not None:
        if slug in used_slugs:
            slug = f"{base_slug}-{raw.article_id}"
        used_slugs.add(slug)

    body_md = html_to_markdown(raw.body_html)
    hash_payload = f"{raw.title}\n{raw.html_url}\n{body_md}"
    content_hash = compute_content_hash(hash_payload)

    header = (
        f"# {raw.title}\n\n"
        f"Article URL: {raw.html_url}\n"
        f"Article ID: {raw.article_id}\n"
        f"Last Updated: {raw.updated_at}\n\n"
        f"---\n\n"
    )
    full_markdown = f"{header}{body_md}\n"

    return CleanedArticle(
        article_id=raw.article_id,
        title=raw.title,
        slug=slug,
        html_url=raw.html_url,
        updated_at=raw.updated_at,
        markdown=full_markdown,
        content_hash=content_hash,
    )

def save_articles(articles: list[RawArticle], output_dir: Path) -> list[CleanedArticle]:
    output_dir.mkdir(parents=True, exist_ok=True)
    used_slugs: set[str] = set()
    cleaned_articles: list[CleanedArticle] = []

    for raw in articles:
        cleaned = clean_article(raw, used_slugs=used_slugs)
        file_path = output_dir / f"{cleaned.slug}.md"
        file_path.write_text(cleaned.markdown, encoding="utf-8")
        cleaned_articles.append(
            CleanedArticle(
                article_id=cleaned.article_id,
                title=cleaned.title,
                slug=cleaned.slug,
                html_url=cleaned.html_url,
                updated_at=cleaned.updated_at,
                markdown=cleaned.markdown,
                content_hash=cleaned.content_hash,
                file_path=file_path,
            )
        )

    return cleaned_articles
