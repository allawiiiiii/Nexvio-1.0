"""Add document type for receipts

Revision ID: f3c9a1e7b520
Revises: e8b2f4d6a311
Create Date: 2026-11-01 22:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f3c9a1e7b520'
down_revision: Union[str, Sequence[str], None] = 'e8b2f4d6a311'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        'invoices',
        sa.Column('doc_type', sa.String(), nullable=False, server_default='invoice'),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('invoices', 'doc_type')
