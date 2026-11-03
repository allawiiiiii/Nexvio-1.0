"""Add plans and monthly AI usage

Revision ID: e4c8a6d2f157
Revises: d2b7f5c3a946
Create Date: 2026-11-03 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e4c8a6d2f157'
down_revision: Union[str, Sequence[str], None] = 'd2b7f5c3a946'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'users',
        sa.Column('plan', sa.String(), nullable=False, server_default='free'),
    )

    op.create_table(
        'ai_usage',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('month', sa.String(), nullable=False),
        sa.Column('tokens', sa.Integer(), nullable=False, server_default='0'),
        sa.UniqueConstraint('user_id', 'month', name='uq_ai_usage_user_month'),
    )


def downgrade() -> None:
    op.drop_table('ai_usage')
    op.drop_column('users', 'plan')
