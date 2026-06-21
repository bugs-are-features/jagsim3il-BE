from fastapi import APIRouter, Depends, File, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.decorators import require_auth
from app.core.challenge_constants import AUTH_TP_IMAGE, AUTH_TP_VIDEO
from app.core.exceptions import AppError
from app.core.file_storage import guess_media_type
from app.core.validators import validate_join_cd
from app.db.session import get_db
from app.schemas.challenge import (
    CreateChallengeRequest,
    JoinChallengeRequest,
    StartChallengeRequest,
    SubmitTextCertRequest,
    UpdateChallengeRequest,
    UpsertAuthSetRequest,
    UpsertJoinInfoRequest,
    UpsertPromiseRequest,
)
from app.schemas.response import ApiResponse
from app.schemas.user import UserDto
from app.services import challenge_service

router = APIRouter(prefix="/challenge", tags=["challenge"])


@router.post("", response_model=ApiResponse)
@require_auth
def create_challenge(
    body: CreateChallengeRequest,
    db: Session = Depends(get_db),
    current_user: UserDto = None,  # type: ignore[assignment]
) -> ApiResponse:
    challenge = challenge_service.create_challenge(
        db,
        owner=current_user,
        title=body.title,
        desc=body.desc,
        auth_set=body.auth_set,
    )
    return ApiResponse(
        code=201,
        message="챌린지가 생성되었습니다.",
        data=challenge.model_dump(mode="json"),
    )


@router.get("", response_model=ApiResponse)
@require_auth
def list_challenges(
    role: str = Query("all", description="all|owned|joined"),
    db: Session = Depends(get_db),
    current_user: UserDto = None,  # type: ignore[assignment]
) -> ApiResponse:
    user_id = challenge_service.resolve_user_id(db, current_user)
    challenges = challenge_service.list_challenges(db, user_id=user_id, role=role)
    return ApiResponse(
        code=200,
        message="챌린지 목록 조회 성공",
        data={"challenges": [c.model_dump(mode="json") for c in challenges]},
    )


@router.post("/join", response_model=ApiResponse)
@require_auth
def join_challenge(
    body: JoinChallengeRequest,
    db: Session = Depends(get_db),
    current_user: UserDto = None,  # type: ignore[assignment]
) -> ApiResponse:
    user_id = challenge_service.resolve_user_id(db, current_user)
    result = challenge_service.join_challenge(
        db,
        user_id=user_id,
        chal_id=body.chal_id,
        join_cd=body.join_cd,
        auth_cd=body.auth_cd,
    )
    return ApiResponse(
        code=200,
        message="챌린지에 가입했습니다.",
        data=result.model_dump(mode="json"),
    )


@router.get("/lookup", response_model=ApiResponse)
@require_auth
def lookup_challenge(
    join_cd: str = Query(..., description="가입 코드"),
    db: Session = Depends(get_db),
    current_user: UserDto = None,  # type: ignore[assignment]
) -> ApiResponse:
    try:
        normalized_join_cd = validate_join_cd(join_cd)
    except ValueError as exc:
        raise AppError(422, str(exc)) from exc

    user_id = challenge_service.resolve_user_id(db, current_user)
    challenge = challenge_service.lookup_challenge_by_join_cd(
        db,
        join_cd=normalized_join_cd,
        viewer_user_id=user_id,
    )
    return ApiResponse(
        code=200,
        message="가입 코드로 챌린지 조회 성공",
        data=challenge.model_dump(mode="json"),
    )


@router.get("/{chal_id}", response_model=ApiResponse)
@require_auth
def get_challenge(
    chal_id: str,
    db: Session = Depends(get_db),
    current_user: UserDto = None,  # type: ignore[assignment]
) -> ApiResponse:
    user_id = challenge_service.resolve_user_id(db, current_user)
    challenge = challenge_service.get_challenge(
        db,
        chal_id=chal_id,
        viewer_user_id=user_id,
    )
    return ApiResponse(
        code=200,
        message="챌린지 조회 성공",
        data=challenge.model_dump(mode="json"),
    )


@router.patch("/{chal_id}", response_model=ApiResponse)
@require_auth
def update_challenge(
    chal_id: str,
    body: UpdateChallengeRequest,
    db: Session = Depends(get_db),
    current_user: UserDto = None,  # type: ignore[assignment]
) -> ApiResponse:
    user_id = challenge_service.resolve_user_id(db, current_user)
    updates = body.model_dump(exclude_unset=True)
    challenge = challenge_service.update_challenge(
        db,
        chal_id=chal_id,
        user_id=user_id,
        **updates,
    )
    return ApiResponse(
        code=200,
        message="챌린지가 수정되었습니다.",
        data=challenge.model_dump(mode="json"),
    )


@router.post("/{chal_id}/start", response_model=ApiResponse)
@require_auth
def start_challenge(
    chal_id: str,
    body: StartChallengeRequest,
    db: Session = Depends(get_db),
    current_user: UserDto = None,  # type: ignore[assignment]
) -> ApiResponse:
    user_id = challenge_service.resolve_user_id(db, current_user)
    challenge = challenge_service.start_challenge(
        db,
        chal_id=chal_id,
        user_id=user_id,
        start_dt=body.start_dt,
        start_tm=body.start_tm,
        end_dt=body.end_dt,
        end_tm=body.end_tm,
    )
    return ApiResponse(
        code=200,
        message="챌린지가 시작되었습니다.",
        data=challenge.model_dump(mode="json"),
    )


@router.post("/{chal_id}/end", response_model=ApiResponse)
@require_auth
def end_challenge(
    chal_id: str,
    db: Session = Depends(get_db),
    current_user: UserDto = None,  # type: ignore[assignment]
) -> ApiResponse:
    user_id = challenge_service.resolve_user_id(db, current_user)
    challenge = challenge_service.end_challenge(
        db,
        chal_id=chal_id,
        user_id=user_id,
    )
    return ApiResponse(
        code=200,
        message="챌린지가 조기 종료되었습니다.",
        data=challenge.model_dump(mode="json"),
    )


@router.get("/{chal_id}/join-info", response_model=ApiResponse)
@require_auth
def get_join_info(
    chal_id: str,
    db: Session = Depends(get_db),
    current_user: UserDto = None,  # type: ignore[assignment]
) -> ApiResponse:
    user_id = challenge_service.resolve_user_id(db, current_user)
    join_info = challenge_service.get_join_info(
        db,
        chal_id=chal_id,
        user_id=user_id,
    )
    return ApiResponse(
        code=200,
        message="가입 코드 정보 조회 성공",
        data=join_info.model_dump(mode="json"),
    )


@router.put("/{chal_id}/join-info", response_model=ApiResponse)
@require_auth
def upsert_join_info(
    chal_id: str,
    body: UpsertJoinInfoRequest,
    db: Session = Depends(get_db),
    current_user: UserDto = None,  # type: ignore[assignment]
) -> ApiResponse:
    user_id = challenge_service.resolve_user_id(db, current_user)
    join_info = challenge_service.upsert_join_info(
        db,
        chal_id=chal_id,
        user_id=user_id,
        auth_yn=body.auth_yn,
        auth_cd=body.auth_cd,
    )
    return ApiResponse(
        code=200,
        message="가입 코드가 저장되었습니다.",
        data=join_info.model_dump(mode="json"),
    )


@router.post("/{chal_id}/join-info/regenerate", response_model=ApiResponse)
@require_auth
def regenerate_join_cd(
    chal_id: str,
    db: Session = Depends(get_db),
    current_user: UserDto = None,  # type: ignore[assignment]
) -> ApiResponse:
    user_id = challenge_service.resolve_user_id(db, current_user)
    join_info = challenge_service.regenerate_join_cd(
        db,
        chal_id=chal_id,
        user_id=user_id,
    )
    return ApiResponse(
        code=200,
        message="가입 코드가 재발급되었습니다.",
        data=join_info.model_dump(mode="json"),
    )


@router.put("/{chal_id}/auth-set", response_model=ApiResponse)
@require_auth
def upsert_auth_set(
    chal_id: str,
    body: UpsertAuthSetRequest,
    db: Session = Depends(get_db),
    current_user: UserDto = None,  # type: ignore[assignment]
) -> ApiResponse:
    user_id = challenge_service.resolve_user_id(db, current_user)
    challenge = challenge_service.upsert_auth_set(
        db,
        chal_id=chal_id,
        user_id=user_id,
        auth_set=body.auth_set,
    )
    return ApiResponse(
        code=200,
        message="인증 타입 설정이 저장되었습니다.",
        data=challenge.model_dump(mode="json"),
    )


@router.delete("/{chal_id}/members/me", response_model=ApiResponse)
@require_auth
def leave_challenge(
    chal_id: str,
    db: Session = Depends(get_db),
    current_user: UserDto = None,  # type: ignore[assignment]
) -> ApiResponse:
    user_id = challenge_service.resolve_user_id(db, current_user)
    challenge_service.leave_challenge(db, chal_id=chal_id, user_id=user_id)
    return ApiResponse(code=200, message="챌린지에서 탈퇴했습니다.")


@router.get("/{chal_id}/members", response_model=ApiResponse)
@require_auth
def list_members(
    chal_id: str,
    db: Session = Depends(get_db),
    current_user: UserDto = None,  # type: ignore[assignment]
) -> ApiResponse:
    user_id = challenge_service.resolve_user_id(db, current_user)
    members = challenge_service.list_members(db, chal_id=chal_id, user_id=user_id)
    return ApiResponse(
        code=200,
        message="멤버 목록 조회 성공",
        data={"members": [m.model_dump(mode="json") for m in members]},
    )


@router.get("/{chal_id}/promise/me", response_model=ApiResponse)
@require_auth
def get_my_promise(
    chal_id: str,
    db: Session = Depends(get_db),
    current_user: UserDto = None,  # type: ignore[assignment]
) -> ApiResponse:
    user_id = challenge_service.resolve_user_id(db, current_user)
    promise = challenge_service.get_my_promise(db, chal_id=chal_id, user_id=user_id)
    return ApiResponse(
        code=200,
        message="내 약속 조회 성공",
        data=promise.model_dump(mode="json") if promise else None,
    )


@router.put("/{chal_id}/promise/me", response_model=ApiResponse)
@require_auth
def upsert_my_promise(
    chal_id: str,
    body: UpsertPromiseRequest,
    db: Session = Depends(get_db),
    current_user: UserDto = None,  # type: ignore[assignment]
) -> ApiResponse:
    user_id = challenge_service.resolve_user_id(db, current_user)
    promise = challenge_service.upsert_my_promise(
        db,
        chal_id=chal_id,
        user_id=user_id,
        desc=body.desc,
        cert_days=body.cert_days.as_dict(),
    )
    return ApiResponse(
        code=200,
        message="약속이 저장되었습니다.",
        data=promise.model_dump(mode="json"),
    )


@router.get("/{chal_id}/promises", response_model=ApiResponse)
@require_auth
def list_promises(
    chal_id: str,
    db: Session = Depends(get_db),
    current_user: UserDto = None,  # type: ignore[assignment]
) -> ApiResponse:
    user_id = challenge_service.resolve_user_id(db, current_user)
    promises = challenge_service.list_promises(db, chal_id=chal_id, user_id=user_id)
    return ApiResponse(
        code=200,
        message="약속 목록 조회 성공",
        data={"promises": [p.model_dump(mode="json") for p in promises]},
    )


@router.post("/{chal_id}/promise/me/cert/text", response_model=ApiResponse)
@require_auth
def submit_text_cert(
    chal_id: str,
    body: SubmitTextCertRequest,
    db: Session = Depends(get_db),
    current_user: UserDto = None,  # type: ignore[assignment]
) -> ApiResponse:
    user_id = challenge_service.resolve_user_id(db, current_user)
    cert = challenge_service.submit_text_cert(
        db,
        chal_id=chal_id,
        user_id=user_id,
        content=body.content,
    )
    return ApiResponse(
        code=201,
        message="텍스트 인증이 등록되었습니다.",
        data=cert.model_dump(mode="json"),
    )


@router.post("/{chal_id}/promise/me/cert/image", response_model=ApiResponse)
@require_auth
async def submit_image_cert(
    chal_id: str,
    file: UploadFile = File(..., description="이미지 파일"),
    db: Session = Depends(get_db),
    current_user: UserDto = None,  # type: ignore[assignment]
) -> ApiResponse:
    content = await file.read()
    user_id = challenge_service.resolve_user_id(db, current_user)
    cert = challenge_service.submit_file_cert(
        db,
        chal_id=chal_id,
        user_id=user_id,
        auth_tp=AUTH_TP_IMAGE,
        filename=file.filename,
        content=content,
    )
    return ApiResponse(
        code=201,
        message="이미지 인증이 등록되었습니다.",
        data=cert.model_dump(mode="json"),
    )


@router.post("/{chal_id}/promise/me/cert/video", response_model=ApiResponse)
@require_auth
async def submit_video_cert(
    chal_id: str,
    file: UploadFile = File(..., description="비디오 파일"),
    db: Session = Depends(get_db),
    current_user: UserDto = None,  # type: ignore[assignment]
) -> ApiResponse:
    content = await file.read()
    user_id = challenge_service.resolve_user_id(db, current_user)
    cert = challenge_service.submit_file_cert(
        db,
        chal_id=chal_id,
        user_id=user_id,
        auth_tp=AUTH_TP_VIDEO,
        filename=file.filename,
        content=content,
    )
    return ApiResponse(
        code=201,
        message="비디오 인증이 등록되었습니다.",
        data=cert.model_dump(mode="json"),
    )


@router.get(
    "/{chal_id}/certs/file/{auth_tp}/{file_name}",
    include_in_schema=True,
)
@require_auth
def download_cert_file(
    chal_id: str,
    auth_tp: int,
    file_name: str,
    db: Session = Depends(get_db),
    current_user: UserDto = None,  # type: ignore[assignment]
) -> FileResponse:
    user_id = challenge_service.resolve_user_id(db, current_user)
    path = challenge_service.get_cert_file_path(
        db,
        chal_id=chal_id,
        user_id=user_id,
        auth_tp=auth_tp,
        file_name=file_name,
    )
    return FileResponse(path, media_type=guess_media_type(file_name))


@router.get("/{chal_id}/promise/me/certs", response_model=ApiResponse)
@require_auth
def list_my_certs(
    chal_id: str,
    from_date: str | None = Query(None, alias="from"),
    to_date: str | None = Query(None, alias="to"),
    db: Session = Depends(get_db),
    current_user: UserDto = None,  # type: ignore[assignment]
) -> ApiResponse:
    from datetime import date as date_type

    user_id = challenge_service.resolve_user_id(db, current_user)
    parsed_from = date_type.fromisoformat(from_date) if from_date else None
    parsed_to = date_type.fromisoformat(to_date) if to_date else None
    certs = challenge_service.list_my_certs(
        db,
        chal_id=chal_id,
        user_id=user_id,
        from_date=parsed_from,
        to_date=parsed_to,
    )
    return ApiResponse(
        code=200,
        message="인증 이력 조회 성공",
        data={"certs": [c.model_dump(mode="json") for c in certs]},
    )


@router.get("/{chal_id}/certs", response_model=ApiResponse)
@require_auth
def list_all_certs(
    chal_id: str,
    from_date: str | None = Query(None, alias="from"),
    to_date: str | None = Query(None, alias="to"),
    db: Session = Depends(get_db),
    current_user: UserDto = None,  # type: ignore[assignment]
) -> ApiResponse:
    from datetime import date as date_type

    user_id = challenge_service.resolve_user_id(db, current_user)
    parsed_from = date_type.fromisoformat(from_date) if from_date else None
    parsed_to = date_type.fromisoformat(to_date) if to_date else None
    member_certs = challenge_service.list_all_certs(
        db,
        chal_id=chal_id,
        user_id=user_id,
        from_date=parsed_from,
        to_date=parsed_to,
    )
    return ApiResponse(
        code=200,
        message="챌린지 인증 이력 조회 성공",
        data={"member_certs": [item.model_dump(mode="json") for item in member_certs]},
    )


@router.get("/{chal_id}/penalties", response_model=ApiResponse)
@require_auth
def list_penalties(
    chal_id: str,
    db: Session = Depends(get_db),
    current_user: UserDto = None,  # type: ignore[assignment]
) -> ApiResponse:
    user_id = challenge_service.resolve_user_id(db, current_user)
    penalties = challenge_service.list_penalties(db, chal_id=chal_id, user_id=user_id)
    return ApiResponse(
        code=200,
        message="패널티 집계 조회 성공",
        data={"penalties": [p.model_dump(mode="json") for p in penalties]},
    )


@router.get("/{chal_id}/penalties/me", response_model=ApiResponse)
@require_auth
def get_my_penalty(
    chal_id: str,
    db: Session = Depends(get_db),
    current_user: UserDto = None,  # type: ignore[assignment]
) -> ApiResponse:
    user_id = challenge_service.resolve_user_id(db, current_user)
    penalty = challenge_service.get_my_penalty(db, chal_id=chal_id, user_id=user_id)
    return ApiResponse(
        code=200,
        message="내 패널티 조회 성공",
        data=penalty.model_dump(mode="json"),
    )
