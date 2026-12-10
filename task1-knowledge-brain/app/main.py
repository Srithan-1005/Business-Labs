import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes import router
from app.core.config import get_settings
from app.core.database import SessionLocal, init_db
from app.ingestion.sitemap import run_sitemap_ingestion, seed_sample_knowledge_base


async def _daily_refresh_loop():
    settings = get_settings()
    while settings.DAILY_REFRESH_ENABLED:
        await asyncio.sleep(86400)  # 24 hours
        db = SessionLocal()
        try:
            await run_sitemap_ingestion(db=db, run_type="scheduled_daily")
        except Exception:
            pass
        finally:
            db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    # Seed sample articles on first boot if DB is empty so Tasks 2 & 3 work immediately
    db = SessionLocal()
    try:
        from app.models.db_models import Article
        if db.query(Article).count() == 0:
            seed_sample_knowledge_base(db)
    finally:
        db.close()

    task = asyncio.create_task(_daily_refresh_loop())
    yield
    task.cancel()


app = FastAPI(
    title="AI Tech Consultant — Task 1: Knowledge Brain API",
    version="1.0.0",
    description="Polite sitemap ingestion, multimodal parsing, hybrid RAG, and human escalation API.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
