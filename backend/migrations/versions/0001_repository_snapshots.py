"""Create RepoMind repository snapshots."""

import sqlalchemy as sa
from alembic import op

revision = "0001_repo_snapshots"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("repomind_snapshots",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("full_name", sa.String(length=255), nullable=False),
        sa.Column("repo_url", sa.String(length=500), nullable=False),
        sa.Column("metadata_json", sa.Text(), nullable=False),
        sa.Column("files_json", sa.Text(), nullable=False),
        sa.Column("embeddings_json", sa.Text(), server_default="[]", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_repomind_snapshots_full_name", "repomind_snapshots", ["full_name"])


def downgrade() -> None:
    op.drop_index("ix_repomind_snapshots_full_name", table_name="repomind_snapshots")
    op.drop_table("repomind_snapshots")

