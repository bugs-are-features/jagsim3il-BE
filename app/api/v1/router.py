from fastapi import APIRouter

from app.api.v1.endpoints import challenge, user

router = APIRouter()

router.include_router(user.router)
router.include_router(challenge.router)


@router.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}
