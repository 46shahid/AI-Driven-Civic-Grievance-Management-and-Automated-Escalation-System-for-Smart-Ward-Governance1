"""Bring the database to the current schema. Runs at startup; the same steps as `alembic upgrade head`."""
import logging
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import text

logger = logging.getLogger("civicai")
MIGRATIONS = Path(__file__).resolve().parents[2] / "migrations"


def config() -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS).replace("%", "%%"))
    return cfg


def upgrade_database(engine) -> None:
    """A failure stops startup: running on a half-updated database is worse than not running."""
    cfg = config()
    with engine.begin() as connection:
        if connection.dialect.name == "postgresql":  # several workers may start together
            connection.execute(text("SELECT pg_advisory_xact_lock(7203114)"))
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "head")
