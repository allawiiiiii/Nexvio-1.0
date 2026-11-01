"""Fortnox connection, document sources and stored files

Revision ID: c9f6e4a2b835
Revises: b8e5d3f1a724
Create Date: 2026-11-02 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c9f6e4a2b835'
down_revision: Union[str, Sequence[str], None] = 'b8e5d3f1a724'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('invoices', sa.Column('file_path', sa.String(), nullable=True))
    op.add_column(
        'invoices',
        sa.Column('source', sa.String(), nullable=False, server_default='nexvio'),
    )
    op.add_column('invoices', sa.Column('external_id', sa.String(), nullable=True))
    op.create_index(op.f('ix_invoices_external_id'), 'invoices', ['external_id'])

    op.add_column('customers', sa.Column('external_id', sa.String(), nullable=True))

    op.add_column('journal_entries', sa.Column('file_path', sa.String(), nullable=True))

    op.create_table(
        'fortnox_connections',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('access_token', sa.Text(), nullable=False),
        sa.Column('refresh_token', sa.Text(), nullable=False),
        sa.Column('expires_at', sa.DateTime(), nullable=False),
        sa.Column('scope', sa.String(), nullable=True),
        sa.Column('company_name', sa.String(), nullable=True),
        sa.Column('connected_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('import_status', sa.String(), nullable=False, server_default='idle'),
        sa.Column('import_step', sa.String(), nullable=True),
        sa.Column('import_result', sa.Text(), nullable=True),
        sa.Column('import_error', sa.Text(), nullable=True),
        sa.Column('last_import_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id'),
    )
    op.create_index(op.f('ix_fortnox_connections_id'), 'fortnox_connections', ['id'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_fortnox_connections_id'), table_name='fortnox_connections')
    op.drop_table('fortnox_connections')
    op.drop_column('journal_entries', 'file_path')
    op.drop_column('customers', 'external_id')
    op.drop_index(op.f('ix_invoices_external_id'), table_name='invoices')
    op.drop_column('invoices', 'external_id')
    op.drop_column('invoices', 'source')
    op.drop_column('invoices', 'file_path')
