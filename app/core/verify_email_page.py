from fastapi.responses import HTMLResponse

from app.core.config import get_settings
from app.core.email_templates import render_web_template


def build_verify_email_html(*, success: bool, message: str) -> str:
    settings = get_settings()
    if success:
        heading = "이메일 인증 완료"
        page_title = f"{settings.app_name} · 이메일 인증 완료"
        header_bg = "#166534"
    else:
        heading = "이메일 인증 실패"
        page_title = f"{settings.app_name} · 이메일 인증 실패"
        header_bg = "#e30000"

    return render_web_template(
        "verify_email_result",
        app_name=settings.app_name,
        page_title=page_title,
        heading=heading,
        message=message,
        header_bg=header_bg,
    )


def verify_email_html_response(
    *,
    success: bool,
    message: str,
    status_code: int,
) -> HTMLResponse:
    return HTMLResponse(
        content=build_verify_email_html(success=success, message=message),
        status_code=status_code,
        media_type="text/html; charset=utf-8",
    )
