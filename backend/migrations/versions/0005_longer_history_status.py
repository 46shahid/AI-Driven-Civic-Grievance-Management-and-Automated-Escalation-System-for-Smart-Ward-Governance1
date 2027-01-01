"""Room for ACKNOWLEDGEMENT_DEADLINE_EXCEEDED in the history. PostgreSQL refused it, which stopped those escalations halfway."""
from alembic import op
import sqlalchemy as sa

revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('status_history', schema=None) as batch_op:
        batch_op.alter_column('status', existing_type=sa.String(length=30), type_=sa.String(length=80), existing_nullable=False)


def downgrade() -> None:
    op.execute("UPDATE status_history SET status = substr(status, 1, 30)")
    with op.batch_alter_table('status_history', schema=None) as batch_op:
        batch_op.alter_column('status', existing_type=sa.String(length=80), type_=sa.String(length=30), existing_nullable=False)
