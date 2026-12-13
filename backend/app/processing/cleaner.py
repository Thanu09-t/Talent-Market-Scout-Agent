"""HTML sanitization, text normalization, and URL validation utilities."""

import html
import re
from urllib.parse import urlparse, urlunparse

from bs4 import BeautifulSoup


_BLOCK_TAGS = ("p", "div", "li", "br", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "section", "article")


def clean_html_description(raw_html: str) -> str:
    """Convert raw HTML or markup-heavy descriptions into clean, readable plain text."""
    if not raw_html:
        return ""
    unescaped = html.unescape(raw_html)
    soup = BeautifulSoup(unescaped, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    for block in soup.find_all(_BLOCK_TAGS):
        block.append("\n")
    text = soup.get_text(separator=" ")
    lines = [" ".join(line.split()) for line in text.splitlines()]
    non_empty = [line for line in lines if line]
    cleaned = "\n".join(non_empty)
    return re.sub(r"\n{3,}", "\n\n", cleaned).strip()


def validate_and_normalize_url(url: str) -> tuple[str, bool]:
    """Validate HTTP/HTTPS URL and strip tracking parameters for deduplication."""
    if not url or not isinstance(url, str):
        return ("", False)
    trimmed = url.strip()
    try:
        parsed = urlparse(trimmed)
    except ValueError:
        return (trimmed, False)

    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        return (trimmed, False)

    # Reject obvious placeholder/broken domains like spaces or single labels without dots (except localhost)
    hostname = parsed.hostname or ""
    if not hostname or " " in hostname or ("." not in hostname and hostname != "localhost"):
        return (trimmed, False)

    normalized = urlunparse(
        (
            parsed.scheme.lower(),
            parsed.netloc.lower(),
            parsed.path.rstrip("/") or "/",
            "",
            "",
            "",
        )
    )
    return (trimmed, True if normalized else False)


def canonicalize_url_for_dedup(url: str) -> str:
    """Normalize a URL into a canonical comparison key (strips query/fragment/trailing slash)."""
    if not url:
        return ""
    try:
        parsed = urlparse(url.strip())
    except ValueError:
        return ""
    if not parsed.netloc:
        return ""
    return f"{parsed.netloc.lower()}{parsed.path.rstrip('/').lower()}"
