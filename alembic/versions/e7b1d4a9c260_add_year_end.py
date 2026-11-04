"""Add fixed assets and year-end entries

Revision ID: e7b1d4a9c260
Revises: d8a4c2f6e193
Create Date: 2026-11-04 15:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e7b1d4a9c260'
down_revision: Union[str, Sequence[str], None] = 'd8a4c2f6e193'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('journal_entries', sa.Column('closing_year', sa.Integer(), nullable=True))
    op.add_column('journal_entries', sa.Column('closing_step', sa.String(), nullable=True))

    op.create_table(
        'fixed_assets',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('acquired_on', sa.String(), nullable=False),
        sa.Column('cost', sa.Float(), nullable=False),
        sa.Column('useful_years', sa.Integer(), nullable=False, server_default='5'),
    )
    op.create_index('ix_fixed_assets_user_id', 'fixed_assets', ['user_id'])


def downgrade() -> None:
    op.drop_index('ix_fixed_assets_user_id', table_name='fixed_assets')
    op.drop_table('fixed_assets')
    op.drop_column('journal_entries', 'closing_step')
    op.drop_column('journal_entries', 'closing_year')
