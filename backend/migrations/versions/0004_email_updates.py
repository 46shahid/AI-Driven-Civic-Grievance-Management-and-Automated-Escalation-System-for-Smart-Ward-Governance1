"""Confirmed email addresses, the choice to get updates, and a queue for them."""
from alembic import op
import sqlalchemy as sa

revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('queued_emails',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('complaint_id', sa.Integer(), nullable=False),
    sa.Column('event', sa.String(length=30), nullable=False),
    sa.Column('state', sa.String(length=10), nullable=False),
    sa.Column('attempts', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.Column('next_try_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['complaint_id'], ['complaints.id'], ),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('queued_emails', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_queued_emails_complaint_id'), ['complaint_id'], unique=False)
        batch_op.create_index('ix_queued_emails_state_next_try_at', ['state', 'next_try_at'], unique=False)

    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.add_column(sa.Column('email_confirmed_at', sa.DateTime(), nullable=True))
        batch_op.add_column(sa.Column('email_updates', sa.Boolean(), server_default=sa.true(), nullable=False))


def downgrade() -> None:
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.drop_column('email_updates')
        batch_op.drop_column('email_confirmed_at')

    with op.batch_alter_table('queued_emails', schema=None) as batch_op:
        batch_op.drop_index('ix_queued_emails_state_next_try_at')
        batch_op.drop_index(batch_op.f('ix_queued_emails_complaint_id'))

    op.drop_table('queued_emails')
