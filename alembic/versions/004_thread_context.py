"""Persist thread heads and ordered result snapshots."""

from alembic import op
from app.db import conversations, snapshots

revision = "004"
down_revision = "003"


def upgrade():
    for table in (snapshots, conversations):
        table.create(op.get_bind(), checkfirst=True)


def downgrade():
    for table in (conversations, snapshots):
        table.drop(op.get_bind(), checkfirst=True)
