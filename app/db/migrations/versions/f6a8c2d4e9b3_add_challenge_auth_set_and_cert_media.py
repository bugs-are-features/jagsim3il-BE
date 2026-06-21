"""add challenge auth_set and cert media columns

Revision ID: f6a8c2d4e9b3
Revises: e5f7a9b1c3d2
Create Date: 2026-06-21

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "f6a8c2d4e9b3"
down_revision: Union[str, None] = "e5f7a9b1c3d2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "chal_auth_set",
        sa.Column("auth_set_id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("chal_id", sa.String(length=36), nullable=False),
        sa.Column("auth_tp", sa.Integer(), nullable=False),
        sa.Column("required", sa.String(length=1), nullable=False, server_default="N"),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["chal_id"],
            ["chal.chal_id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("auth_set_id"),
        sa.UniqueConstraint("chal_id", "auth_tp", name="uq_chal_auth_set_chal_tp"),
    )

    # chal_promise_cert: 단일 content -> 타입별(text/image/video) 컬럼으로 개편
    op.add_column(
        "chal_promise_cert",
        sa.Column("text_content", sa.String(length=500), nullable=True),
    )
    op.add_column(
        "chal_promise_cert",
        sa.Column("text_uploaded_at", sa.DateTime(), nullable=True),
    )
    op.add_column(
        "chal_promise_cert",
        sa.Column("image_org_name", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "chal_promise_cert",
        sa.Column("image_file_name", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "chal_promise_cert",
        sa.Column("image_size", sa.Integer(), nullable=True),
    )
    op.add_column(
        "chal_promise_cert",
        sa.Column("image_uploaded_at", sa.DateTime(), nullable=True),
    )
    op.add_column(
        "chal_promise_cert",
        sa.Column("video_org_name", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "chal_promise_cert",
        sa.Column("video_file_name", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "chal_promise_cert",
        sa.Column("video_size", sa.Integer(), nullable=True),
    )
    op.add_column(
        "chal_promise_cert",
        sa.Column("video_uploaded_at", sa.DateTime(), nullable=True),
    )

    # 기존 텍스트 인증 데이터 이관 후 content 컬럼 제거
    op.execute("UPDATE chal_promise_cert SET text_content = content WHERE content IS NOT NULL")
    op.drop_column("chal_promise_cert", "content")


def downgrade() -> None:
    op.add_column(
        "chal_promise_cert",
        sa.Column("content", sa.String(length=500), nullable=True),
    )
    op.execute("UPDATE chal_promise_cert SET content = text_content WHERE text_content IS NOT NULL")

    op.drop_column("chal_promise_cert", "video_uploaded_at")
    op.drop_column("chal_promise_cert", "video_size")
    op.drop_column("chal_promise_cert", "video_file_name")
    op.drop_column("chal_promise_cert", "video_org_name")
    op.drop_column("chal_promise_cert", "image_uploaded_at")
    op.drop_column("chal_promise_cert", "image_size")
    op.drop_column("chal_promise_cert", "image_file_name")
    op.drop_column("chal_promise_cert", "image_org_name")
    op.drop_column("chal_promise_cert", "text_uploaded_at")
    op.drop_column("chal_promise_cert", "text_content")

    op.drop_table("chal_auth_set")
