from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.core.uuid_utils import generate_uuid4
from app.models.push_token import PushToken
from app.models.user import User


def _resolve_user_id(db: Session, login_id: str) -> str:
    user = db.scalar(select(User).where(User.id == login_id))
    if user is None:
        raise AppError(404, "유저를 찾을 수 없습니다.")
    return user.user_id


def register_push_token(
    db: Session,
    *,
    login_id: str,
    token: str,
    device_id: str | None = None,
    platform: str | None = None,
) -> None:
    user_id = _resolve_user_id(db, login_id)
    now = datetime.now(UTC).replace(tzinfo=None)

    existing_by_token = db.scalar(select(PushToken).where(PushToken.token == token))
    if existing_by_token is not None:
        existing_by_token.user_id = user_id
        if device_id is not None:
            existing_by_token.device_id = device_id
        if platform is not None:
            existing_by_token.platform = platform
        existing_by_token.updated_at = now
        db.commit()
        return

    if device_id:
        existing_by_device = db.scalar(
            select(PushToken).where(
                PushToken.user_id == user_id,
                PushToken.device_id == device_id,
            )
        )
        if existing_by_device is not None:
            existing_by_device.token = token
            if platform is not None:
                existing_by_device.platform = platform
            existing_by_device.updated_at = now
            db.commit()
            return

    db.add(
        PushToken(
            push_token_id=generate_uuid4(),
            user_id=user_id,
            token=token,
            device_id=device_id,
            platform=platform,
            updated_at=now,
        )
    )
    db.commit()


def unregister_push_token(
    db: Session,
    *,
    login_id: str,
    token: str,
) -> None:
    user_id = _resolve_user_id(db, login_id)
    record = db.scalar(
        select(PushToken).where(
            PushToken.user_id == user_id,
            PushToken.token == token,
        )
    )
    if record is None:
        return
    db.delete(record)
    db.commit()
