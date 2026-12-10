import hashlib
import re
from dataclasses import dataclass, field
from typing import List, Optional
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
from app.core.security import sanitize_untrusted_text


@dataclass
class ParsedImage:
    url: str
    alt_text: str
    context: str


@dataclass
class ParsedArticle:
    url: str
    title: str
    category: Optional[str]
    folder: Optional[str]
    content_markdown: str
    content_hash: str
    headings: List[str] = field(default_factory=list)
    links: List[str] = field(default_factory=list)
    images: List[ParsedImage] = field(default_factory=list)


def parse_article_html(url: str, html: str) -> ParsedArticle:
    """Parse a Brilliant Directories / Freshdesk-style support article HTML into clean structured markdown."""
    soup = BeautifulSoup(html, "html.parser")

    # Remove irrelevant boilerplate
    for tag in soup(["script", "style", "nav", "footer", "header", "aside", "noscript", "iframe"]):
        tag.decompose()
    for cls in ["breadcrumb", "breadcrumbs", "sidebar", "related-articles", "article-feedback", "cookie-banner"]:
        for el in soup.find_all(class_=re.compile(cls, re.I)):
            # Preserve breadcrumb text for category/folder extraction before decomposing
            if "breadcrumb" in cls.lower():
                continue
            el.decompose()

    # Extract category / folder from breadcrumbs if present
    category = None
    folder = None
    breadcrumb_el = soup.find(class_=re.compile("breadcrumb", re.I))
    if breadcrumb_el:
        crumbs = [c.get_text(" ", strip=True) for c in breadcrumb_el.find_all(["a", "li", "span"])]
        crumbs = [c for c in dict.fromkeys(crumbs) if c and c.lower() not in ("home", "solutions", "knowledge base")]
        if len(crumbs) >= 1:
            category = crumbs[0][:255]
        if len(crumbs) >= 2:
            folder = crumbs[1][:255]
        breadcrumb_el.decompose()

    # Title
    h1 = soup.find("h1")
    title_tag = soup.find("title")
    title = (h1.get_text(" ", strip=True) if h1 else None) or (title_tag.get_text(" ", strip=True) if title_tag else "")
    title = sanitize_untrusted_text(title or urlparse(url).path.split("/")[-1].replace("-", " ").title(), max_chars=300)

    # Main content container
    main = (
        soup.find("article")
        or soup.find(class_=re.compile(r"(article-body|solution-content|kb-article|main-content)", re.I))
        or soup.find("main")
        or soup.body
        or soup
    )

    headings: List[str] = []
    links: List[str] = []
    images: List[ParsedImage] = []
    lines: List[str] = [f"# {title}"]
    seen_img_urls = set()

    for el in main.find_all(["h1", "h2", "h3", "h4", "p", "ul", "ol", "table", "img", "pre"]):
        if el.name in ("h1", "h2", "h3", "h4"):
            text = el.get_text(" ", strip=True)
            if text and text != title:
                level = "#" * int(el.name[1])
                headings.append(text)
                lines.append(f"\n{level} {text}")
        elif el.name == "p":
            text = el.get_text(" ", strip=True)
            if text:
                lines.append(text)
            for a in el.find_all("a", href=True):
                links.append(urljoin(url, a["href"]))
        elif el.name in ("ul", "ol"):
            # Avoid double-processing nested lists
            if el.find_parent(["ul", "ol"]):
                continue
            for idx, li in enumerate(el.find_all("li", recursive=False), start=1):
                li_text = li.get_text(" ", strip=True)
                if li_text:
                    prefix = f"{idx}." if el.name == "ol" else "-"
                    lines.append(f"{prefix} {li_text}")
        elif el.name == "table":
            rows = []
            for tr in el.find_all("tr"):
                cells = [c.get_text(" ", strip=True) for c in tr.find_all(["th", "td"])]
                if any(cells):
                    rows.append(" | ".join(cells))
            if rows:
                lines.append("\n" + "\n".join(rows))
        elif el.name == "pre":
            code = el.get_text("\n", strip=True)
            if code:
                lines.append(f"```\n{code}\n```")
        elif el.name == "img":
            src = el.get("src") or el.get("data-src")
            if src:
                abs_src = urljoin(url, src.strip())
                if abs_src not in seen_img_urls:
                    seen_img_urls.add(abs_src)
                    alt = (el.get("alt") or "").strip()
                    parent_text = el.parent.get_text(" ", strip=True)[:200] if el.parent else ""
                    images.append(ParsedImage(url=abs_src, alt_text=alt, context=parent_text))

    content_markdown = sanitize_untrusted_text("\n".join(lines).strip(), max_chars=60000)
    content_hash = hashlib.sha256(content_markdown.encode("utf-8")).hexdigest()

    return ParsedArticle(
        url=url,
        title=title,
        category=category,
        folder=folder,
        content_markdown=content_markdown,
        content_hash=content_hash,
        headings=headings,
        links=list(dict.fromkeys(links))[:50],
        images=images,
    )
