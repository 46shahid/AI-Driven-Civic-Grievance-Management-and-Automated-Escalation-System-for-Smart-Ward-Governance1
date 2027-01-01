import os
import sys
import pytest
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

# SQLite by default. TEST_DATABASE_URL runs the same tests on an empty PostgreSQL database.
postgres = os.environ.get("TEST_DATABASE_URL")
os.environ["USE_SQLITE"] = "false" if postgres else "true"
os.environ["DATABASE_URL"] = postgres or "unused"
os.environ["JWT_SECRET"] = "only-for-tests-" + "0123456789abcdef" * 2
os.environ["REQUESTS_PER_HOUR_PER_ADDRESS"] = "0"  # every test registers from one address
for name in ("SMTP_HOST", "SMTP_FROM"):
    os.environ[name] = ""
db_path = BACKEND_DIR / f"test_civicai_{os.getpid()}.db"  # one per process, so test files can run side by side
os.environ["SQLITE_PATH"] = str(db_path)
os.environ["AI_MODE"] = "demo"

if db_path.exists():
    db_path.unlink()

from fastapi.testclient import TestClient  # noqa: E402
from app.core.database import engine  # noqa: E402
from app.main import app  # noqa: E402  (import creates the tables by running the migrations)

from app.core.security import pwd_context  # noqa: E402

pwd_context.update(bcrypt__rounds=4)  # same code, quicker hashes


@pytest.fixture(scope="session", autouse=True)
def setup_db():
    yield
    engine.dispose()
    if db_path.exists():
        db_path.unlink()


@pytest.fixture()
def client():
    return TestClient(app)


