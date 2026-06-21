from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.challenge_constants import AuthTp, RequiredYn
from app.core.validators import (
    validate_auth_cd,
    validate_auth_tp,
    validate_auth_yn,
    validate_cert_content,
    validate_challenge_desc,
    validate_challenge_period,
    validate_challenge_title,
    validate_hhmm,
    validate_join_cd,
    validate_penalty_desc,
    validate_promise_desc,
    validate_required_yn,
    validate_yymmdd,
)

ChallengeStatus = Literal["preparing", "active", "ended"]
AuthYn = Literal["Y", "N"]


class AuthSetItem(BaseModel):
    auth_tp: int = Field(..., description="인증 타입 (1: 텍스트, 2: 이미지, 3: 비디오)")
    required: RequiredYn = Field("N", description="필수 여부 (Y: 필수, N: 선택)")

    @field_validator("auth_tp", mode="before")
    @classmethod
    def check_auth_tp(cls, value: int) -> int:
        return validate_auth_tp(value)

    @field_validator("required", mode="before")
    @classmethod
    def check_required(cls, value: str) -> str:
        return validate_required_yn(value)


def _validate_auth_set(items: list[AuthSetItem]) -> list[AuthSetItem]:
    if not items:
        raise ValueError("인증 타입은 최소 1개 이상 설정해야 합니다.")
    seen = [item.auth_tp for item in items]
    if len(seen) != len(set(seen)):
        raise ValueError("인증 타입(auth_tp)은 중복될 수 없습니다.")
    if not any(item.required == "Y" for item in items):
        raise ValueError("필수 인증 방식은 최소 1개 이상 설정해야 합니다.")
    return items


class AuthSetDto(BaseModel):
    auth_tp: AuthTp
    required: RequiredYn


class CertDaysDto(BaseModel):
    mon: bool = False
    tue: bool = False
    wed: bool = False
    thu: bool = False
    fri: bool = False
    sat: bool = False
    sun: bool = False

    @model_validator(mode="after")
    def check_at_least_one_day(self) -> "CertDaysDto":
        if not any(
            (
                self.mon,
                self.tue,
                self.wed,
                self.thu,
                self.fri,
                self.sat,
                self.sun,
            )
        ):
            raise ValueError("인증 요일은 최소 1일 이상 선택해야 합니다.")
        return self

    def as_dict(self) -> dict[str, bool]:
        return self.model_dump()


class CreateChallengeRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "title": "아침 러닝 챌린지",
                "desc": "매일 아침 함께 달려요",
                "auth_set": [
                    {"auth_tp": 1, "required": "N"},
                    {"auth_tp": 2, "required": "Y"},
                ],
            }
        }
    )

    title: str = Field(..., description="챌린지 이름")
    desc: str = Field(..., description="챌린지 설명")
    auth_set: list[AuthSetItem] = Field(
        ..., description="인증 타입 설정 (최소 1개, auth_tp 중복 불가)"
    )

    @field_validator("title", mode="before")
    @classmethod
    def check_title(cls, value: str) -> str:
        return validate_challenge_title(value)

    @field_validator("desc", mode="before")
    @classmethod
    def check_desc(cls, value: str) -> str:
        return validate_challenge_desc(value)

    @field_validator("auth_set", mode="after")
    @classmethod
    def check_auth_set(cls, value: list[AuthSetItem]) -> list[AuthSetItem]:
        return _validate_auth_set(value)


class UpsertAuthSetRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "auth_set": [
                    {"auth_tp": 1, "required": "N"},
                    {"auth_tp": 2, "required": "Y"},
                ],
            }
        }
    )

    auth_set: list[AuthSetItem] = Field(
        ..., description="인증 타입 설정 (최소 1개, auth_tp 중복 불가)"
    )

    @field_validator("auth_set", mode="after")
    @classmethod
    def check_auth_set(cls, value: list[AuthSetItem]) -> list[AuthSetItem]:
        return _validate_auth_set(value)


class StartChallengeRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "start_dt": "260620",
                "start_tm": "0600",
                "end_dt": "260720",
                "end_tm": "2359",
            }
        }
    )

    start_dt: str = Field(..., description="시작 날짜 YYMMDD")
    start_tm: str = Field(..., description="시작 시간 HHMM")
    end_dt: str = Field(..., description="종료 날짜 YYMMDD")
    end_tm: str = Field(..., description="종료 시간 HHMM")

    @field_validator("start_dt", "end_dt", mode="before")
    @classmethod
    def check_date(cls, value: str) -> str:
        return validate_yymmdd(value)

    @field_validator("start_tm", "end_tm", mode="before")
    @classmethod
    def check_time(cls, value: str) -> str:
        return validate_hhmm(value)

    @model_validator(mode="after")
    def check_period(self) -> "StartChallengeRequest":
        validate_challenge_period(
            self.start_dt,
            self.start_tm,
            self.end_dt,
            self.end_tm,
        )
        return self


class UpdateChallengeRequest(BaseModel):
    title: str | None = None
    desc: str | None = None
    penalty_desc: str | None = None

    @field_validator("title", mode="before")
    @classmethod
    def check_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validate_challenge_title(value)

    @field_validator("desc", mode="before")
    @classmethod
    def check_desc(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validate_challenge_desc(value)

    @field_validator("penalty_desc", mode="before")
    @classmethod
    def check_penalty_desc(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validate_penalty_desc(value)


class UpsertJoinInfoRequest(BaseModel):
    auth_yn: AuthYn = Field(..., description="인증 코드 사용 여부")
    auth_cd: str | None = Field(None, description="4자리 숫자 인증 코드")

    @field_validator("auth_yn", mode="before")
    @classmethod
    def check_auth_yn(cls, value: str) -> str:
        return validate_auth_yn(value)

    @field_validator("auth_cd", mode="before")
    @classmethod
    def check_auth_cd(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validate_auth_cd(value)

    @model_validator(mode="after")
    def check_auth_cd_required(self) -> "UpsertJoinInfoRequest":
        if self.auth_yn == "Y" and not self.auth_cd:
            raise ValueError("auth_yn이 Y일 때 auth_cd는 필수입니다.")
        if self.auth_yn == "N":
            self.auth_cd = None
        return self


class JoinChallengeRequest(BaseModel):
    chal_id: str = Field(..., description="챌린지 ID")
    join_cd: str = Field(..., description="가입 코드")
    auth_cd: str | None = Field(None, description="인증 코드")

    @field_validator("join_cd", mode="before")
    @classmethod
    def check_join_cd(cls, value: str) -> str:
        return validate_join_cd(value)

    @field_validator("auth_cd", mode="before")
    @classmethod
    def check_auth_cd(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validate_auth_cd(value)


class UpsertPromiseRequest(BaseModel):
    desc: str = Field(..., description="약속 내용")
    cert_days: CertDaysDto = Field(..., description="인증 요일")

    @field_validator("desc", mode="before")
    @classmethod
    def check_desc(cls, value: str) -> str:
        return validate_promise_desc(value)


class SubmitTextCertRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={"example": {"content": "오늘도 인증 완료!"}}
    )

    content: str = Field(..., description="인증 텍스트 메모")

    @field_validator("content", mode="before")
    @classmethod
    def check_content(cls, value: str) -> str:
        return validate_cert_content(value)


class OwnerBriefDto(BaseModel):
    id: str
    alias: str


class ChallengeDto(BaseModel):
    chal_id: str
    title: str
    desc: str
    penalty_desc: str | None
    start_dt: str | None
    start_tm: str | None
    end_dt: str | None
    end_tm: str | None
    started_at: datetime | None
    created_at: datetime
    status: ChallengeStatus
    owner: OwnerBriefDto
    member_count: int
    auth_set: list[AuthSetDto]
    is_owner: bool
    is_member: bool


class ChallengeSummaryDto(BaseModel):
    chal_id: str
    title: str
    desc: str
    status: ChallengeStatus
    start_dt: str | None
    end_dt: str | None
    member_count: int
    is_owner: bool


class ChallengeLookupDto(BaseModel):
    chal_id: str
    title: str
    desc: str
    status: ChallengeStatus
    owner: OwnerBriefDto
    member_count: int
    auth_yn: AuthYn
    auth_set: list[AuthSetDto]
    is_member: bool
    is_owner: bool


class MemberDto(BaseModel):
    user_id: str
    id: str
    alias: str
    profile_url: str | None = None
    joined_at: datetime


class MemberCertsDto(BaseModel):
    user: MemberDto
    certs: list["CertDto"]


class PromiseDto(BaseModel):
    promise_id: str
    desc: str
    cert_days: CertDaysDto
    created_at: datetime
    updated_at: datetime


class MemberPromiseDto(BaseModel):
    user: OwnerBriefDto
    promise: PromiseDto | None


class CertFileDto(BaseModel):
    name: str  # 업로드 원본 파일명
    size: int  # 바이트
    url: str  # 다운로드 URL
    uploaded_at: datetime


class CertTextDto(BaseModel):
    content: str
    uploaded_at: datetime


class CertDto(BaseModel):
    cert_date: date
    status: Literal["uploaded", "missed"]
    text: CertTextDto | None = None
    image: CertFileDto | None = None
    video: CertFileDto | None = None
    created_at: datetime
    updated_at: datetime


class PenaltySummaryDto(BaseModel):
    user_id: str
    id: str
    alias: str
    missed_count: int
    uploaded_count: int


class JoinInfoDto(BaseModel):
    join_cd: str
    auth_yn: AuthYn
    auth_cd: str | None = None


class JoinResultDto(BaseModel):
    chal_id: str
    joined_at: datetime


class MyPenaltyDto(BaseModel):
    missed_count: int
    uploaded_count: int
    penalty_desc: str | None
