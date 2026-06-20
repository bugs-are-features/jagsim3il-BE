from fastapi.responses import HTMLResponse

from app.core.config import get_settings
from app.core.email_templates import render_web_template


def build_home_html() -> str:
    settings = get_settings()
    return render_web_template(
        "home",
        page_title=settings.app_name,
    )


def home_html_response() -> HTMLResponse:
    return HTMLResponse(
        content=build_home_html(),
        status_code=200,
        media_type="text/html; charset=utf-8",
    )
