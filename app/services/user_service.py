import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.file_storage import delete_profile_file, resolve_profile_path, save_profile_image
from app.core.security import hash_password, verify_password
from app.core.uuid_utils import generate_uuid4
from app.models.user import (
    EmailValidate,
    PasswordReset,
    PasswordResetAttempt,
    Session as UserSession,
    SessionDisable,
    User,
)
from app.schemas.user import UserDto
from app.services import email_service

PASSWORD_RESET_EXPIRES_MINUTES = 10
PASSWORD_RESET_RESEND_COOLDOWN_MINUTES = 1
PASSWORD_RESET_MAX_ATTEMPTS_PER_HOUR = 3


def _to_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value


def _enforce_password_reset_rate_limit(db: Session, email: str) -> None:
    now = datetime.now(UTC)
    one_hour_ago = now - timedelta(hours=1)
    one_min_ago = now - timedelta(minutes=PASSWORD_RESET_RESEND_COOLDOWN_MINUTES)

    recent_attempts = db.scalars(
        select(PasswordResetAttempt)
        .where(PasswordResetAttempt.email == email)
        .order_by(PasswordResetAttempt.created_at.desc())
    ).all()
    recent_in_hour = [
        attempt
        for attempt in recent_attempts
        if _to_utc(attempt.created_at) >= one_hour_ago
    ]

    if len(recent_in_hour) >= PASSWORD_RESET_MAX_ATTEMPTS_PER_HOUR:
        raise AppError(
            429,
            "1시간 내 비밀번호 재설정 요청 횟수를 초과했습니다. 나중에 다시 시도하세요.",
        )

    if recent_in_hour:
        last_attempt_at = _to_utc(recent_in_hour[0].created_at)
        if last_attempt_at > one_min_ago:
            raise AppError(
                429,
                f"재설정 요청은 {int((last_attempt_at + timedelta(minutes=PASSWORD_RESET_RESEND_COOLDOWN_MINUTES) - now).seconds + 1)}초 후에 다시 시도할 수 있습니다.",
           
            )


def _get_active_password_reset(db: Session, token: str) -> PasswordReset:
    record = db.scalar(select(PasswordReset).where(PasswordReset.token == token))
    if record is None:
        raise AppError(404, "유효하지 않은 비밀번호 재설정 링크입니다.")
    if record.used_at is not None:
        raise AppError(409, "이미 사용된 비밀번호 재설정 링크입니다.")

    expires_at = _to_utc(record.expires_at)
    if expires_at < datetime.now(UTC):
        raise AppError(410, "만료된 비밀번호 재설정 링크입니다.")
    return record


def request_password_reset(db: Session, email: str) -> None:
    _enforce_password_reset_rate_limit(db, email)

    user = db.scalar(select(User).where(User.email == email))
    db.add(PasswordResetAttempt(email=email))
    db.flush()

    if user is None:
        db.commit()
        return

    token = str(uuid.uuid4())
    settings = get_settings()
    reset_url = settings.build_reset_password_url(token)

    try:
        email_service.send_password_reset_email(
            to_email=email,
            reset_url=reset_url,
            alias=user.alias,
        )
    except AppError:
        db.commit()
        raise
    except Exception as exc:
        db.commit()
        raise AppError(500, "비밀번호 재설정 메일 발송에 실패했습니다.") from exc

    db.add(
        PasswordReset(
            user_id=user.user_id,
            token=token,
            expires_at=datetime.now(UTC) + timedelta(minutes=PASSWORD_RESET_EXPIRES_MINUTES),
        )
    )
    db.commit()


def validate_password_reset_token(db: Session, token: str) -> None:
    _get_active_password_reset(db, token)


def _disable_all_user_sessions(db: Session, user_id: str, *, reason: str) -> None:
    sessions = db.scalars(
        select(UserSession).where(UserSession.user_id == user_id)
    ).all()
    if not sessions:
        return

    disabled_session_ids = set(
        db.scalars(
            select(SessionDisable.session_id).where(
                SessionDisable.session_id.in_(
                    [session.session_id for session in sessions]
                )
            )
        ).all()
    )

    for session in sessions:
        if session.session_id in disabled_session_ids:
            continue
        db.add(SessionDisable(session_id=session.session_id, reason=reason))


def reset_password_with_token(db: Session, token: str, new_password: str) -> None:
    record = _get_active_password_reset(db, token)
    user = db.scalar(select(User).where(User.user_id == record.user_id))
    if user is None:
        raise AppError(404, "유효하지 않은 비밀번호 재설정 링크입니다.")

    now = datetime.now(UTC)
    user.pw = hash_password(new_password)
    _disable_all_user_sessions(db, user.user_id, reason="password_reset")

    pending_resets = db.scalars(
        select(PasswordReset).where(
            PasswordReset.user_id == user.user_id,
            PasswordReset.used_at.is_(None),
        )
    ).all()
    for pending in pending_resets:
        pending.used_at = now

    db.commit()


def _profile_stored_name(profile_url: str | None) -> str | None:
    if not profile_url:
        return None
    prefix = "/api/v1/user/profile/image/"
    if profile_url.startswith(prefix):
        return profile_url[len(prefix) :]
    return profile_url.rsplit("/", 1)[-1] or None


def _to_user_dto(user: User) -> UserDto:
    settings = get_settings()
    profile_url = (
        settings.build_public_url(user.profile_url) if user.profile_url else None
    )
    return UserDto(
        id=user.id,
        alias=user.alias,
        profile_url=profile_url,
        created_at=user.created_at,
    )


def _is_email_verified(db: Session, user_id: str) -> bool:
    record = db.scalar(
        select(EmailValidate).where(EmailValidate.user_id == user_id)
    )
    return record is not None and record.verified_at is not None


def register_user(
    db: Session,
    *,
    login_id: str,
    password: str,
    alias: str,
    email: str,
) -> None:
    existing = db.scalar(
        select(User).where(or_(User.id == login_id, User.email == email))
    )
    if existing is not None:
        if existing.id == login_id:
            raise AppError(409, "이미 사용 중인 ID입니다.")
        raise AppError(409, "이미 사용 중인 이메일입니다.")

    user = User(
        user_id=generate_uuid4(),
        id=login_id,
        pw=hash_password(password),
        alias=alias,
        email=email,
    )
    db.add(user)
    db.flush()

    token = str(uuid.uuid4())
    db.add(
        EmailValidate(
            user_id=user.user_id,
            token=token,
            expires_at=datetime.now(UTC) + timedelta(minutes=10),
        )
    )

    settings = get_settings()
    verify_url = settings.build_verify_email_url(token)

    try:
        email_service.send_verification_email(
            to_email=email,
            verify_url=verify_url,
            alias=alias,
        )
        db.commit()
    except AppError:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        raise AppError(500, "인증 메일 발송에 실패했습니다.") from exc


def verify_email(db: Session, token: str) -> None:
    record = db.scalar(
        select(EmailValidate).where(EmailValidate.token == token)
    )
    if record is None:
        raise AppError(404, "유효하지 않은 인증 링크입니다.")
    if record.verified_at is not None:
        raise AppError(409, "이미 인증된 이메일입니다.")

    expires_at = record.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at < datetime.now(UTC):
        raise AppError(410, "만료된 인증 링크입니다.")

    record.verified_at = datetime.now(UTC)
    db.commit()


def is_id_duplicate(db: Session, login_id: str) -> bool:
    return db.scalar(select(User.id).where(User.id == login_id)) is not None


def is_email_duplicate(db: Session, email: str) -> bool:
    return db.scalar(select(User.email).where(User.email == email)) is not None


def login_user(
    db: Session,
    *,
    identifier: str,
    password: str,
    login_ip: str,
    login_user_agent: str,
) -> str:
    user = db.scalar(
        select(User).where(or_(User.id == identifier, User.email == identifier))
    )
    if user is None or not verify_password(password, user.pw):
        raise AppError(401, "ID 또는 비밀번호가 올바르지 않습니다.")
    if not _is_email_verified(db, user.user_id):
        raise AppError(
            403,
            "이메일 인증이 완료되지 않았습니다. 발송된 링크를 확인해주세요.",
        )

    session_id = generate_uuid4()
    db.add(
        UserSession(
            session_id=session_id,
            user_id=user.user_id,
            login_ip=login_ip,
            login_user_agent=login_user_agent,
        )
    )
    db.commit()
    return session_id


def change_password(
    db: Session,
    *,
    login_id: str,
    current_password: str,
    new_password: str,
) -> None:
    user = db.scalar(select(User).where(User.id == login_id))
    if user is None:
        raise AppError(401, "유효하지 않은 토큰입니다.")
    if not verify_password(current_password, user.pw):
        raise AppError(401, "현재 비밀번호가 올바르지 않습니다.")
    if current_password == new_password:
        raise AppError(422, "새 비밀번호는 현재 비밀번호와 달라야 합니다.")

    user.pw = hash_password(new_password)
    db.commit()


def logout_user(db: Session, session_id: str) -> None:
    disabled = db.scalar(
        select(SessionDisable).where(SessionDisable.session_id == session_id)
    )
    if disabled is not None:
        raise AppError(401, "만료된 로그인입니다.")

    session = db.scalar(
        select(UserSession).where(UserSession.session_id == session_id)
    )
    if session is None:
        raise AppError(401, "유효하지 않은 인증입니다.")

    db.add(SessionDisable(session_id=session_id, reason="logout"))
    db.commit()


def update_profile_alias(db: Session, *, login_id: str, alias: str) -> UserDto:
    user = db.scalar(select(User).where(User.id == login_id))
    if user is None:
        raise AppError(404, "유저를 찾을 수 없습니다.")

    user.alias = alias
    db.commit()
    db.refresh(user)
    return _to_user_dto(user)


def upload_profile_image(
    db: Session,
    *,
    login_id: str,
    filename: str | None,
    content: bytes,
) -> UserDto:
    user = db.scalar(select(User).where(User.id == login_id))
    if user is None:
        raise AppError(404, "유저를 찾을 수 없습니다.")

    old_stored_name = _profile_stored_name(user.profile_url)
    saved = save_profile_image(filename=filename, content=content)
    settings = get_settings()
    user.profile_url = settings.build_profile_image_path(saved.stored_name)
    db.commit()

    if old_stored_name:
        delete_profile_file(old_stored_name)

    db.refresh(user)
    return _to_user_dto(user)


def get_profile_image_path(stored_name: str):
    return resolve_profile_path(stored_name)


def get_user_by_token(db: Session, token: str) -> UserDto:
    disabled = db.scalar(
        select(SessionDisable).where(SessionDisable.session_id == token)
    )
    if disabled is not None:
        raise AppError(401, "만료된 로그인입니다.")

    session = db.scalar(
        select(UserSession).where(UserSession.session_id == token)
    )
    if session is None:
        raise AppError(401, "유효하지 않은 인증입니다.")

    user = db.scalar(select(User).where(User.user_id == session.user_id))
    if user is None:
        raise AppError(401, "유효하지 않은 인증입니다.")

    return _to_user_dto(user)
