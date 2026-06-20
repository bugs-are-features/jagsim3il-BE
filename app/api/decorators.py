import inspect
from collections.abc import Callable
from functools import wraps
from typing import Any

from fastapi import Depends

from app.api.deps import get_current_user
from app.schemas.user import UserDto


def require_auth[**P](func: Callable[P, Any]) -> Callable[..., Any]:
    """로그인이 필요한 API에 공통 적용하는 인증 데코레이터."""
    sig = inspect.signature(func)
    func_needs_current_user = "current_user" in sig.parameters
    params = [p for p in sig.parameters.values() if p.name != "current_user"]
    current_user_param = inspect.Parameter(
        "current_user",
        inspect.Parameter.KEYWORD_ONLY,
        default=Depends(get_current_user),
        annotation=UserDto,
    )
    new_sig = sig.replace(parameters=[*params, current_user_param])

    if inspect.iscoroutinefunction(func):

        @wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            if not func_needs_current_user:
                kwargs.pop("current_user", None)
            return await func(*args, **kwargs)

        async_wrapper.__signature__ = new_sig  # type: ignore[attr-defined]
        return async_wrapper

    @wraps(func)
    def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
        if not func_needs_current_user:
            kwargs.pop("current_user", None)
        return func(*args, **kwargs)

    sync_wrapper.__signature__ = new_sig  # type: ignore[attr-defined]
    return sync_wrapper
