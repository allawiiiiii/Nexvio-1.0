"""Make statement file hash unique per user

Revision ID: d5a7b3c1e902
Revises: c41e8f2a9d10
Create Date: 2026-11-01 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'd5a7b3c1e902'
down_revision: Union[str, Sequence[str], None] = 'c41e8f2a9d10'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.drop_constraint('statements_file_hash_key', 'statements', type_='unique')
    op.create_unique_constraint(
        'uq_statements_user_file_hash',
        'statements',
        ['user_id', 'file_hash'],
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint('uq_statements_user_file_hash', 'statements', type_='unique')
    op.create_unique_constraint('statements_file_hash_key', 'statements', ['file_hash'])
