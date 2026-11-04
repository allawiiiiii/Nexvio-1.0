"""Add details for the annual report

Revision ID: f4d2b8e6a371
Revises: e7b1d4a9c260
Create Date: 2026-11-04 17:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f4d2b8e6a371'
down_revision: Union[str, Sequence[str], None] = 'e7b1d4a9c260'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'annual_reports',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('year', sa.Integer(), nullable=False),
        sa.Column('business', sa.Text(), nullable=True),
        sa.Column('events', sa.Text(), nullable=True),
        sa.Column('other_notes', sa.Text(), nullable=True),
        sa.Column('employees', sa.Float(), nullable=True),
        sa.Column('previous_employees', sa.Float(), nullable=True),
        sa.Column('dividend', sa.Float(), nullable=False, server_default='0'),
        sa.UniqueConstraint('user_id', 'year', name='uq_annual_reports_user_year'),
    )


def downgrade() -> None:
    op.drop_table('annual_reports')
