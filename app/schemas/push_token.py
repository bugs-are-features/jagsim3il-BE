from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.validators import validate_expo_push_token


class RegisterPushTokenRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "expo_push_token": "ExponentPushToken[xxxxxxxxxxxxxxxxxxxxxx]",
                "device_id": "device-uuid-from-client",
                "platform": "ios",
            }
        }
    )

    expo_push_token: str = Field(..., description="Expo Push Token")
    device_id: str | None = Field(None, description="클라이언트 기기 식별자")
    platform: str | None = Field(None, description="ios 또는 android")

    @field_validator("expo_push_token", mode="before")
    @classmethod
    def check_expo_push_token(cls, value: str) -> str:
        return validate_expo_push_token(value)

    @field_validator("platform", mode="before")
    @classmethod
    def check_platform(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip().lower()
        if normalized not in ("ios", "android"):
            raise ValueError("platform은 ios 또는 android여야 합니다.")
        return normalized
