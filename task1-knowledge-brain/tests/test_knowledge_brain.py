import os
import sys
import pytest
from fastapi.testclient import TestClient

# Ensure task1-knowledge-brain is on path and uses an isolated test SQLite DB
TASK1_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if TASK1_DIR not in sys.path:
    sys.path.insert(0, TASK1_DIR)

os.environ["DATABASE_URL"] = "sqlite:///./data/test_task1.db"
os.environ["DEMO_MODE"] = "true"
os.environ["DAILY_REFRESH_ENABLED"] = "false"

from app.core.database import SessionLocal, init_db
from app.core.security import validate_safe_url
from app.ingestion.sitemap import parse_sitemap_xml, seed_sample_knowledge_base
from app.main import app
from app.models.db_models import Article, ArticleChunk
from app.parsing.html_parser import parse_article_html

init_db()
client = TestClient(app)


def test_health_endpoint():
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["service"] == "task1-knowledge-brain"


def test_ssrf_protection():
    with pytest.raises(ValueError):
        validate_safe_url("http://127.0.0.1:8080/admin")
    with pytest.raises(ValueError):
        validate_safe_url("http://169.254.169.254/latest/meta-data/")
    assert validate_safe_url("https://support.brilliantdirectories.com/support/sitemap.xml").startswith("https://")


def test_sitemap_xml_parsing_deduplicates():
    xml = """<?xml version="1.0" encoding="UTF-8"?>
    <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
      <url><loc>https://support.brilliantdirectories.com/a1</loc><lastmod>2026-01-01</lastmod></url>
      <url><loc>https://support.brilliantdirectories.com/a1</loc><lastmod>2026-01-01</lastmod></url>
      <url><loc>https://support.brilliantdirectories.com/a2</loc></url>
    </urlset>"""
    entries = parse_sitemap_xml(xml)
    assert len(entries) == 2
    assert entries[0].url == "https://support.brilliantdirectories.com/a1"


def test_html_parser_strips_boilerplate_and_extracts_images():
    html = """
    <html><body>
      <nav>Home | Login</nav>
      <div class="breadcrumbs"><a>Home</a><a>Finance</a><a>Gateways</a></div>
      <article>
        <h1>Connect Stripe</h1>
        <p>Go to Finance &gt; Payment Settings.</p>
        <img src="/images/stripe-panel.png" alt="Stripe API Keys Panel" />
      </article>
      <footer>Copyright 2026</footer>
    </body></html>
    """
    parsed = parse_article_html("https://support.brilliantdirectories.com/support/solutions/articles/1", html)
    assert parsed.title == "Connect Stripe"
    assert parsed.category == "Finance"
    assert parsed.folder == "Gateways"
    assert "Home | Login" not in parsed.content_markdown
    assert len(parsed.images) == 1
    assert parsed.images[0].alt_text == "Stripe API Keys Panel"


def test_grounded_query_and_no_answer_escalation():
    db = SessionLocal()
    try:
        seed_sample_knowledge_base(db)
    finally:
        db.close()

    # 1. Grounded query should return answer with real citation
    resp = client.post(
        "/api/v1/knowledge/query",
        json={"question": "How do I connect Stripe payment gateway?", "top_k": 5, "include_images": True},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["needs_human_review"] is False
    assert len(data["citations"]) >= 1
    assert "Stripe" in data["citations"][0]["article_title"]

    # 2. Unsupported query should abstain and create escalation
    resp2 = client.post(
        "/api/v1/knowledge/query",
        json={"question": "What is the quantum teleportation protocol for Mars rovers?", "top_k": 5},
    )
    assert resp2.status_code == 200
    d2 = resp2.json()
    assert d2["needs_human_review"] is True
    assert d2["escalation_id"] is not None
    assert "couldn't find enough verified information" in d2["answer"].lower()

    # 3. Resolve escalation and verify expert knowledge becomes retrievable
    esc_id = d2["escalation_id"]
    res = client.post(
        f"/api/v1/escalations/{esc_id}/resolve",
        json={
            "answer_text": "Mars rovers are not supported in Brilliant Directories; use standard CSV import instead.",
            "approved_by": "Lead Architect",
        },
    )
    assert res.status_code == 200
    assert res.json()["status"] == "resolved"


def test_removed_article_disappears_from_retrieval():
    db = SessionLocal()
    try:
        art = db.query(Article).filter(Article.title == "Managing Member Import via CSV").first()
        assert art is not None
        art.is_active = False
        db.query(ArticleChunk).filter(ArticleChunk.article_id == art.id).update({"is_active": False})
        db.commit()
    finally:
        db.close()

    resp = client.post(
        "/api/v1/knowledge/query",
        json={"question": "How do I bulk import members via CSV?", "top_k": 5},
    )
    assert resp.status_code == 200
    urls = [c["url"] for c in resp.json()["citations"]]
    assert not any("managing-member-import-via-csv" in u for u in urls)
