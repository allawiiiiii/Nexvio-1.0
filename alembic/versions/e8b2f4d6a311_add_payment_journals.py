"""Add payment journals

Revision ID: e8b2f4d6a311
Revises: d5a7b3c1e902
Create Date: 2026-11-01 20:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e8b2f4d6a311'
down_revision: Union[str, Sequence[str], None] = 'd5a7b3c1e902'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        'journal_entries',
        sa.Column('kind', sa.String(), nullable=False, server_default='purchase'),
    )
    op.add_column('journal_entries', sa.Column('transaction_id', sa.Integer(), nullable=True))
    op.create_foreign_key(
        'fk_journal_entries_transaction_id',
        'journal_entries',
        'transactions',
        ['transaction_id'],
        ['id'],
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint('fk_journal_entries_transaction_id', 'journal_entries', type_='foreignkey')
    op.drop_column('journal_entries', 'transaction_id')
    op.drop_column('journal_entries', 'kind')
