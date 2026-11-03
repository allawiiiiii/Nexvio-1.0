"""Add vehicle register and VAT scheme on invoices

Revision ID: b5e2d8f4a731
Revises: a3d7e1c9f462
Create Date: 2026-11-03 20:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b5e2d8f4a731'
down_revision: Union[str, Sequence[str], None] = 'a3d7e1c9f462'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'invoices',
        sa.Column('vat_scheme', sa.String(), nullable=False, server_default='normal'),
    )

    op.create_table(
        'vehicles',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('reg_number', sa.String(), nullable=False),
        sa.Column('make_model', sa.String(), nullable=False),
        sa.Column('vin', sa.String(), nullable=True),
        sa.Column('purchase_type', sa.String(), nullable=False),
        sa.Column('seller_name', sa.String(), nullable=False),
        sa.Column('purchase_date', sa.String(), nullable=False),
        sa.Column('purchase_price', sa.Float(), nullable=False),
        sa.Column('purchase_vat', sa.Float(), nullable=True),
        sa.Column('import_base', sa.Float(), nullable=True),
        sa.Column('status', sa.String(), nullable=False, server_default='in_stock'),
        sa.Column('sale_date', sa.String(), nullable=True),
        sa.Column('sale_price', sa.Float(), nullable=True),
        sa.Column('purchase_invoice_id', sa.Integer(), sa.ForeignKey('invoices.id'), nullable=True),
        sa.Column('sales_invoice_id', sa.Integer(), sa.ForeignKey('invoices.id'), nullable=True),
    )
    op.create_index('ix_vehicles_user_id', 'vehicles', ['user_id'])


def downgrade() -> None:
    op.drop_index('ix_vehicles_user_id', table_name='vehicles')
    op.drop_table('vehicles')
    op.drop_column('invoices', 'vat_scheme')
