"""Standalone journal entries, accounts and opening balances

Revision ID: b8e5d3f1a724
Revises: a7d4c2e8f913
Create Date: 2026-11-02 14:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b8e5d3f1a724'
down_revision: Union[str, Sequence[str], None] = 'a7d4c2e8f913'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Verifikationer får en egen ägare; befintliga ärver den från sitt underlag
    op.add_column('journal_entries', sa.Column('user_id', sa.Integer(), nullable=True))
    op.execute(
        "UPDATE journal_entries SET user_id = invoices.user_id "
        "FROM invoices WHERE invoices.id = journal_entries.invoice_id"
    )
    op.alter_column('journal_entries', 'user_id', nullable=False)
    op.create_foreign_key(
        'fk_journal_entries_user_id', 'journal_entries', 'users', ['user_id'], ['id']
    )
    op.create_index(op.f('ix_journal_entries_user_id'), 'journal_entries', ['user_id'])

    op.alter_column('journal_entries', 'invoice_id', nullable=True)

    op.add_column('journal_entries', sa.Column('entry_date', sa.String(), nullable=True))
    op.add_column('journal_entries', sa.Column('text', sa.String(), nullable=True))
    op.add_column(
        'journal_entries',
        sa.Column('series', sa.String(), nullable=False, server_default='A'),
    )
    op.add_column(
        'journal_entries',
        sa.Column('source', sa.String(), nullable=False, server_default='nexvio'),
    )
    op.add_column('journal_entries', sa.Column('external_id', sa.String(), nullable=True))
    op.create_index(op.f('ix_journal_entries_external_id'), 'journal_entries', ['external_id'])

    op.create_table(
        'accounts',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('number', sa.String(), nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'number', name='uq_accounts_user_number'),
    )
    op.create_index(op.f('ix_accounts_id'), 'accounts', ['id'], unique=False)

    op.create_table(
        'opening_balances',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('year_start', sa.String(), nullable=False),
        sa.Column('year_end', sa.String(), nullable=False),
        sa.Column('account', sa.String(), nullable=False),
        sa.Column('amount', sa.Float(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint(
            'user_id', 'year_start', 'account', name='uq_opening_balances_user_year_account'
        ),
    )
    op.create_index(op.f('ix_opening_balances_id'), 'opening_balances', ['id'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_opening_balances_id'), table_name='opening_balances')
    op.drop_table('opening_balances')
    op.drop_index(op.f('ix_accounts_id'), table_name='accounts')
    op.drop_table('accounts')

    # Importerade verifikationer utan underlag kan inte finnas i det gamla schemat
    op.execute(
        "DELETE FROM journal_lines WHERE journal_entry_id IN "
        "(SELECT id FROM journal_entries WHERE invoice_id IS NULL)"
    )
    op.execute("DELETE FROM journal_entries WHERE invoice_id IS NULL")

    op.drop_index(op.f('ix_journal_entries_external_id'), table_name='journal_entries')
    op.drop_column('journal_entries', 'external_id')
    op.drop_column('journal_entries', 'source')
    op.drop_column('journal_entries', 'series')
    op.drop_column('journal_entries', 'text')
    op.drop_column('journal_entries', 'entry_date')
    op.alter_column('journal_entries', 'invoice_id', nullable=False)
    op.drop_index(op.f('ix_journal_entries_user_id'), table_name='journal_entries')
    op.drop_constraint('fk_journal_entries_user_id', 'journal_entries', type_='foreignkey')
    op.drop_column('journal_entries', 'user_id')
