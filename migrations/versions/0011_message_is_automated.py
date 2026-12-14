# ============================================================================
# Prologue
# Name:          migrations/versions/0011_message_is_automated.py
# Description:   Req 48: database migration that adds messages.is_automated,
#                which marks the messages the app sends on its own.
# Inputs:        Run by Alembic (flask db upgrade / downgrade) after revision
#                0010.
# Outputs:       upgrade(): adds the column, default false, so existing
#                messages stay as user messages. downgrade(): drops it.
# Errors/notes:  None expected; existing rows keep working through the server
#                default.
# Collaborators: None
# Author:        Jaycob Campos
# Created:       2026-12-06
# Revised:       None
# ============================================================================
"""Mark messages the app sends automatically (Req 48).

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-06

"""
import sqlalchemy as sa
from alembic import op


revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade():
    # Plain ADD COLUMN, not batch mode, for the same reason as 0010: existing
    # messages keep their rows and every one of them is a person's message.
    op.add_column("messages", sa.Column(
        "is_automated", sa.Boolean(), nullable=False, server_default=sa.text("0"),
    ))


def downgrade():
    op.drop_column("messages", "is_automated")
