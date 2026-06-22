import logging

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.exceptions import AppError
from app.schemas.response import ApiResponse

logger = logging.getLogger(__name__)

UNKNOWN_ERROR_MESSAGE = "Unknown Error"

HTTP_STATUS_MESSAGES: dict[int, str] = {
    400: "Invalid Request",
    401: "Unauthorized",
    403: "Forbidden",
    404: "Not Found",
    405: "Method Not Allowed",
    408: "Request Timeout",
    409: "Conflict",
    429: "Too Many Requests",
    500: "Internal Server Error",
    502: "Bad Gateway",
    503: "Service Unavailable",
}


def _api_error_response(status_code: int, message: str) -> JSONResponse:
    body = ApiResponse(code=status_code, message=message)
    return JSONResponse(
        status_code=status_code,
        content=body.model_dump(exclude_none=True),
    )


async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
    status_code = exc.code if 400 <= exc.code < 600 else 400
    return _api_error_response(status_code, exc.message)


async def http_exception_handler(
    _request: Request,
    exc: StarletteHTTPException,
) -> JSONResponse:
    status_code = exc.status_code
    message = HTTP_STATUS_MESSAGES.get(status_code, UNKNOWN_ERROR_MESSAGE)
    if status_code >= 500:
        logger.error("HTTP %s: %s", status_code, exc.detail)
    return _api_error_response(status_code, message)


async def unhandled_exception_handler(
    _request: Request,
    exc: Exception,
) -> JSONResponse:
    logger.exception("Unhandled exception")
    return _api_error_response(500, UNKNOWN_ERROR_MESSAGE)


def _clean_validation_message(msg: str) -> str:
    prefix = "Value error, "
    if msg.startswith(prefix):
        return msg[len(prefix):]
    return msg


def _format_validation_errors(errors: list[dict]) -> tuple[str, dict[str, str] | None]:
    field_errors: dict[str, str] = {}
    for error in errors:
        loc = error.get("loc", ())
        field = next((str(part) for part in loc if part not in ("body", "query", "path")), None)
        if field is None:
            continue
        field_errors[field] = _clean_validation_message(
            error.get("msg", "유효하지 않은 값입니다.")
        )

    if not field_errors:
        return "요청 값이 올바르지 않습니다.", None

    message = ", ".join(f"{field}: {msg}" for field, msg in field_errors.items())
    return message, field_errors


async def validation_error_handler(
    _request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    message, field_errors = _format_validation_errors(exc.errors())
    body = ApiResponse(code=422, message=message, data=field_errors)
    return JSONResponse(status_code=422, content=body.model_dump(exclude_none=True))
