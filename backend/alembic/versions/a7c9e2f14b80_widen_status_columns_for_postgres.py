"""widen phone portability_status and upi merchant_verification columns for PostgreSQL

Revision ID: a7c9e2f14b80
Revises: e01b3ac3a3b0
Create Date: 2026-12-28 11:45:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a7c9e2f14b80"
down_revision: Union[str, None] = "e01b3ac3a3b0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("phone_records") as batch_op:
        batch_op.alter_column(
            "portability_status",
            existing_type=sa.String(length=50),
            type_=sa.String(length=255),
            existing_nullable=True,
        )
    with op.batch_alter_table("upi_records") as batch_op:
        batch_op.alter_column(
            "merchant_verification",
            existing_type=sa.String(length=50),
            type_=sa.String(length=255),
            existing_nullable=False,
        )


def downgrade() -> None:
    with op.batch_alter_table("upi_records") as batch_op:
        batch_op.alter_column(
            "merchant_verification",
            existing_type=sa.String(length=255),
            type_=sa.String(length=50),
            existing_nullable=False,
        )
    with op.batch_alter_table("phone_records") as batch_op:
        batch_op.alter_column(
            "portability_status",
            existing_type=sa.String(length=255),
            type_=sa.String(length=50),
            existing_nullable=True,
        )
