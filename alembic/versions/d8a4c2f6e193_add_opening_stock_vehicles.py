"""Allow vehicles already in stock at the switch to Nexvio

Revision ID: d8a4c2f6e193
Revises: c6f3a9e1d852
Create Date: 2026-11-04 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd8a4c2f6e193'
down_revision: Union[str, Sequence[str], None] = 'c6f3a9e1d852'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'vehicles',
        sa.Column('opening_stock', sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column('vehicles', sa.Column('file_path', sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column('vehicles', 'file_path')
    op.drop_column('vehicles', 'opening_stock')
