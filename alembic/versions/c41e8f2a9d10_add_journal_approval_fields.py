"""Add journal approval fields

Revision ID: c41e8f2a9d10
Revises: b73a1f27ebcc
Create Date: 2026-10-31 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c41e8f2a9d10'
down_revision: Union[str, Sequence[str], None] = 'b73a1f27ebcc'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('journal_entries', sa.Column('verification_number', sa.Integer(), nullable=True))
    op.add_column(
        'journal_entries',
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.add_column('journal_entries', sa.Column('approved_at', sa.DateTime(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('journal_entries', 'approved_at')
    op.drop_column('journal_entries', 'created_at')
    op.drop_column('journal_entries', 'verification_number')
