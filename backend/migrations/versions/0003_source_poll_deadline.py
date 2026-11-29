"""Persist publisher polling/backoff deadlines across restart."""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("sources", sa.Column("next_poll_at", sa.DateTime(), nullable=True))


def downgrade():
    op.drop_column("sources", "next_poll_at")
