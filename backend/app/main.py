"""
CivicAI backend entrypoint.

Modular monolith - no microservices. Run with:
    uvicorn app.main:app --reload --port 8000
"""
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.config import get_settings
from app.core.database import Base, engine, SessionLocal
from app.utils.error_handlers import register_error_handlers
from app.workers.scheduler import start_scheduler, stop_scheduler
from app.services.settings_service import ensure_default_settings, get_setting_float
from app.services.storage_service import uploads_path

# Routers
from app.api import auth, ai, uploads, complaints, assignments, resolutions, escalations, notifications, dashboard, analytics, settings as settings_router, audit, admin

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("civicai")

settings = get_settings()

app = FastAPI(
    title="CivicAI API",
    description="AI-Based Civic Issue Detection, Prioritization and Resolution System",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_error_handlers(app)

# Ensure tables exist (for SQLite/demo use; use Alembic migrations for PostgreSQL production)
Base.metadata.create_all(bind=engine)


def _add_missing_columns():
    """Light migration for existing SQLite/PostgreSQL databases: add complaints.ward_id if absent."""
    from sqlalchemy import inspect, text
    try:
        cols = {c["name"] for c in inspect(engine).get_columns("complaints")}
        if "ward_id" not in cols:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE complaints ADD COLUMN ward_id INTEGER REFERENCES wards(id)"))
            logger.info("Added complaints.ward_id column.")
        for name, ddl in (("breach_risk", "FLOAT"), ("breach_risk_method", "VARCHAR(40)")):
            if name not in cols:
                with engine.begin() as conn:
                    conn.execute(text(f"ALTER TABLE complaints ADD COLUMN {name} {ddl}"))
                logger.info("Added complaints.%s column.", name)
        res_cols = {c["name"] for c in inspect(engine).get_columns("resolutions")}
        for name, ddl in (("evidence_hash", "VARCHAR(16)"), ("evidence_check", "VARCHAR(30)")):
            if name not in res_cols:
                with engine.begin() as conn:
                    conn.execute(text(f"ALTER TABLE resolutions ADD COLUMN {name} {ddl}"))
                logger.info("Added resolutions.%s column.", name)
    except Exception as exc:  # never block startup
        logger.warning("Column migration skipped: %s", exc)


_add_missing_columns()

# Serve locally-stored uploaded images
uploads_dir = uploads_path()
uploads_dir.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(uploads_dir)), name="uploads")

app.include_router(auth.router)
app.include_router(ai.router)
app.include_router(uploads.router)
app.include_router(complaints.router)
app.include_router(assignments.router)
app.include_router(resolutions.router)
app.include_router(escalations.router)
app.include_router(notifications.router)
app.include_router(dashboard.router)
app.include_router(analytics.router)
app.include_router(settings_router.router)
app.include_router(audit.router)
app.include_router(admin.router)


@app.on_event("startup")
def on_startup():
    if settings.JWT_SECRET == "change_this_super_secret_key_in_production":
        logger.warning("JWT_SECRET is the public default. Set your own in backend/.env before any real use.")
    interval = settings.SCHEDULER_INTERVAL_MINUTES
    db = SessionLocal()
    try:
        ensure_default_settings(db)
        interval = get_setting_float(db, "SCHEDULER_INTERVAL_MINUTES")
        try:
            from app.services.sla_risk_service import train
            from app.services.sla_risk_service import rescore_open
            train(db)  # learn the SLA-breach risk model from existing history
            rescore_open(db, only_missing=True)
        except Exception as exc:
            logger.warning("SLA risk model not trained at startup: %s", exc)
    finally:
        db.close()
    start_scheduler(interval)
    logger.info("CivicAI backend started. AI_MODE=%s, STORAGE_PROVIDER=%s", settings.AI_MODE, settings.STORAGE_PROVIDER)


@app.on_event("shutdown")
def on_shutdown():
    stop_scheduler()


@app.get("/")
def root():
    return {
        "success": True,
        "message": "CivicAI API is running",
        "aiMode": settings.AI_MODE,
        "docs": "/docs",
    }


@app.get("/health")
def health():
    return {"success": True, "status": "healthy"}
