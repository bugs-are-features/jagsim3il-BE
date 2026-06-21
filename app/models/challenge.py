from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.uuid_utils import generate_uuid4
from app.db.base import Base


class Chal(Base):
    __tablename__ = "chal"

    chal_id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=generate_uuid4,
    )
    owner_user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.user_id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[str] = mapped_column("desc", String(255), nullable=False)
    penalty_desc: Mapped[str | None] = mapped_column(String(255), nullable=True)
    start_dt: Mapped[str | None] = mapped_column(String(6), nullable=True)
    start_tm: Mapped[str | None] = mapped_column(String(4), nullable=True)
    end_dt: Mapped[str | None] = mapped_column(String(6), nullable=True)
    end_tm: Mapped[str | None] = mapped_column(String(4), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )

    owner: Mapped["User"] = relationship(
        back_populates="owned_challenges",
        foreign_keys=[owner_user_id],
    )
    join_info: Mapped["ChalJoinInfo | None"] = relationship(
        back_populates="challenge",
        uselist=False,
        cascade="all, delete-orphan",
    )
    auth_sets: Mapped[list["ChalAuthSet"]] = relationship(
        back_populates="challenge",
        cascade="all, delete-orphan",
        order_by="ChalAuthSet.auth_tp",
    )
    members: Mapped[list["ChalUser"]] = relationship(
        back_populates="challenge",
        cascade="all, delete-orphan",
    )
    promises: Mapped[list["ChalPromise"]] = relationship(
        back_populates="challenge",
        cascade="all, delete-orphan",
    )


class ChalJoinInfo(Base):
    __tablename__ = "chal_join_info"

    chal_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("chal.chal_id", ondelete="CASCADE"),
        primary_key=True,
    )
    join_cd: Mapped[str] = mapped_column(String(4), nullable=False)
    auth_yn: Mapped[str] = mapped_column(String(1), nullable=False, default="N")
    auth_cd: Mapped[str | None] = mapped_column(String(4), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )

    challenge: Mapped["Chal"] = relationship(back_populates="join_info")


class ChalAuthSet(Base):
    """챌린지 인증 타입 설정 (1: 텍스트, 2: 이미지, 3: 비디오)."""

    __tablename__ = "chal_auth_set"
    __table_args__ = (
        UniqueConstraint("chal_id", "auth_tp", name="uq_chal_auth_set_chal_tp"),
    )

    auth_set_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )
    chal_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("chal.chal_id", ondelete="CASCADE"),
        nullable=False,
    )
    auth_tp: Mapped[int] = mapped_column(Integer, nullable=False)
    required: Mapped[str] = mapped_column(String(1), nullable=False, default="N")
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )

    challenge: Mapped["Chal"] = relationship(back_populates="auth_sets")


class ChalUser(Base):
    __tablename__ = "chal_users"
    __table_args__ = (UniqueConstraint("chal_id", "user_id", name="uq_chal_users_chal_user"),)

    chal_user_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )
    chal_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("chal.chal_id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.user_id", ondelete="CASCADE"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )

    challenge: Mapped["Chal"] = relationship(back_populates="members")
    user: Mapped["User"] = relationship(back_populates="challenge_memberships")


class ChalPromise(Base):
    __tablename__ = "chal_promise"
    __table_args__ = (
        UniqueConstraint("chal_id", "user_id", name="uq_chal_promise_chal_user"),
    )

    promise_id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=generate_uuid4,
    )
    chal_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("chal.chal_id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.user_id", ondelete="CASCADE"),
        nullable=False,
    )
    description: Mapped[str] = mapped_column("desc", String(255), nullable=False)
    cert_mon: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    cert_tue: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    cert_wed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    cert_thu: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    cert_fri: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    cert_sat: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    cert_sun: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    challenge: Mapped["Chal"] = relationship(back_populates="promises")
    user: Mapped["User"] = relationship(back_populates="promises")
    history: Mapped[list["ChalPromiseHistory"]] = relationship(
        back_populates="promise",
        cascade="all, delete-orphan",
    )
    certs: Mapped[list["ChalPromiseCert"]] = relationship(
        back_populates="promise",
        cascade="all, delete-orphan",
    )


class ChalPromiseHistory(Base):
    __tablename__ = "chal_promise_history"

    history_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )
    promise_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("chal_promise.promise_id", ondelete="CASCADE"),
        nullable=False,
    )
    description: Mapped[str] = mapped_column("desc", String(255), nullable=False)
    cert_mon: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    cert_tue: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    cert_wed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    cert_thu: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    cert_fri: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    cert_sat: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    cert_sun: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )

    promise: Mapped["ChalPromise"] = relationship(back_populates="history")


class ChalPromiseCert(Base):
    __tablename__ = "chal_promise_cert"
    __table_args__ = (
        UniqueConstraint("promise_id", "cert_date", name="uq_chal_promise_cert_date"),
    )

    cert_id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=generate_uuid4,
    )
    promise_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("chal_promise.promise_id", ondelete="CASCADE"),
        nullable=False,
    )
    cert_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(10), nullable=False)

    # 텍스트 인증 (auth_tp=1)
    text_content: Mapped[str | None] = mapped_column(String(500), nullable=True)
    text_uploaded_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # 이미지 인증 (auth_tp=2) - org_name은 기록용, file_name은 실제 저장된 uuid4 파일명
    image_org_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    image_file_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    image_size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    image_uploaded_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # 비디오 인증 (auth_tp=3)
    video_org_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    video_file_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    video_size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    video_uploaded_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    promise: Mapped["ChalPromise"] = relationship(back_populates="certs")
