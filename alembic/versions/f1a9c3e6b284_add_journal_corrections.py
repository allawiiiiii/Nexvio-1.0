"""Link correcting journal entries to the entry they reverse

Revision ID: f1a9c3e6b284
Revises: e4c8a6d2f157
Create Date: 2026-11-03 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f1a9c3e6b284'
down_revision: Union[str, Sequence[str], None] = 'e4c8a6d2f157'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'journal_entries',
        sa.Column('corrects_id', sa.Integer(), sa.ForeignKey('journal_entries.id'), nullable=True),
    )


def downgrade() -> None:
    op.drop_column('journal_entries', 'corrects_id')
