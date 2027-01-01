"""Alembic environment. Uses the app's own database settings, so there is no second place to configure them."""
from alembic import context

import app.models  # noqa: F401  registers every table
from app.core.database import Base, engine


def run(connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata, render_as_batch=True, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    raise SystemExit("Offline SQL output is not supported: the first migration looks at the existing database.")

shared = context.config.attributes.get("connection")
if shared is not None:
    run(shared)
else:
    with engine.begin() as connection:
        run(connection)
