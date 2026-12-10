import asyncio
import hashlib
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Dict, List, Optional
import httpx
from sqlalchemy.orm import Session
from app.chunking.chunker import chunk_markdown
from app.core.config import get_settings
from app.core.security import validate_safe_url
from app.embeddings.embedder import embed_text
from app.models.db_models import (
    Article,
    ArticleChunk,
    ArticleVersion,
    AuditLog,
    IngestionRun,
    IngestionUrlStatus,
    utcnow,
)
from app.multimodal.image_processor import process_article_images
from app.parsing.html_parser import parse_article_html


@dataclass
class SitemapEntry:
    url: str
    lastmod: Optional[str] = None


def parse_sitemap_xml(xml_text: str) -> List[SitemapEntry]:
    """Parse standard XML sitemap (and handle namespaces) into deduplicated entries."""
    root = ET.fromstring(xml_text)
    entries: List[SitemapEntry] = []
    seen = set()

    for elem in root.iter():
        if elem.tag.endswith("url"):
            loc = None
            lastmod = None
            for child in elem:
                if child.tag.endswith("loc") and child.text:
                    loc = child.text.strip()
                elif child.tag.endswith("lastmod") and child.text:
                    lastmod = child.text.strip()
            if loc and loc not in seen:
                seen.add(loc)
                entries.append(SitemapEntry(url=loc, lastmod=lastmod))
    return entries


async def fetch_with_retry(
    client: httpx.AsyncClient, url: str, max_retries: int = 3, base_delay: float = 0.8
) -> httpx.Response:
    safe_url = validate_safe_url(url)
    last_exc = None
    for attempt in range(max_retries):
        try:
            resp = await client.get(safe_url)
            if resp.status_code in (429, 500, 502, 503, 504):
                await asyncio.sleep(base_delay * (2 ** attempt))
                continue
            return resp
        except Exception as exc:
            last_exc = exc
            await asyncio.sleep(base_delay * (2 ** attempt))
    if last_exc:
        raise last_exc
    raise RuntimeError(f"Failed to fetch {url} after {max_retries} attempts")


async def run_sitemap_ingestion(
    db: Session,
    sitemap_url: Optional[str] = None,
    max_articles: Optional[int] = None,
    run_type: str = "manual",
    resume_run_id: Optional[str] = None,
    process_images: bool = True,
) -> IngestionRun:
    """
    Polite, resumable, incremental sitemap ingestion.
    Detects added, changed, and removed articles; deactivates removed articles.
    """
    settings = get_settings()
    target_sitemap = sitemap_url or settings.SITEMAP_URL
    limit = max_articles or settings.CRAWL_MAX_ARTICLES

    if resume_run_id:
        run = db.query(IngestionRun).filter(IngestionRun.id == resume_run_id).first()
        if not run:
            raise KeyError(f"Ingestion run {resume_run_id} not found")
        run.status = "running"
    else:
        run = IngestionRun(run_type=run_type, status="running")
        db.add(run)
        db.commit()
        db.refresh(run)

    headers = {"User-Agent": "AITechConsultant-KnowledgeBrain/1.0 (polite-indexer)"}
    async with httpx.AsyncClient(timeout=settings.CRAWL_TIMEOUT_SECONDS, headers=headers, follow_redirects=True) as client:
        try:
            sm_resp = await fetch_with_retry(client, target_sitemap)
            sm_resp.raise_for_status()
            entries = parse_sitemap_xml(sm_resp.text)
        except Exception as exc:
            run.status = "failed"
            run.error_summary = f"Sitemap fetch failed: {exc}"
            run.completed_at = utcnow()
            db.commit()
            return run

        # Handle removed articles only when inspecting full sitemap (no small limit truncation)
        sitemap_urls = {e.url for e in entries}
        if not max_articles:
            existing_public = (
                db.query(Article)
                .filter(Article.source_type == "public_article", Article.is_active.is_(True))
                .all()
            )
            for art in existing_public:
                if art.url not in sitemap_urls:
                    art.is_active = False
                    art.ingestion_status = "removed"
                    db.query(ArticleChunk).filter(ArticleChunk.article_id == art.id).update({"is_active": False})
                    run.removed_count += 1

        target_entries = entries[:limit] if limit else entries
        run.total_urls = len(target_entries)
        db.commit()

        # Skip URLs already completed in a resumed run
        completed_urls = {
            row.url
            for row in db.query(IngestionUrlStatus)
            .filter(IngestionUrlStatus.run_id == run.id, IngestionUrlStatus.status == "success")
            .all()
        }

        sem = asyncio.Semaphore(settings.CRAWL_CONCURRENCY)

        async def _crawl_one(entry: SitemapEntry):
            if entry.url in completed_urls:
                return
            async with sem:
                await asyncio.sleep(settings.CRAWL_DELAY_SECONDS)
                try:
                    resp = await fetch_with_retry(client, entry.url)
                    status_code = resp.status_code
                    if status_code >= 400:
                        db.add(
                            IngestionUrlStatus(
                                run_id=run.id,
                                url=entry.url,
                                status="failed",
                                http_status=status_code,
                                error_message=f"HTTP {status_code}",
                            )
                        )
                        run.failed_count += 1
                        run.processed_urls += 1
                        db.commit()
                        return

                    parsed = parse_article_html(entry.url, resp.text)
                    existing = db.query(Article).filter(Article.url == entry.url).first()

                    if existing and existing.content_hash == parsed.content_hash and existing.is_active:
                        existing.last_crawled_at = utcnow()
                        db.add(
                            IngestionUrlStatus(
                                run_id=run.id, url=entry.url, status="success", http_status=status_code
                            )
                        )
                        run.processed_urls += 1
                        db.commit()
                        return

                    if existing:
                        ver_count = (
                            db.query(ArticleVersion)
                            .filter(ArticleVersion.article_id == existing.id)
                            .count()
                        )
                        db.add(
                            ArticleVersion(
                                article_id=existing.id,
                                version_number=ver_count + 1,
                                content_hash=existing.content_hash,
                                content_markdown=existing.content_markdown,
                            )
                        )
                        existing.title = parsed.title
                        existing.category = parsed.category
                        existing.folder = parsed.folder
                        existing.content_markdown = parsed.content_markdown
                        existing.content_hash = parsed.content_hash
                        existing.last_modified_sitemap = entry.lastmod
                        existing.http_status = status_code
                        existing.ingestion_status = "indexed"
                        existing.is_active = True
                        existing.last_crawled_at = utcnow()
                        db.query(ArticleChunk).filter(ArticleChunk.article_id == existing.id).delete()
                        article = existing
                        run.updated_count += 1
                    else:
                        article = Article(
                            url=entry.url,
                            title=parsed.title,
                            category=parsed.category,
                            folder=parsed.folder,
                            content_markdown=parsed.content_markdown,
                            content_hash=parsed.content_hash,
                            last_modified_sitemap=entry.lastmod,
                            http_status=status_code,
                            ingestion_status="indexed",
                            is_active=True,
                            source_type="public_article",
                        )
                        db.add(article)
                        db.flush()
                        run.added_count += 1

                    # Process images & append visual knowledge
                    img_contexts: list[str] = []
                    if process_images and parsed.images:
                        img_contexts = await process_article_images(db, article.id, parsed.images)

                    full_md = parsed.content_markdown
                    if img_contexts:
                        full_md += "\n\n## Visual & Screenshot Context\n" + "\n".join(img_contexts)

                    for ch in chunk_markdown(full_md, title=parsed.title):
                        db.add(
                            ArticleChunk(
                                article_id=article.id,
                                chunk_index=ch.chunk_index,
                                heading=ch.heading,
                                content=ch.content,
                                token_count=ch.token_count,
                                embedding_json=embed_text(f"{parsed.title} {ch.heading or ''} {ch.content}"),
                                is_active=True,
                                has_image_context=ch.has_image_context,
                            )
                        )

                    db.add(
                        IngestionUrlStatus(
                            run_id=run.id, url=entry.url, status="success", http_status=status_code
                        )
                    )
                    run.processed_urls += 1
                    db.commit()
                except Exception as exc:
                    db.add(
                        IngestionUrlStatus(
                            run_id=run.id,
                            url=entry.url,
                            status="failed",
                            error_message=str(exc)[:500],
                        )
                    )
                    run.failed_count += 1
                    run.processed_urls += 1
                    db.commit()

        # Batch execution
        batch_size = 10
        for i in range(0, len(target_entries), batch_size):
            batch = target_entries[i : i + batch_size]
            await asyncio.gather(*[_crawl_one(e) for e in batch])

        run.status = "completed"
        run.completed_at = utcnow()
        db.add(
            AuditLog(
                service="task1",
                event_type="ingestion_completed",
                actor="system",
                entity_type="ingestion_run",
                entity_id=run.id,
                details={
                    "added": run.added_count,
                    "updated": run.updated_count,
                    "removed": run.removed_count,
                    "failed": run.failed_count,
                },
            )
        )
        db.commit()
        db.refresh(run)
        return run


SAMPLE_ARTICLES: List[Dict[str, str]] = [
    {
        "url": "https://support.brilliantdirectories.com/support/solutions/articles/12000045123-how-to-connect-stripe-payment-gateway",
        "title": "How to Connect Stripe Payment Gateway",
        "category": "Finance & Payments",
        "folder": "Payment Gateways",
        "content_markdown": (
            "# How to Connect Stripe Payment Gateway\n\n"
            "## Overview\n"
            "Brilliant Directories integrates natively with Stripe to process recurring membership subscriptions, one-time lead purchases, and digital product payments.\n\n"
            "## Step-by-Step Configuration\n"
            "1. Log in to your Brilliant Directories Admin Dashboard.\n"
            "2. Navigate to Finance > Payment Settings in the left sidebar.\n"
            "3. Select Stripe from the Active Payment Gateway dropdown.\n"
            "4. Enter your Stripe Live Publishable Key and Secret Key.\n"
            "5. Click Save Changes and run a test transaction using a $1 test plan.\n\n"
            "## Visual & Screenshot Context\n"
            "[Screenshot: Admin Finance > Payment Settings screen showing Stripe Publishable Key, Secret Key, and Currency selector | Visible Text: Save Payment Settings]"
        ),
    },
    {
        "url": "https://support.brilliantdirectories.com/support/solutions/articles/12000045201-configuring-membership-plans-and-pricing",
        "title": "Configuring Membership Plans and Pricing",
        "category": "Members & Plans",
        "folder": "Membership Levels",
        "content_markdown": (
            "# Configuring Membership Plans and Pricing\n\n"
            "## Creating a Membership Plan\n"
            "1. Go to Finance > Membership Plans in the Admin panel.\n"
            "2. Click New Membership Plan or Edit an existing tier.\n"
            "3. Set billing frequency (Monthly, Quarterly, Yearly, or One-Time) and price.\n"
            "4. Configure Post Publishing Privileges, Search Visibility Priority, and Lead Receiving permissions.\n"
            "5. Save the plan to make it selectable on the public /join signup page."
        ),
    },
    {
        "url": "https://support.brilliantdirectories.com/support/solutions/articles/12000045310-custom-domain-and-ssl-setup",
        "title": "Custom Domain and SSL Setup",
        "category": "Settings & Domains",
        "folder": "DNS & SSL",
        "content_markdown": (
            "# Custom Domain and SSL Setup\n\n"
            "## DNS Records Required\n"
            "To connect your custom domain, update your registrar DNS settings:\n"
            "- Point the A Record (@) to your dedicated Brilliant Directories IP address.\n"
            "- Point the www CNAME record to your primary domain.\n\n"
            "## Enabling SSL\n"
            "Once DNS propagation completes (typically 1-24 hours), navigate to Settings > Domain Manager and click Install Free Let's Encrypt SSL Certificate."
        ),
    },
    {
        "url": "https://support.brilliantdirectories.com/support/solutions/articles/12000045400-webhooks-and-zapier-integration",
        "title": "Webhooks and Zapier Integration",
        "category": "Developer & Integrations",
        "folder": "API & Webhooks",
        "content_markdown": (
            "# Webhooks and Zapier Integration\n\n"
            "## Supported Webhook Events\n"
            "Brilliant Directories supports outbound webhooks for Member Signups, Paid Upgrades, Lead Submissions, and Form Inquiries.\n\n"
            "## Setup Instructions\n"
            "1. Navigate to Developer Hub > Webhooks.\n"
            "2. Enable the desired event trigger and paste your Zapier or custom HTTPS endpoint URL.\n"
            "3. Use the Send Test Payload button to verify JSON delivery."
        ),
    },
    {
        "url": "https://support.brilliantdirectories.com/support/solutions/articles/12000045512-managing-member-import-via-csv",
        "title": "Managing Member Import via CSV",
        "category": "Members & Plans",
        "folder": "Data Import",
        "content_markdown": (
            "# Managing Member Import via CSV\n\n"
            "## Bulk CSV Import\n"
            "You can bulk import business listings using Members > Import Members.\n"
            "Required columns include email, first_name, last_name, company, and subscription_id.\n"
            "Duplicate email addresses are skipped automatically unless Overwrite Existing is checked."
        ),
    },
]


def seed_sample_knowledge_base(db: Session) -> int:
    """Seed realistic Brilliant Directories sample articles for offline/demo evaluation."""
    added = 0
    for item in SAMPLE_ARTICLES:
        existing = db.query(Article).filter(Article.url == item["url"]).first()
        if existing:
            continue
        md = item["content_markdown"]
        content_hash = hashlib.sha256(md.encode("utf-8")).hexdigest()
        article = Article(
            url=item["url"],
            title=item["title"],
            category=item["category"],
            folder=item["folder"],
            content_markdown=md,
            content_hash=content_hash,
            http_status=200,
            ingestion_status="indexed",
            is_active=True,
            source_type="public_article",
        )
        db.add(article)
        db.flush()

        for ch in chunk_markdown(md, title=item["title"]):
            db.add(
                ArticleChunk(
                    article_id=article.id,
                    chunk_index=ch.chunk_index,
                    heading=ch.heading,
                    content=ch.content,
                    token_count=ch.token_count,
                    embedding_json=embed_text(f"{item['title']} {ch.heading or ''} {ch.content}"),
                    is_active=True,
                    has_image_context=ch.has_image_context,
                )
            )
        added += 1
    db.commit()
    return added
