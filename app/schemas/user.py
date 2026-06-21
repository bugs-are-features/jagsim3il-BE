from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.validators import (
    normalize_email,
    validate_alias,
    validate_id,
    validate_login_identifier,
    validate_pw,
)


class RegisterRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id": "user01",
                "pw": "pass1234!",
                "alias": "닉네임",
                "email": "user01@example.com",
            }
        }
    )

    id: str = Field(..., description="로그인 ID")
    pw: str = Field(..., description="로그인 비밀번호")
    alias: str = Field(..., description="닉네임")
    email: str = Field(..., description="이메일")

    @field_validator("id", mode="before")
    @classmethod
    def check_id(cls, value: str) -> str:
        return validate_id(value)

    @field_validator("pw", mode="before")
    @classmethod
    def check_pw(cls, value: str) -> str:
        return validate_pw(value)

    @field_validator("alias", mode="before")
    @classmethod
    def check_alias(cls, value: str) -> str:
        return validate_alias(value)

    @field_validator("email", mode="before")
    @classmethod
    def check_email(cls, value: str) -> str:
        return normalize_email(value)


class LoginRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "identifier": "user01",
                "pw": "pass1234!",
            }
        }
    )

    identifier: str = Field(..., description="로그인 ID 또는 이메일")
    pw: str = Field(..., description="로그인 비밀번호")

    @field_validator("identifier", mode="before")
    @classmethod
    def check_identifier(cls, value: str) -> str:
        return validate_login_identifier(value)

    @field_validator("pw", mode="before")
    @classmethod
    def check_pw(cls, value: str) -> str:
        return validate_pw(value)


class RequestPasswordResetRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "email": "user01@example.com",
            }
        }
    )

    email: str = Field(..., description="비밀번호를 재설정할 계정 이메일")

    @field_validator("email", mode="before")
    @classmethod
    def check_email(cls, value: str) -> str:
        return normalize_email(value)


class UpdateProfileRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "alias": "새닉네임",
            }
        }
    )

    alias: str = Field(..., description="닉네임")

    @field_validator("alias", mode="before")
    @classmethod
    def check_alias(cls, value: str) -> str:
        return validate_alias(value)


class UserDto(BaseModel):
    id: str
    alias: str
    profile_url: str | None = None
    created_at: datetime
