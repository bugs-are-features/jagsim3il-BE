from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from sqlalchemy.orm import Session

from app.api.decorators import require_auth
from app.api.deps import get_bearer_token, get_current_user
from app.core.exceptions import AppError
from app.core.network import get_client_ip
from app.core.validators import normalize_email, validate_id, validate_pw
from app.core.reset_password_page import (
    reset_password_form_html_response,
    reset_password_html_response,
)
from app.core.verify_email_page import verify_email_html_response
from app.db.session import get_db
from app.schemas.response import ApiResponse
from app.core.file_storage import guess_media_type
from app.schemas.push_token import RegisterPushTokenRequest
from app.schemas.user import (
    LoginRequest,
    RegisterRequest,
    RequestPasswordResetRequest,
    UpdateProfileRequest,
    UserDto,
)
from app.services import push_token_service, user_service

router = APIRouter(prefix="/user", tags=["user"])


@router.get("/check-id", response_model=ApiResponse)
def check_id(
    id: str = Query(..., description="로그인 ID"),
    db: Session = Depends(get_db),
) -> ApiResponse:
    try:
        login_id = validate_id(id)
    except ValueError as exc:
        raise AppError(422, str(exc)) from exc
    duplicate = user_service.is_id_duplicate(db, login_id)
    return ApiResponse(
        code=200,
        message="ID 중복 확인 완료",
        data={"duplicate": duplicate},
    )


@router.get("/check-email", response_model=ApiResponse)
def check_email(
    email: str = Query(..., description="이메일"),
    db: Session = Depends(get_db),
) -> ApiResponse:
    try:
        normalized_email = normalize_email(email)
    except ValueError as exc:
        raise AppError(422, str(exc)) from exc
    duplicate = user_service.is_email_duplicate(db, normalized_email)
    return ApiResponse(
        code=200,
        message="이메일 중복 확인 완료",
        data={"duplicate": duplicate},
    )


@router.post("/register", response_model=ApiResponse)
def register(body: RegisterRequest, db: Session = Depends(get_db)) -> ApiResponse:
    user_service.register_user(
        db,
        login_id=body.id,
        password=body.pw,
        alias=body.alias,
        email=body.email,
    )
    return ApiResponse(code=201, message="회원가입이 완료되었습니다.\n이메일로 발송된 링크를 클릭해주세요.")


@router.get("/verify-email", response_class=HTMLResponse)
def verify_email(
    token: str | None = Query(None),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    if not token or not token.strip():
        return verify_email_html_response(
            success=False,
            message="인증 토큰이 필요합니다.",
            status_code=422,
        )

    try:
        user_service.verify_email(db, token.strip())
    except AppError as exc:
        status_code = exc.code if 400 <= exc.code < 600 else 400
        return verify_email_html_response(
            success=False,
            message=exc.message,
            status_code=status_code,
        )

    return verify_email_html_response(
        success=True,
        message="이메일 인증이 완료되었습니다.\n로그인할 수 있습니다.",
        status_code=200,
    )


@router.post("/password-reset", response_model=ApiResponse)
def request_password_reset(
    body: RequestPasswordResetRequest,
    db: Session = Depends(get_db),
) -> ApiResponse:
    user_service.request_password_reset(db, body.email)
    return ApiResponse(
        code=200,
        message="가입한 이메일로 비밀번호 재설정 링크가 발송되었습니다.",
    )


@router.get("/reset-password", response_class=HTMLResponse)
def reset_password_form(
    token: str | None = Query(None),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    if not token or not token.strip():
        return reset_password_html_response(
            success=False,
            message="비밀번호 재설정 토큰이 필요합니다.",
            status_code=422,
        )

    try:
        user_service.validate_password_reset_token(db, token.strip())
    except AppError as exc:
        status_code = exc.code if 400 <= exc.code < 600 else 400
        return reset_password_html_response(
            success=False,
            message=exc.message,
            status_code=status_code,
        )

    return reset_password_form_html_response(token=token.strip())


@router.post("/reset-password", response_class=HTMLResponse)
def reset_password(
    token: str | None = Form(None),
    pw: str | None = Form(None),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    if not token or not token.strip():
        return reset_password_html_response(
            success=False,
            message="비밀번호 재설정 토큰이 필요합니다.",
            status_code=422,
        )
    if not pw:
        return reset_password_html_response(
            success=False,
            message="새 비밀번호를 입력해주세요.",
            status_code=422,
        )

    try:
        new_password = validate_pw(pw)
    except ValueError as exc:
        return reset_password_html_response(
            success=False,
            message=str(exc),
            status_code=422,
        )

    try:
        user_service.reset_password_with_token(db, token.strip(), new_password)
    except AppError as exc:
        status_code = exc.code if 400 <= exc.code < 600 else 400
        return reset_password_html_response(
            success=False,
            message=exc.message,
            status_code=status_code,
        )

    return reset_password_html_response(
        success=True,
        message="비밀번호가 변경되었습니다.\n새 비밀번호로 로그인할 수 있습니다.",
        status_code=200,
    )


@router.post("/login", response_model=ApiResponse)
def login(
    body: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> ApiResponse:
    token = user_service.login_user(
        db,
        identifier=body.identifier,
        password=body.pw,
        login_ip=get_client_ip(request),
        login_user_agent=request.headers.get("user-agent", ""),
    )
    return ApiResponse(
        code=200,
        message="로그인되었습니다.",
        data={"token": token},
    )


@router.post("/logout", response_model=ApiResponse)
@require_auth
def logout(
    session_id: str | None = Depends(get_bearer_token),
    db: Session = Depends(get_db),
) -> ApiResponse:
    if not session_id:
        raise AppError(401, "로그인이 필요합니다.")
    user_service.logout_user(db, session_id)
    return ApiResponse(code=200, message="로그아웃되었습니다.")


@router.get("", response_model=ApiResponse)
@require_auth
def get_user(current_user: UserDto) -> ApiResponse:
    return ApiResponse(
        code=200,
        message="유저 정보 조회 성공",
        data=current_user.model_dump(mode="json"),
    )


@router.patch("/profile", response_model=ApiResponse)
@require_auth
def update_profile(
    body: UpdateProfileRequest,
    db: Session = Depends(get_db),
    current_user: UserDto = None,  # type: ignore[assignment]
) -> ApiResponse:
    user = user_service.update_profile_alias(
        db,
        login_id=current_user.id,
        alias=body.alias,
    )
    return ApiResponse(
        code=200,
        message="프로필이 수정되었습니다.",
        data=user.model_dump(mode="json"),
    )


@router.post("/profile/image", response_model=ApiResponse)
@require_auth
async def upload_profile_image(
    file: UploadFile = File(..., description="프로필 이미지"),
    db: Session = Depends(get_db),
    current_user: UserDto = None,  # type: ignore[assignment]
) -> ApiResponse:
    content = await file.read()
    user = user_service.upload_profile_image(
        db,
        login_id=current_user.id,
        filename=file.filename,
        content=content,
    )
    return ApiResponse(
        code=200,
        message="프로필 사진이 등록되었습니다.",
        data=user.model_dump(mode="json"),
    )


@router.get("/profile/image/{file_name}", include_in_schema=True)
def get_profile_image(file_name: str) -> FileResponse:
    path = user_service.get_profile_image_path(file_name)
    return FileResponse(path, media_type=guess_media_type(file_name))


@router.put("/push-token", response_model=ApiResponse)
@require_auth
def register_push_token(
    body: RegisterPushTokenRequest,
    db: Session = Depends(get_db),
    current_user: UserDto = None,  # type: ignore[assignment]
) -> ApiResponse:
    push_token_service.register_push_token(
        db,
        login_id=current_user.id,
        token=body.expo_push_token,
        device_id=body.device_id,
        platform=body.platform,
    )
    return ApiResponse(code=200, message="푸시 토큰이 등록되었습니다.")


@router.delete("/push-token", response_model=ApiResponse)
@require_auth
def unregister_push_token(
    expo_push_token: str = Query(..., description="Expo Push Token"),
    db: Session = Depends(get_db),
    current_user: UserDto = None,  # type: ignore[assignment]
) -> ApiResponse:
    push_token_service.unregister_push_token(
        db,
        login_id=current_user.id,
        token=expo_push_token,
    )
    return ApiResponse(code=200, message="푸시 토큰이 삭제되었습니다.")
