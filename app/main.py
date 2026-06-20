from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.api.v1.router import router as v1_router
from app.core.config import get_settings
from app.core.exception_handlers import app_error_handler, validation_error_handler
from app.core.exceptions import AppError

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)

app.add_middleware(
    ProxyHeadersMiddleware,
    trusted_hosts=settings.proxy_trusted_hosts,
)

app.include_router(v1_router, prefix="/api/v1")
