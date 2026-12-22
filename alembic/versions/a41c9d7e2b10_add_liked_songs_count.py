"""add liked songs count to users

Revision ID: a41c9d7e2b10
Revises: 298ada6f810a
Create Date: 2026-12-22 10:40:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a41c9d7e2b10'
down_revision: Union[str, Sequence[str], None] = '298ada6f810a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table('users') as batch_op:
        batch_op.add_column(
            sa.Column('liked_songs_count', sa.Integer(), nullable=False, server_default='30')
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('users') as batch_op:
        batch_op.drop_column('liked_songs_count')
