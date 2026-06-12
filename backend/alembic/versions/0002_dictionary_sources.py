"""dictionary source metadata

Revision ID: 0002_dictionary_sources
Revises: 0001_initial
Create Date: 2026-06-11
"""

from alembic import op
import sqlalchemy as sa

revision = "0002_dictionary_sources"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("branches", sa.Column("external_id", sa.String(255), nullable=True))
    op.add_column("branches", sa.Column("source", sa.String(64), nullable=False, server_default="manual"))
    op.add_column("branches", sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True))
    op.create_unique_constraint("uq_branches_external_id", "branches", ["external_id"])

    op.add_column("certificate_types", sa.Column("external_id", sa.String(255), nullable=True))
    op.add_column("certificate_types", sa.Column("source", sa.String(64), nullable=False, server_default="manual"))
    op.add_column("certificate_types", sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True))
    op.create_unique_constraint("uq_certificate_types_external_id", "certificate_types", ["external_id"])


def downgrade() -> None:
    op.drop_constraint("uq_certificate_types_external_id", "certificate_types", type_="unique")
    op.drop_column("certificate_types", "last_synced_at")
    op.drop_column("certificate_types", "source")
    op.drop_column("certificate_types", "external_id")
    op.drop_constraint("uq_branches_external_id", "branches", type_="unique")
    op.drop_column("branches", "last_synced_at")
    op.drop_column("branches", "source")
    op.drop_column("branches", "external_id")
