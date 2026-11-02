"""Document processing fields for batch upload

Revision ID: d2b7f5c3a946
Revises: c9f6e4a2b835
Create Date: 2026-11-02 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd2b7f5c3a946'
down_revision: Union[str, Sequence[str], None] = 'c9f6e4a2b835'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('invoices', sa.Column('file_hash', sa.String(), nullable=True))
    op.create_index(op.f('ix_invoices_file_hash'), 'invoices', ['file_hash'])
    op.add_column(
        'invoices',
        sa.Column('currency', sa.String(), nullable=False, server_default='SEK'),
    )
    op.add_column('invoices', sa.Column('processing_error', sa.String(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('invoices', 'processing_error')
    op.drop_column('invoices', 'currency')
    op.drop_index(op.f('ix_invoices_file_hash'), table_name='invoices')
    op.drop_column('invoices', 'file_hash')
