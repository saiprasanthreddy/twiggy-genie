from alembic import op
from app.db import meta

revision = "001"
down_revision = None


def upgrade():
    meta.create_all(op.get_bind(),tables=[t for t in meta.sorted_tables if t.name!="group_carts"])


def downgrade():
    meta.drop_all(op.get_bind())
