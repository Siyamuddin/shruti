"""Prevent SQLite from reusing deleted listening queue IDs."""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    # Rebuild with the existing IDs and constraints. Copying the rows seeds sqlite_sequence.
    with op.batch_alter_table(
        "queue", recreate="always", table_kwargs={"sqlite_autoincrement": True}
    ):
        pass


def downgrade():
    with op.batch_alter_table("queue", recreate="always"):
        pass
