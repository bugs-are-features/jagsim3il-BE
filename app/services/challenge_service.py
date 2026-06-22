from datetime import date, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.challenge_constants import (
    AUTH_TP_IMAGE,
    AUTH_TP_TEXT,
    AUTH_TP_VIDEO,
)
from app.core.challenge_utils import (
    apply_cert_days_to_promise,
    cert_days_from_promise,
    compute_cert_counts,
    format_yymmdd_hhmm,
    generate_join_cd,
    get_challenge_status,
    is_cert_day,
    now_kst,
    parse_yymmdd_hhmm,
    today_kst,
)
from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.file_storage import delete_file, resolve_file_path, save_upload
from app.core.validators import validate_challenge_period
from app.models.challenge import (
    Chal,
    ChalAuthSet,
    ChalJoinInfo,
    ChalPromise,
    ChalPromiseCert,
    ChalPromiseHistory,
    ChalUser,
)
from app.models.user import User
from app.schemas.challenge import (
    AuthSetDto,
    AuthSetItem,
    CertDaysDto,
    CertDto,
    CertFileDto,
    CertTextDto,
    ChallengeDto,
    ChallengeLookupDto,
    ChallengeSummaryDto,
    JoinInfoDto,
    JoinResultDto,
    MemberDto,
    MemberCertsDto,
    MemberPromiseDto,
    MyPenaltyDto,
    OwnerBriefDto,
    PenaltySummaryDto,
    PromiseDto,
)
from app.schemas.user import UserDto
from app.services import notification_service


def _get_user(db: Session, user_id: str) -> User:
    user = db.scalar(select(User).where(User.user_id == user_id))
    if user is None:
        raise AppError(404, "유저를 찾을 수 없습니다.")
    return user


def _get_challenge(db: Session, chal_id: str) -> Chal:
    challenge = db.scalar(
        select(Chal)
        .options(
            joinedload(Chal.owner),
            joinedload(Chal.join_info),
            selectinload(Chal.auth_sets),
        )
        .where(Chal.chal_id == chal_id)
    )
    if challenge is None:
        raise AppError(404, "챌린지를 찾을 수 없습니다.")
    return challenge


def _is_member(db: Session, chal_id: str, user_id: str) -> bool:
    member = db.scalar(
        select(ChalUser).where(
            ChalUser.chal_id == chal_id,
            ChalUser.user_id == user_id,
        )
    )
    return member is not None


def _get_member(db: Session, chal_id: str, user_id: str) -> ChalUser:
    member = db.scalar(
        select(ChalUser).where(
            ChalUser.chal_id == chal_id,
            ChalUser.user_id == user_id,
        )
    )
    if member is None:
        raise AppError(403, "챌린지 멤버만 조회할 수 있습니다.")
    return member


def _require_owner(challenge: Chal, user_id: str) -> None:
    if challenge.owner_user_id != user_id:
        raise AppError(403, "챌린지 방장만 가능합니다.")


def _require_member(db: Session, challenge: Chal, user_id: str) -> None:
    if challenge.owner_user_id == user_id:
        return
    if not _is_member(db, challenge.chal_id, user_id):
        raise AppError(403, "챌린지 멤버만 조회할 수 있습니다.")


def _require_preparing(challenge: Chal) -> None:
    status = get_challenge_status(challenge)
    if status == "ended":
        raise AppError(423, "종료된 챌린지입니다.")
    if status != "preparing":
        raise AppError(423, "이미 시작된 챌린지입니다.")


def _require_not_ended(challenge: Chal) -> None:
    if get_challenge_status(challenge) == "ended":
        raise AppError(423, "종료된 챌린지입니다.")


def _require_active(challenge: Chal) -> None:
    status = get_challenge_status(challenge)
    if status == "ended":
        raise AppError(423, "종료된 챌린지입니다.")
    if status != "active":
        raise AppError(423, "진행 중인 챌린지가 아닙니다.")


def _require_cert_allowed(challenge: Chal) -> None:
    _require_active(challenge)
    _require_not_ended(challenge)
    if not challenge.start_dt or not challenge.start_tm:
        raise AppError(423, "진행 중인 챌린지가 아닙니다.")
    start_at = parse_yymmdd_hhmm(challenge.start_dt, challenge.start_tm)
    if now_kst() < start_at:
        raise AppError(423, "챌린지 시작 시간 이후에 인증할 수 있습니다.")


def _to_member_dto(member: ChalUser) -> MemberDto:
    profile_url = (
        get_settings().build_public_url(member.user.profile_url)
        if member.user.profile_url
        else None
    )
    return MemberDto(
        user_id=member.user.user_id,
        id=member.user.id,
        alias=member.user.alias,
        profile_url=profile_url,
        joined_at=member.created_at,
    )


def _kick_members_without_promise(
    db: Session,
    challenge: Chal,
) -> None:
    promise_user_ids = set(
        db.scalars(
            select(ChalPromise.user_id).where(ChalPromise.chal_id == challenge.chal_id)
        ).all()
    )
    members = db.scalars(
        select(ChalUser).where(ChalUser.chal_id == challenge.chal_id)
    ).all()
    for member in members:
        if member.user_id == challenge.owner_user_id:
            continue
        if member.user_id not in promise_user_ids:
            db.delete(member)


def _member_count(db: Session, chal_id: str) -> int:
    return db.scalar(
        select(func.count()).select_from(ChalUser).where(ChalUser.chal_id == chal_id)
    ) or 0


def _to_owner_brief(user: User) -> OwnerBriefDto:
    return OwnerBriefDto(id=user.id, alias=user.alias)


def _to_auth_set_dtos(challenge: Chal) -> list[AuthSetDto]:
    return [
        AuthSetDto(auth_tp=a.auth_tp, required=a.required)  # type: ignore[arg-type]
        for a in sorted(challenge.auth_sets, key=lambda x: x.auth_tp)
    ]


def _auth_set_map(challenge: Chal) -> dict[int, str]:
    """챌린지에 설정된 인증 타입 -> 필수 여부(Y/N) 매핑."""
    return {a.auth_tp: a.required for a in challenge.auth_sets}


def _require_auth_tp_enabled(challenge: Chal, auth_tp: int) -> None:
    if auth_tp not in _auth_set_map(challenge):
        raise AppError(400, "이 챌린지에서 사용하지 않는 인증 타입입니다.")


def _build_cert_file_url(chal_id: str, auth_tp: int, stored_name: str) -> str:
    base = get_settings().app_base_url.rstrip("/")
    return f"{base}/api/v1/challenge/{chal_id}/certs/file/{auth_tp}/{stored_name}"


def _recompute_cert_status(challenge: Chal, cert: ChalPromiseCert) -> None:
    """인증 타입별 필수 항목이 모두 제출되었는지로 당일 인증 유효성을 판정한다."""
    auth_map = _auth_set_map(challenge)
    required_tps = {tp for tp, req in auth_map.items() if req == "Y"}

    submitted: set[int] = set()
    if cert.text_content is not None:
        submitted.add(AUTH_TP_TEXT)
    if cert.image_file_name is not None:
        submitted.add(AUTH_TP_IMAGE)
    if cert.video_file_name is not None:
        submitted.add(AUTH_TP_VIDEO)

    if submitted and required_tps.issubset(submitted):
        cert.status = "uploaded"
    else:
        cert.status = "missed"


def _to_challenge_dto(
    db: Session,
    challenge: Chal,
    *,
    viewer_user_id: str,
) -> ChallengeDto:
    owner = challenge.owner or _get_user(db, challenge.owner_user_id)
    is_owner = challenge.owner_user_id == viewer_user_id
    is_member = is_owner or _is_member(db, challenge.chal_id, viewer_user_id)
    return ChallengeDto(
        chal_id=challenge.chal_id,
        title=challenge.title,
        desc=challenge.description,
        penalty_desc=challenge.penalty_desc,
        start_dt=challenge.start_dt,
        start_tm=challenge.start_tm,
        end_dt=challenge.end_dt,
        end_tm=challenge.end_tm,
        started_at=challenge.started_at,
        created_at=challenge.created_at,
        status=get_challenge_status(challenge),
        owner=_to_owner_brief(owner),
        member_count=_member_count(db, challenge.chal_id),
        auth_set=_to_auth_set_dtos(challenge),
        is_owner=is_owner,
        is_member=is_member,
    )


def _to_challenge_summary_dto(
    db: Session,
    challenge: Chal,
    *,
    viewer_user_id: str,
) -> ChallengeSummaryDto:
    return ChallengeSummaryDto(
        chal_id=challenge.chal_id,
        title=challenge.title,
        desc=challenge.description,
        status=get_challenge_status(challenge),
        start_dt=challenge.start_dt,
        end_dt=challenge.end_dt,
        member_count=_member_count(db, challenge.chal_id),
        is_owner=challenge.owner_user_id == viewer_user_id,
    )


def _to_promise_dto(promise: ChalPromise) -> PromiseDto:
    return PromiseDto(
        promise_id=promise.promise_id,
        desc=promise.description,
        cert_days=CertDaysDto(**cert_days_from_promise(promise)),
        created_at=promise.created_at,
        updated_at=promise.updated_at,
    )


def _to_cert_dto(cert: ChalPromiseCert, chal_id: str) -> CertDto:
    text = None
    if cert.text_content is not None:
        text = CertTextDto(
            content=cert.text_content,
            uploaded_at=cert.text_uploaded_at or cert.updated_at,
        )

    image = None
    if cert.image_file_name is not None:
        image = CertFileDto(
            name=cert.image_org_name or cert.image_file_name,
            size=cert.image_size or 0,
            url=_build_cert_file_url(chal_id, AUTH_TP_IMAGE, cert.image_file_name),
            uploaded_at=cert.image_uploaded_at or cert.updated_at,
        )

    video = None
    if cert.video_file_name is not None:
        video = CertFileDto(
            name=cert.video_org_name or cert.video_file_name,
            size=cert.video_size or 0,
            url=_build_cert_file_url(chal_id, AUTH_TP_VIDEO, cert.video_file_name),
            uploaded_at=cert.video_uploaded_at or cert.updated_at,
        )

    return CertDto(
        cert_date=cert.cert_date,
        status=cert.status,  # type: ignore[arg-type]
        text=text,
        image=image,
        video=video,
        created_at=cert.created_at,
        updated_at=cert.updated_at,
    )


def _ensure_view_access(
    db: Session,
    challenge: Chal,
    *,
    viewer_user_id: str,
) -> None:
    _require_member(db, challenge, viewer_user_id)


def _validate_join_codes(
    join_info: ChalJoinInfo,
    *,
    join_cd: str,
    auth_cd: str | None,
) -> None:
    if join_info.join_cd != join_cd:
        raise AppError(403, "가입 코드가 올바르지 않습니다.")
    if join_info.auth_yn == "Y":
        if not auth_cd or join_info.auth_cd != auth_cd:
            raise AppError(403, "인증 코드가 올바르지 않습니다.")


def _save_promise_history(db: Session, promise: ChalPromise) -> None:
    history = ChalPromiseHistory(
        promise_id=promise.promise_id,
        description=promise.description,
        cert_mon=promise.cert_mon,
        cert_tue=promise.cert_tue,
        cert_wed=promise.cert_wed,
        cert_thu=promise.cert_thu,
        cert_fri=promise.cert_fri,
        cert_sat=promise.cert_sat,
        cert_sun=promise.cert_sun,
    )
    db.add(history)


def resolve_user_id(db: Session, user: UserDto) -> str:
    record = db.scalar(select(User).where(User.id == user.id))
    if record is None:
        raise AppError(404, "유저를 찾을 수 없습니다.")
    return record.user_id


def create_challenge(
    db: Session,
    *,
    owner: UserDto,
    title: str,
    desc: str,
    auth_set: list[AuthSetItem],
) -> ChallengeDto:
    owner_user = db.scalar(select(User).where(User.id == owner.id))
    if owner_user is None:
        raise AppError(404, "유저를 찾을 수 없습니다.")

    challenge = Chal(
        owner_user_id=owner_user.user_id,
        title=title,
        description=desc,
    )
    db.add(challenge)
    db.flush()

    db.add(ChalUser(chal_id=challenge.chal_id, user_id=owner_user.user_id))
    for item in auth_set:
        db.add(
            ChalAuthSet(
                chal_id=challenge.chal_id,
                auth_tp=item.auth_tp,
                required=item.required,
            )
        )
    db.commit()
    db.refresh(challenge)
    challenge.owner = owner_user
    return _to_challenge_dto(db, challenge, viewer_user_id=owner_user.user_id)


def upsert_auth_set(
    db: Session,
    *,
    chal_id: str,
    user_id: str,
    auth_set: list[AuthSetItem],
) -> ChallengeDto:
    challenge = _get_challenge(db, chal_id)
    _require_owner(challenge, user_id)
    _require_preparing(challenge)

    db.query(ChalAuthSet).filter(ChalAuthSet.chal_id == chal_id).delete()
    for item in auth_set:
        db.add(
            ChalAuthSet(
                chal_id=chal_id,
                auth_tp=item.auth_tp,
                required=item.required,
            )
        )
    db.commit()
    db.refresh(challenge)
    return _to_challenge_dto(db, challenge, viewer_user_id=user_id)


def list_challenges(
    db: Session,
    *,
    user_id: str,
    role: str = "all",
) -> list[ChallengeSummaryDto]:
    if role not in ("all", "owned", "joined"):
        raise AppError(422, "role은 all, owned, joined 중 하나여야 합니다.")

    owned_ids = db.scalars(
        select(Chal.chal_id).where(Chal.owner_user_id == user_id)
    ).all()
    joined_ids = db.scalars(
        select(ChalUser.chal_id).where(ChalUser.user_id == user_id)
    ).all()

    if role == "owned":
        target_ids = set(owned_ids)
    elif role == "joined":
        target_ids = set(joined_ids) - set(owned_ids)
    else:
        target_ids = set(owned_ids) | set(joined_ids)

    if not target_ids:
        return []

    challenges = db.scalars(
        select(Chal).where(Chal.chal_id.in_(target_ids)).order_by(Chal.created_at.desc())
    ).all()
    return [
        _to_challenge_summary_dto(db, challenge, viewer_user_id=user_id)
        for challenge in challenges
    ]


def lookup_challenge_by_join_cd(
    db: Session,
    *,
    join_cd: str,
    viewer_user_id: str,
) -> ChallengeLookupDto:
    join_infos = db.scalars(
        select(ChalJoinInfo)
        .options(
            joinedload(ChalJoinInfo.challenge).joinedload(Chal.owner),
            joinedload(ChalJoinInfo.challenge).selectinload(Chal.auth_sets),
        )
        .where(ChalJoinInfo.join_cd == join_cd)
    ).all()
    if not join_infos:
        raise AppError(404, "가입 코드가 올바르지 않습니다.")

    # join_cd 충돌(드묾) 시 가입 가능한 preparing 챌린지를 우선 선택
    chosen = next(
        (
            info
            for info in join_infos
            if get_challenge_status(info.challenge) == "preparing"
        ),
        join_infos[0],
    )
    challenge = chosen.challenge
    is_owner = challenge.owner_user_id == viewer_user_id
    is_member = is_owner or _is_member(db, challenge.chal_id, viewer_user_id)
    owner = challenge.owner or _get_user(db, challenge.owner_user_id)
    return ChallengeLookupDto(
        chal_id=challenge.chal_id,
        title=challenge.title,
        desc=challenge.description,
        status=get_challenge_status(challenge),
        owner=_to_owner_brief(owner),
        member_count=_member_count(db, challenge.chal_id),
        auth_yn=chosen.auth_yn,  # type: ignore[arg-type]
        auth_set=_to_auth_set_dtos(challenge),
        is_member=is_member,
        is_owner=is_owner,
    )


def get_challenge(
    db: Session,
    *,
    chal_id: str,
    viewer_user_id: str,
) -> ChallengeDto:
    challenge = _get_challenge(db, chal_id)
    _ensure_view_access(
        db,
        challenge,
        viewer_user_id=viewer_user_id,
    )
    return _to_challenge_dto(db, challenge, viewer_user_id=viewer_user_id)


def update_challenge(
    db: Session,
    *,
    chal_id: str,
    user_id: str,
    title: str | None = None,
    desc: str | None = None,
    penalty_desc: str | None = None,
) -> ChallengeDto:
    challenge = _get_challenge(db, chal_id)
    _require_owner(challenge, user_id)
    _require_preparing(challenge)

    if title is not None:
        challenge.title = title
    if desc is not None:
        challenge.description = desc
    if penalty_desc is not None:
        challenge.penalty_desc = penalty_desc

    db.commit()
    db.refresh(challenge)
    return _to_challenge_dto(db, challenge, viewer_user_id=user_id)


def start_challenge(
    db: Session,
    *,
    chal_id: str,
    user_id: str,
    start_dt: str,
    start_tm: str,
    end_dt: str,
    end_tm: str,
) -> ChallengeDto:
    challenge = _get_challenge(db, chal_id)
    _require_owner(challenge, user_id)
    _require_preparing(challenge)

    if not challenge.penalty_desc:
        raise AppError(422, "패널티 설명을 설정해야 시작할 수 있습니다.")
    if _member_count(db, chal_id) < 1:
        raise AppError(422, "멤버가 없어 시작할 수 없습니다.")

    try:
        validate_challenge_period(start_dt, start_tm, end_dt, end_tm)
    except ValueError as exc:
        raise AppError(422, str(exc)) from exc

    _kick_members_without_promise(db, challenge)
    db.flush()

    if _member_count(db, chal_id) < 1:
        raise AppError(422, "멤버가 없어 시작할 수 없습니다.")

    challenge.start_dt = start_dt
    challenge.start_tm = start_tm
    challenge.end_dt = end_dt
    challenge.end_tm = end_tm
    challenge.started_at = now_kst().replace(tzinfo=None)
    db.commit()
    db.refresh(challenge)
    notification_service.notify_challenge_started(
        db,
        challenge=challenge,
        actor_user_id=user_id,
    )
    return _to_challenge_dto(db, challenge, viewer_user_id=user_id)


def end_challenge(
    db: Session,
    *,
    chal_id: str,
    user_id: str,
) -> ChallengeDto:
    challenge = _get_challenge(db, chal_id)
    _require_owner(challenge, user_id)
    _require_active(challenge)

    now = now_kst()
    end_dt, end_tm = format_yymmdd_hhmm(now)

    if challenge.start_dt and challenge.start_tm:
        start_at = parse_yymmdd_hhmm(challenge.start_dt, challenge.start_tm)
        end_at = parse_yymmdd_hhmm(end_dt, end_tm)
        if end_at <= start_at:
            raise AppError(422, "종료 일시는 시작 일시 이후여야 합니다.")

    challenge.end_dt = end_dt
    challenge.end_tm = end_tm
    db.commit()
    db.refresh(challenge)
    notification_service.notify_challenge_ended(
        db,
        challenge=challenge,
        actor_user_id=user_id,
    )
    return _to_challenge_dto(db, challenge, viewer_user_id=user_id)


def get_join_info(
    db: Session,
    *,
    chal_id: str,
    user_id: str,
) -> JoinInfoDto:
    challenge = _get_challenge(db, chal_id)
    _require_owner(challenge, user_id)

    join_info = challenge.join_info
    if join_info is None:
        raise AppError(404, "가입 코드 정보가 없습니다.")

    return JoinInfoDto(
        join_cd=join_info.join_cd,
        auth_yn=join_info.auth_yn,  # type: ignore[arg-type]
        auth_cd=join_info.auth_cd,
    )


def upsert_join_info(
    db: Session,
    *,
    chal_id: str,
    user_id: str,
    auth_yn: str,
    auth_cd: str | None,
) -> JoinInfoDto:
    challenge = _get_challenge(db, chal_id)
    _require_owner(challenge, user_id)
    _require_preparing(challenge)

    join_info = challenge.join_info
    if join_info is None:
        join_info = ChalJoinInfo(
            chal_id=chal_id,
            join_cd=generate_join_cd(),
            auth_yn=auth_yn,
            auth_cd=auth_cd,
        )
        db.add(join_info)
    else:
        join_info.auth_yn = auth_yn
        join_info.auth_cd = auth_cd

    db.commit()
    db.refresh(join_info)
    return JoinInfoDto(
        join_cd=join_info.join_cd,
        auth_yn=join_info.auth_yn,  # type: ignore[arg-type]
        auth_cd=join_info.auth_cd,
    )


def regenerate_join_cd(
    db: Session,
    *,
    chal_id: str,
    user_id: str,
) -> JoinInfoDto:
    challenge = _get_challenge(db, chal_id)
    _require_owner(challenge, user_id)
    _require_preparing(challenge)

    join_info = challenge.join_info
    if join_info is None:
        raise AppError(404, "가입 코드 정보가 없습니다.")

    join_info.join_cd = generate_join_cd()
    db.commit()
    db.refresh(join_info)
    return JoinInfoDto(
        join_cd=join_info.join_cd,
        auth_yn=join_info.auth_yn,  # type: ignore[arg-type]
        auth_cd=join_info.auth_cd,
    )


def join_challenge(
    db: Session,
    *,
    user_id: str,
    chal_id: str,
    join_cd: str,
    auth_cd: str | None,
) -> JoinResultDto:
    challenge = _get_challenge(db, chal_id)
    _require_preparing(challenge)

    if challenge.join_info is None:
        raise AppError(403, "가입 코드가 올바르지 않습니다.")

    if _is_member(db, chal_id, user_id):
        raise AppError(409, "이미 가입한 챌린지입니다.")

    _validate_join_codes(challenge.join_info, join_cd=join_cd, auth_cd=auth_cd)

    member = ChalUser(chal_id=chal_id, user_id=user_id)
    db.add(member)
    db.commit()
    db.refresh(member)
    notification_service.notify_challenge_member_joined(
        db,
        challenge=challenge,
        member_user_id=user_id,
    )
    return JoinResultDto(chal_id=chal_id, joined_at=member.created_at)


def leave_challenge(
    db: Session,
    *,
    chal_id: str,
    user_id: str,
) -> None:
    challenge = _get_challenge(db, chal_id)
    _require_preparing(challenge)

    if challenge.owner_user_id == user_id:
        raise AppError(403, "방장은 탈퇴할 수 없습니다.")

    member = db.scalar(
        select(ChalUser).where(
            ChalUser.chal_id == chal_id,
            ChalUser.user_id == user_id,
        )
    )
    if member is None:
        raise AppError(404, "가입하지 않은 챌린지입니다.")

    db.delete(member)
    db.commit()


def list_members(
    db: Session,
    *,
    chal_id: str,
    user_id: str,
) -> list[MemberDto]:
    challenge = _get_challenge(db, chal_id)
    _require_member(db, challenge, user_id)

    rows = db.scalars(
        select(ChalUser)
        .options(joinedload(ChalUser.user))
        .where(ChalUser.chal_id == chal_id)
        .order_by(ChalUser.created_at.asc())
    ).all()

    return [
        _to_member_dto(row)
        for row in rows
    ]


def get_my_promise(
    db: Session,
    *,
    chal_id: str,
    user_id: str,
) -> PromiseDto | None:
    challenge = _get_challenge(db, chal_id)
    _require_member(db, challenge, user_id)

    promise = db.scalar(
        select(ChalPromise).where(
            ChalPromise.chal_id == chal_id,
            ChalPromise.user_id == user_id,
        )
    )
    if promise is None:
        return None
    return _to_promise_dto(promise)


def upsert_my_promise(
    db: Session,
    *,
    chal_id: str,
    user_id: str,
    desc: str,
    cert_days: dict[str, bool],
) -> PromiseDto:
    challenge = _get_challenge(db, chal_id)
    _require_member(db, challenge, user_id)
    _require_preparing(challenge)

    promise = db.scalar(
        select(ChalPromise).where(
            ChalPromise.chal_id == chal_id,
            ChalPromise.user_id == user_id,
        )
    )

    if promise is None:
        promise = ChalPromise(
            chal_id=chal_id,
            user_id=user_id,
            description=desc,
        )
        apply_cert_days_to_promise(promise, cert_days)
        db.add(promise)
    else:
        _save_promise_history(db, promise)
        promise.description = desc
        apply_cert_days_to_promise(promise, cert_days)
        promise.updated_at = now_kst().replace(tzinfo=None)

    db.commit()
    db.refresh(promise)
    return _to_promise_dto(promise)


def list_promises(
    db: Session,
    *,
    chal_id: str,
    user_id: str,
) -> list[MemberPromiseDto]:
    challenge = _get_challenge(db, chal_id)
    _require_member(db, challenge, user_id)

    members = db.scalars(
        select(ChalUser)
        .options(joinedload(ChalUser.user))
        .where(ChalUser.chal_id == chal_id)
        .order_by(ChalUser.created_at.asc())
    ).all()

    promise_map = {
        p.user_id: p
        for p in db.scalars(
            select(ChalPromise).where(ChalPromise.chal_id == chal_id)
        ).all()
    }

    result: list[MemberPromiseDto] = []
    for member in members:
        promise = promise_map.get(member.user_id)
        result.append(
            MemberPromiseDto(
                user=_to_owner_brief(member.user),
                promise=_to_promise_dto(promise) if promise else None,
            )
        )
    return result


def _get_today_promise_for_cert(
    db: Session,
    *,
    chal_id: str,
    user_id: str,
    auth_tp: int,
) -> tuple[Chal, ChalPromise, date]:
    """인증 제출 전 공통 검증을 수행하고 (챌린지, 약속, 오늘 날짜)를 반환한다."""
    challenge = _get_challenge(db, chal_id)
    _require_member(db, challenge, user_id)
    _require_cert_allowed(challenge)
    _require_auth_tp_enabled(challenge, auth_tp)

    promise = db.scalar(
        select(ChalPromise).where(
            ChalPromise.chal_id == chal_id,
            ChalPromise.user_id == user_id,
        )
    )
    if promise is None:
        raise AppError(404, "약속을 먼저 등록해야 합니다.")

    cert_date = today_kst()
    if not is_cert_day(promise, cert_date):
        raise AppError(423, "오늘은 인증 요일이 아닙니다.")

    return challenge, promise, cert_date


def _get_or_create_today_cert(
    db: Session,
    *,
    promise: ChalPromise,
    cert_date: date,
) -> ChalPromiseCert:
    cert = db.scalar(
        select(ChalPromiseCert).where(
            ChalPromiseCert.promise_id == promise.promise_id,
            ChalPromiseCert.cert_date == cert_date,
        )
    )
    if cert is None:
        cert = ChalPromiseCert(
            promise_id=promise.promise_id,
            cert_date=cert_date,
            status="missed",
        )
        db.add(cert)
        db.flush()
    return cert


def submit_text_cert(
    db: Session,
    *,
    chal_id: str,
    user_id: str,
    content: str,
) -> CertDto:
    challenge, promise, cert_date = _get_today_promise_for_cert(
        db, chal_id=chal_id, user_id=user_id, auth_tp=AUTH_TP_TEXT
    )

    cert = _get_or_create_today_cert(db, promise=promise, cert_date=cert_date)
    cert.text_content = content
    cert.text_uploaded_at = now_kst().replace(tzinfo=None)
    cert.updated_at = now_kst().replace(tzinfo=None)
    _recompute_cert_status(challenge, cert)

    db.commit()
    db.refresh(cert)
    notification_service.notify_cert_submitted(
        db,
        challenge=challenge,
        cert_user_id=user_id,
    )
    return _to_cert_dto(cert, chal_id)


def submit_file_cert(
    db: Session,
    *,
    chal_id: str,
    user_id: str,
    auth_tp: int,
    filename: str | None,
    content: bytes,
) -> CertDto:
    if auth_tp not in (AUTH_TP_IMAGE, AUTH_TP_VIDEO):
        raise AppError(400, "파일 업로드가 지원되지 않는 인증 타입입니다.")

    challenge, promise, cert_date = _get_today_promise_for_cert(
        db, chal_id=chal_id, user_id=user_id, auth_tp=auth_tp
    )

    saved = save_upload(auth_tp, filename=filename, content=content)
    cert = _get_or_create_today_cert(db, promise=promise, cert_date=cert_date)

    now = now_kst().replace(tzinfo=None)
    if auth_tp == AUTH_TP_IMAGE:
        old = cert.image_file_name
        cert.image_org_name = saved.original_name
        cert.image_file_name = saved.stored_name
        cert.image_size = saved.size
        cert.image_uploaded_at = now
        if old and old != saved.stored_name:
            delete_file(AUTH_TP_IMAGE, old)
    else:
        old = cert.video_file_name
        cert.video_org_name = saved.original_name
        cert.video_file_name = saved.stored_name
        cert.video_size = saved.size
        cert.video_uploaded_at = now
        if old and old != saved.stored_name:
            delete_file(AUTH_TP_VIDEO, old)

    cert.updated_at = now
    _recompute_cert_status(challenge, cert)

    db.commit()
    db.refresh(cert)
    notification_service.notify_cert_submitted(
        db,
        challenge=challenge,
        cert_user_id=user_id,
    )
    return _to_cert_dto(cert, chal_id)


def get_cert_file_path(
    db: Session,
    *,
    chal_id: str,
    user_id: str,
    auth_tp: int,
    file_name: str,
):
    """인증 첨부파일 다운로드 경로를 반환한다. (챌린지 멤버만 접근 가능)"""
    if auth_tp not in (AUTH_TP_IMAGE, AUTH_TP_VIDEO):
        raise AppError(404, "파일을 찾을 수 없습니다.")

    challenge = _get_challenge(db, chal_id)
    _require_member(db, challenge, user_id)

    name_column = (
        ChalPromiseCert.image_file_name
        if auth_tp == AUTH_TP_IMAGE
        else ChalPromiseCert.video_file_name
    )
    cert = db.scalar(
        select(ChalPromiseCert)
        .join(ChalPromise, ChalPromise.promise_id == ChalPromiseCert.promise_id)
        .where(
            ChalPromise.chal_id == chal_id,
            name_column == file_name,
        )
    )
    if cert is None:
        raise AppError(404, "파일을 찾을 수 없습니다.")

    return resolve_file_path(auth_tp, file_name)


def list_my_certs(
    db: Session,
    *,
    chal_id: str,
    user_id: str,
    from_date: date | None = None,
    to_date: date | None = None,
) -> list[CertDto]:
    challenge = _get_challenge(db, chal_id)
    _require_member(db, challenge, user_id)

    promise = db.scalar(
        select(ChalPromise).where(
            ChalPromise.chal_id == chal_id,
            ChalPromise.user_id == user_id,
        )
    )
    if promise is None:
        return []

    query = select(ChalPromiseCert).where(
        ChalPromiseCert.promise_id == promise.promise_id
    )
    if from_date is not None:
        query = query.where(ChalPromiseCert.cert_date >= from_date)
    if to_date is not None:
        query = query.where(ChalPromiseCert.cert_date <= to_date)

    certs = db.scalars(query.order_by(ChalPromiseCert.cert_date.desc())).all()
    return [_to_cert_dto(cert, chal_id) for cert in certs]


def list_all_certs(
    db: Session,
    *,
    chal_id: str,
    user_id: str,
    from_date: date | None = None,
    to_date: date | None = None,
) -> list[MemberCertsDto]:
    challenge = _get_challenge(db, chal_id)
    _require_member(db, challenge, user_id)

    members = db.scalars(
        select(ChalUser)
        .options(joinedload(ChalUser.user))
        .where(ChalUser.chal_id == chal_id)
        .order_by(ChalUser.created_at.asc())
    ).all()

    promises = db.scalars(
        select(ChalPromise).where(ChalPromise.chal_id == chal_id)
    ).all()
    promise_by_user = {p.user_id: p for p in promises}

    result: list[MemberCertsDto] = []
    for member in members:
        promise = promise_by_user.get(member.user_id)
        certs: list[CertDto] = []
        if promise is not None:
            query = select(ChalPromiseCert).where(
                ChalPromiseCert.promise_id == promise.promise_id
            )
            if from_date is not None:
                query = query.where(ChalPromiseCert.cert_date >= from_date)
            if to_date is not None:
                query = query.where(ChalPromiseCert.cert_date <= to_date)
            cert_rows = db.scalars(
                query.order_by(ChalPromiseCert.cert_date.desc())
            ).all()
            certs = [_to_cert_dto(cert, chal_id) for cert in cert_rows]

        result.append(
            MemberCertsDto(
                user=_to_member_dto(member),
                certs=certs,
            )
        )
    return result


def _get_uploaded_cert_dates(db: Session, promise_id: str) -> set[date]:
    rows = db.scalars(
        select(ChalPromiseCert.cert_date).where(
            ChalPromiseCert.promise_id == promise_id,
            ChalPromiseCert.status == "uploaded",
        )
    ).all()
    return set(rows)


def _compute_penalty_counts(
    db: Session,
    challenge: Chal,
    promise: ChalPromise | None,
) -> tuple[int, int]:
    if promise is None:
        return 0, 0
    uploaded_dates = _get_uploaded_cert_dates(db, promise.promise_id)
    return compute_cert_counts(challenge, promise, uploaded_dates)


def list_penalties(
    db: Session,
    *,
    chal_id: str,
    user_id: str,
) -> list[PenaltySummaryDto]:
    challenge = _get_challenge(db, chal_id)
    _require_member(db, challenge, user_id)

    status = get_challenge_status(challenge)
    if status == "preparing":
        raise AppError(423, "시작 전 챌린지는 패널티 집계를 조회할 수 없습니다.")

    members = db.scalars(
        select(ChalUser)
        .options(joinedload(ChalUser.user))
        .where(ChalUser.chal_id == chal_id)
    ).all()

    result: list[PenaltySummaryDto] = []
    for member in members:
        promise = db.scalar(
            select(ChalPromise).where(
                ChalPromise.chal_id == chal_id,
                ChalPromise.user_id == member.user_id,
            )
        )
        missed_count, uploaded_count = _compute_penalty_counts(db, challenge, promise)

        result.append(
            PenaltySummaryDto(
                user_id=member.user.user_id,
                id=member.user.id,
                alias=member.user.alias,
                missed_count=missed_count,
                uploaded_count=uploaded_count,
            )
        )
    return result


def get_my_penalty(
    db: Session,
    *,
    chal_id: str,
    user_id: str,
) -> MyPenaltyDto:
    challenge = _get_challenge(db, chal_id)
    _require_member(db, challenge, user_id)

    status = get_challenge_status(challenge)
    if status == "preparing":
        raise AppError(423, "시작 전 챌린지는 패널티 집계를 조회할 수 없습니다.")

    promise = db.scalar(
        select(ChalPromise).where(
            ChalPromise.chal_id == chal_id,
            ChalPromise.user_id == user_id,
        )
    )
    missed_count, uploaded_count = _compute_penalty_counts(db, challenge, promise)

    return MyPenaltyDto(
        missed_count=missed_count,
        uploaded_count=uploaded_count,
        penalty_desc=challenge.penalty_desc,
    )
