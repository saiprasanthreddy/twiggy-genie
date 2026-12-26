"""Add idempotent cart mutation receipts without changing existing carts."""

from alembic import op
import sqlalchemy as sa

revision = "003"
down_revision = "002"


def upgrade():
    # Revision 001 builds from current metadata on brand-new installations.
    inspector = sa.inspect(op.get_bind())
    if inspector.has_table("cart_receipts"):
        cols = {col["name"] for col in inspector.get_columns("cart_receipts")}
        if not {
            "owner",
            "operation_id",
            "payload",
            "lines",
            "before_revision",
            "after_revision",
        } <= cols or inspector.get_pk_constraint("cart_receipts")["constrained_columns"] != [
            "owner",
            "operation_id",
        ]:
            raise RuntimeError("Unexpected cart receipt schema")
        return
    op.create_table(
        "cart_receipts",
        sa.Column("owner", sa.String(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("operation_id", sa.String(128), primary_key=True),
        sa.Column("payload", sa.String(64), nullable=False),
        sa.Column("before_revision", sa.Integer(), nullable=False),
        sa.Column("after_revision", sa.Integer(), nullable=False),
        sa.Column("lines", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
    )


def downgrade():
    op.drop_table("cart_receipts")
