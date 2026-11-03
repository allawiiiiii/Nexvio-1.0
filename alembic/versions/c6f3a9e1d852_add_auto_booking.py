"""Add automatic booking of safe documents

Revision ID: c6f3a9e1d852
Revises: b5e2d8f4a731
Create Date: 2026-11-03 21:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c6f3a9e1d852'
down_revision: Union[str, Sequence[str], None] = 'b5e2d8f4a731'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'users',
        sa.Column('auto_book', sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        'journal_entries',
        sa.Column('auto_booked', sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    op.drop_column('journal_entries', 'auto_booked')
    op.drop_column('users', 'auto_book')
