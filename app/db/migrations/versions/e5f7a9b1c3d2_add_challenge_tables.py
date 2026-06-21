"""add challenge tables

Revision ID: e5f7a9b1c3d2
Revises: d4e6f8a0b2c1
Create Date: 2026-06-20

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "e5f7a9b1c3d2"
down_revision: Union[str, None] = "d4e6f8a0b2c1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "chal",
        sa.Column("chal_id", sa.String(length=36), nullable=False),
        sa.Column("owner_user_id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=20), nullable=False),
        sa.Column("desc", sa.String(length=255), nullable=False),
        sa.Column("penalty_desc", sa.String(length=255), nullable=True),
        sa.Column("start_dt", sa.String(length=6), nullable=True),
        sa.Column("start_tm", sa.String(length=4), nullable=True),
        sa.Column("end_dt", sa.String(length=6), nullable=True),
        sa.Column("end_tm", sa.String(length=4), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("chal_id"),
    )
    op.create_table(
        "chal_join_info",
        sa.Column("chal_id", sa.String(length=36), nullable=False),
        sa.Column("join_cd", sa.String(length=4), nullable=False),
        sa.Column("auth_yn", sa.String(length=1), nullable=False, server_default="N"),
        sa.Column("auth_cd", sa.String(length=4), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("chal_id"),
    )
    op.create_table(
        "chal_users",
        sa.Column("chal_user_id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("chal_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("chal_user_id"),
        sa.UniqueConstraint("chal_id", "user_id", name="uq_chal_users_chal_user"),
    )
    op.create_table(
        "chal_promise",
        sa.Column("promise_id", sa.String(length=36), nullable=False),
        sa.Column("chal_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("desc", sa.String(length=255), nullable=False),
        sa.Column("cert_mon", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("cert_tue", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("cert_wed", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("cert_thu", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("cert_fri", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("cert_sat", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("cert_sun", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("promise_id"),
        sa.UniqueConstraint("chal_id", "user_id", name="uq_chal_promise_chal_user"),
    )
    op.create_table(
        "chal_promise_history",
        sa.Column("history_id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("promise_id", sa.String(length=36), nullable=False),
        sa.Column("desc", sa.String(length=255), nullable=False),
        sa.Column("cert_mon", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("cert_tue", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("cert_wed", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("cert_thu", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("cert_fri", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("cert_sat", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("cert_sun", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column(
            "recorded_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("history_id"),
    )
    op.create_table(
        "chal_promise_cert",
        sa.Column("cert_id", sa.String(length=36), nullable=False),
        sa.Column("promise_id", sa.String(length=36), nullable=False),
        sa.Column("cert_date", sa.Date(), nullable=False),
        sa.Column("content", sa.String(length=500), nullable=True),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("cert_id"),
        sa.UniqueConstraint(
            "promise_id",
            "cert_date",
            name="uq_chal_promise_cert_date",
        ),
    )


def downgrade() -> None:
    op.drop_table("chal_promise_cert")
    op.drop_table("chal_promise_history")
    op.drop_table("chal_promise")
    op.drop_table("chal_users")
    op.drop_table("chal_join_info")
    op.drop_table("chal")
