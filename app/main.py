from pathlib import Path

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.api.v1.router import router as v1_router
from app.core.config import get_settings
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.exception_handlers import (
    app_error_handler,
    http_exception_handler,
    unhandled_exception_handler,
    validation_error_handler,
)
from app.core.exceptions import AppError
from app.core.favicon import favicon_response
from app.core.home_page import home_html_response

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)
app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)

app.add_middleware(
    ProxyHeadersMiddleware,
    trusted_hosts=settings.proxy_trusted_hosts,
)


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def home() -> HTMLResponse:
    return home_html_response()


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> FileResponse:
    return favicon_response()


assets_dir = Path(__file__).resolve().parent / "assets"
app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

app.include_router(v1_router, prefix="/api/v1")
