from alembic import op
from app.db import groups
revision="002"
down_revision="001"
def upgrade():groups.create(op.get_bind(),checkfirst=True)
def downgrade():groups.drop(op.get_bind(),checkfirst=True)
