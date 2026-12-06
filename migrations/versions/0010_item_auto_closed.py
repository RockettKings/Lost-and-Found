"""Mark posts that were closed automatically after 60 days (Req 46).

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-05

"""
import sqlalchemy as sa
from alembic import op


revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade():
    # Plain ADD COLUMN, not batch mode: batch mode rebuilds items, which SQLite refuses
    # while claims and reports rows reference it through foreign keys.
    op.add_column("items", sa.Column(
        "auto_closed", sa.Boolean(), nullable=False, server_default=sa.text("0"),
    ))


def downgrade():
    op.drop_column("items", "auto_closed")
