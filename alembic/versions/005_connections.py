"""Scoped, individually revocable remote credentials."""

from alembic import op
from app.db import connections

revision = "005"
down_revision = "004"


def upgrade():
    connections.create(op.get_bind(), checkfirst=True)


def downgrade():
    connections.drop(op.get_bind(), checkfirst=True)
