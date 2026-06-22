import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.challenge import Chal, ChalUser
from app.models.user import User
from app.services import push_service

logger = logging.getLogger(__name__)


def _safe_send(fn, *args, **kwargs) -> None:
    try:
        fn(*args, **kwargs)
    except Exception:
        logger.exception("Push notification failed")


def notify_challenge_member_joined(
    db: Session,
    *,
    challenge: Chal,
    member_user_id: str,
) -> None:
    owner = db.scalar(select(User).where(User.user_id == challenge.owner_user_id))
    member = db.scalar(select(User).where(User.user_id == member_user_id))
    if owner is None or member is None:
        return

    _safe_send(
        push_service.send_push_to_users,
        db,
        user_ids=[challenge.owner_user_id],
        title="새 멤버가 참여했습니다",
        body=f"{member.alias}님이 '{challenge.title}' 챌린지에 참여했습니다.",
        data={
            "type": "challenge_member_joined",
            "chal_id": challenge.chal_id,
        },
        exclude_user_ids=[member_user_id],
    )


def notify_challenge_started(
    db: Session,
    *,
    challenge: Chal,
    actor_user_id: str,
) -> None:
    member_ids = db.scalars(
        select(ChalUser.user_id).where(ChalUser.chal_id == challenge.chal_id)
    ).all()

    _safe_send(
        push_service.send_push_to_users,
        db,
        user_ids=list(member_ids),
        title="챌린지가 시작되었습니다",
        body=f"'{challenge.title}' 챌린지가 시작되었습니다. 오늘의 인증을 확인해주세요.",
        data={
            "type": "challenge_started",
            "chal_id": challenge.chal_id,
        },
        exclude_user_ids=[actor_user_id],
    )


def notify_challenge_ended(
    db: Session,
    *,
    challenge: Chal,
    actor_user_id: str,
) -> None:
    member_ids = db.scalars(
        select(ChalUser.user_id).where(ChalUser.chal_id == challenge.chal_id)
    ).all()

    _safe_send(
        push_service.send_push_to_users,
        db,
        user_ids=list(member_ids),
        title="챌린지가 종료되었습니다",
        body=f"'{challenge.title}' 챌린지가 종료되었습니다. 패널티 결과를 확인해주세요.",
        data={
            "type": "challenge_ended",
            "chal_id": challenge.chal_id,
        },
        exclude_user_ids=[actor_user_id],
    )


def notify_cert_submitted(
    db: Session,
    *,
    challenge: Chal,
    cert_user_id: str,
) -> None:
    cert_user = db.scalar(select(User).where(User.user_id == cert_user_id))
    if cert_user is None:
        return

    member_ids = db.scalars(
        select(ChalUser.user_id).where(ChalUser.chal_id == challenge.chal_id)
    ).all()

    _safe_send(
        push_service.send_push_to_users,
        db,
        user_ids=list(member_ids),
        title="멤버 인증 완료",
        body=f"{cert_user.alias}님이 '{challenge.title}' 챌린지 인증을 완료했습니다.",
        data={
            "type": "cert_submitted",
            "chal_id": challenge.chal_id,
        },
        exclude_user_ids=[cert_user_id],
    )
