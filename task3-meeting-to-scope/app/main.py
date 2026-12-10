from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes import router
from app.core.database import SessionLocal, init_db
from app.models.db_models import Meeting
from app.transcript.samples import SYNTHETIC_TRANSCRIPTS


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        if db.query(Meeting).count() == 0:
            parent_id = None
            for item in SYNTHETIC_TRANSCRIPTS:
                m = Meeting(
                    title=item["title"],
                    client_name=item["client_name"],
                    meeting_type=item["meeting_type"],
                    parent_meeting_id=parent_id if item["meeting_type"] == "follow_up" else None,
                    transcript_text=item["transcript_text"],
                    is_synthetic=True,
                    workflow_status="uploaded",
                )
                db.add(m)
                db.flush()
                if item["key"] == "initial_discovery":
                    parent_id = m.id
            db.commit()
    finally:
        db.close()
    yield


app = FastAPI(
    title="AI Tech Consultant — Task 3: Meeting to Scope of Work API",
    version="1.0.0",
    description="Multi-agent transcript analysis, Task 1 feasibility checks, SOW, deterministic estimation, proposal, and follow-up scope change detection.",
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
