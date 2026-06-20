from fastapi.responses import HTMLResponse

from app.core.config import get_settings
from app.core.email_templates import render_web_template


def build_reset_password_result_html(*, success: bool, message: str) -> str:
    settings = get_settings()
    if success:
        heading = "비밀번호 변경 완료"
        page_title = f"{settings.app_name} · 비밀번호 변경 완료"
        header_bg = "#166534"
    else:
        heading = "비밀번호 변경 실패"
        page_title = f"{settings.app_name} · 비밀번호 변경 실패"
        header_bg = "#991b1b"

    return render_web_template(
        "verify_email_result",
        app_name=settings.app_name,
        page_title=page_title,
        heading=heading,
        message=message,
        header_bg=header_bg,
    )


def build_reset_password_form_html(*, token: str) -> str:
    settings = get_settings()
    form_action = f"{settings.app_base_url.rstrip('/')}/api/v1/user/reset-password"
    return render_web_template(
        "reset_password_form",
        app_name=settings.app_name,
        page_title=f"{settings.app_name} · 비밀번호 재설정",
        token=token,
        form_action=form_action,
    )


def reset_password_html_response(
    *,
    success: bool,
    message: str,
    status_code: int,
) -> HTMLResponse:
    return HTMLResponse(
        content=build_reset_password_result_html(success=success, message=message),
        status_code=status_code,
        media_type="text/html; charset=utf-8",
    )


def reset_password_form_html_response(*, token: str) -> HTMLResponse:
    return HTMLResponse(
        content=build_reset_password_form_html(token=token),
        status_code=200,
        media_type="text/html; charset=utf-8",
    )
