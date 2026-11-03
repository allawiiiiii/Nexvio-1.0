"""Add period lock and credit notes

Revision ID: a3d7e1c9f462
Revises: f1a9c3e6b284
Create Date: 2026-11-03 19:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a3d7e1c9f462'
down_revision: Union[str, Sequence[str], None] = 'f1a9c3e6b284'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('users', sa.Column('locked_through', sa.String(), nullable=True))
    op.add_column(
        'invoices',
        sa.Column('credit_for_id', sa.Integer(), sa.ForeignKey('invoices.id'), nullable=True),
    )


def downgrade() -> None:
    op.drop_column('invoices', 'credit_for_id')
    op.drop_column('users', 'locked_through')
