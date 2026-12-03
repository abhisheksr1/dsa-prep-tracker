"""Add a finish window and revision checkpoints to company plans."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_plan_schedule"
down_revision: str | None = "0002_enable_rls"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("companies", sa.Column("plan_started_on", sa.Date(), nullable=True))
    op.add_column("companies", sa.Column("plan_duration_days", sa.Integer(), nullable=True))
    op.add_column(
        "companies",
        sa.Column("revision_count", sa.Integer(), nullable=False, server_default="2"),
    )
    op.add_column(
        "roadmap_items",
        sa.Column("checkpoints_done", sa.Integer(), nullable=False, server_default="0"),
    )


def downgrade() -> None:
    op.drop_column("roadmap_items", "checkpoints_done")
    op.drop_column("companies", "revision_count")
    op.drop_column("companies", "plan_duration_days")
    op.drop_column("companies", "plan_started_on")
