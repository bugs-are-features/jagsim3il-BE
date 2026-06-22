import re

from email_validator import EmailNotValidError, validate_email

ID_PATTERN = re.compile(r"^[a-zA-Z0-9\-_.]{4,20}$")
PW_PATTERN = re.compile(r"^[a-zA-Z0-9!@#$%^&*]{8,32}$")
PW_ALNUM_PATTERN = re.compile(r"[a-zA-Z0-9]")
PW_SYMBOL_PATTERN = re.compile(r"[!@#$%^&*]")

ID_MIN_LENGTH = 4
ID_MAX_LENGTH = 20
PW_MIN_LENGTH = 8
PW_MAX_LENGTH = 32
ALIAS_MIN_LENGTH = 2
ALIAS_MAX_LENGTH = 12
EMAIL_MAX_LENGTH = 50


def validate_id(value: str) -> str:
    normalized = value.strip()
    if not ID_PATTERN.fullmatch(normalized):
        raise ValueError(
            f"ID는 {ID_MIN_LENGTH}~{ID_MAX_LENGTH}자이며 "
            "영문, 숫자, -, _, . 만 사용할 수 있습니다."
        )
    return normalized


def validate_pw(value: str) -> str:
    if not PW_PATTERN.fullmatch(value):
        raise ValueError(
            f"비밀번호는 {PW_MIN_LENGTH}~{PW_MAX_LENGTH}자이며 "
            "영문, 숫자, !@#$%^&* 만 사용할 수 있습니다."
        )
    if not PW_ALNUM_PATTERN.search(value) or not PW_SYMBOL_PATTERN.search(value):
        raise ValueError(
            f"비밀번호는 {PW_MIN_LENGTH}~{PW_MAX_LENGTH}자이며 "
            "영문·숫자와 기호(!@#$%^&*)를 모두 포함해야 합니다."
        )
    return value


def validate_alias(value: str) -> str:
    normalized = value.strip()
    if not ALIAS_MIN_LENGTH <= len(normalized) <= ALIAS_MAX_LENGTH:
        raise ValueError(
            f"닉네임은 {ALIAS_MIN_LENGTH}~{ALIAS_MAX_LENGTH}자여야 합니다."
        )
    return normalized


def normalize_email(value: str) -> str:
    normalized = value.strip()
    try:
        result = validate_email(normalized, check_deliverability=False)
        normalized = result.normalized
    except EmailNotValidError as exc:
        raise ValueError("이메일 형식이 올바르지 않습니다.") from exc

    if len(normalized) > EMAIL_MAX_LENGTH:
        raise ValueError(f"이메일은 {EMAIL_MAX_LENGTH}자 이하여야 합니다.")
    return normalized


def validate_login_identifier(value: str) -> str:
    normalized = value.strip()
    if not normalized:
        raise ValueError("로그인 ID 또는 이메일은 필수입니다.")
    if "@" in normalized:
        return normalize_email(normalized)
    return validate_id(normalized)


CHALLENGE_TITLE_MIN_LENGTH = 1
CHALLENGE_TITLE_MAX_LENGTH = 20
CHALLENGE_DESC_MAX_LENGTH = 255
CHALLENGE_PENALTY_DESC_MAX_LENGTH = 255
CHALLENGE_CERT_CONTENT_MAX_LENGTH = 500

JOIN_CD_PATTERN = re.compile(r"^[ABCDEFGHJKMNPQRSTUVWXYZabcdefghjkmnpqrstuvwxyz23456789]{4}$")
AUTH_CD_PATTERN = re.compile(r"^\d{4}$")
YYMMDD_PATTERN = re.compile(r"^\d{6}$")
HHMM_PATTERN = re.compile(r"^([01]\d|2[0-3])[0-5]\d$")


def validate_challenge_title(value: str) -> str:
    normalized = value.strip()
    if not CHALLENGE_TITLE_MIN_LENGTH <= len(normalized) <= CHALLENGE_TITLE_MAX_LENGTH:
        raise ValueError(
            f"챌린지 이름은 {CHALLENGE_TITLE_MIN_LENGTH}~{CHALLENGE_TITLE_MAX_LENGTH}자여야 합니다."
        )
    return normalized


def validate_challenge_desc(value: str) -> str:
    normalized = value.strip()
    if not normalized:
        raise ValueError("챌린지 설명은 필수입니다.")
    if len(normalized) > CHALLENGE_DESC_MAX_LENGTH:
        raise ValueError(f"챌린지 설명은 {CHALLENGE_DESC_MAX_LENGTH}자 이하여야 합니다.")
    return normalized


def validate_penalty_desc(value: str) -> str:
    normalized = value.strip()
    if not normalized:
        raise ValueError("패널티 설명은 필수입니다.")
    if len(normalized) > CHALLENGE_PENALTY_DESC_MAX_LENGTH:
        raise ValueError(
            f"패널티 설명은 {CHALLENGE_PENALTY_DESC_MAX_LENGTH}자 이하여야 합니다."
        )
    return normalized


def validate_promise_desc(value: str) -> str:
    normalized = value.strip()
    if not normalized:
        raise ValueError("약속 내용은 필수입니다.")
    if len(normalized) > CHALLENGE_DESC_MAX_LENGTH:
        raise ValueError(f"약속 내용은 {CHALLENGE_DESC_MAX_LENGTH}자 이하여야 합니다.")
    return normalized


def validate_cert_content(value: str) -> str:
    normalized = value.strip()
    if not normalized:
        raise ValueError("인증 내용은 필수입니다.")
    if len(normalized) > CHALLENGE_CERT_CONTENT_MAX_LENGTH:
        raise ValueError(
            f"인증 내용은 {CHALLENGE_CERT_CONTENT_MAX_LENGTH}자 이하여야 합니다."
        )
    return normalized


def validate_yymmdd(value: str) -> str:
    normalized = value.strip()
    if not YYMMDD_PATTERN.fullmatch(normalized):
        raise ValueError("날짜는 YYMMDD 형식의 6자리 숫자여야 합니다.")
    month = int(normalized[2:4])
    day = int(normalized[4:6])
    if not 1 <= month <= 12:
        raise ValueError("유효하지 않은 날짜입니다.")
    if not 1 <= day <= 31:
        raise ValueError("유효하지 않은 날짜입니다.")
    return normalized


def validate_hhmm(value: str) -> str:
    normalized = value.strip()
    if not HHMM_PATTERN.fullmatch(normalized):
        raise ValueError("시간은 HHMM 형식의 4자리 숫자여야 합니다.")
    return normalized


def validate_join_cd(value: str) -> str:
    normalized = value.strip()
    if not JOIN_CD_PATTERN.fullmatch(normalized):
        raise ValueError("가입 코드 형식이 올바르지 않습니다.")
    return normalized


def validate_auth_cd(value: str) -> str:
    normalized = value.strip()
    if not AUTH_CD_PATTERN.fullmatch(normalized):
        raise ValueError("인증 코드는 4자리 숫자여야 합니다.")
    return normalized


def validate_auth_yn(value: str) -> str:
    normalized = value.strip().upper()
    if normalized not in ("Y", "N"):
        raise ValueError("auth_yn은 Y 또는 N이어야 합니다.")
    return normalized


def validate_auth_tp(value: int) -> int:
    from app.core.challenge_constants import AUTH_TYPES

    try:
        normalized = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("auth_tp는 1, 2, 3 중 하나여야 합니다.") from exc
    if normalized not in AUTH_TYPES:
        raise ValueError("auth_tp는 1(텍스트), 2(이미지), 3(비디오) 중 하나여야 합니다.")
    return normalized


def validate_required_yn(value: str) -> str:
    normalized = str(value).strip().upper()
    if normalized not in ("Y", "N"):
        raise ValueError("required는 Y 또는 N이어야 합니다.")
    return normalized


def validate_cert_days(value: dict[str, bool]) -> dict[str, bool]:
    required_keys = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
    if set(value.keys()) != set(required_keys):
        raise ValueError("cert_days는 mon~sun 7개 요일 키를 모두 포함해야 합니다.")
    normalized = {key: bool(value[key]) for key in required_keys}
    if not any(normalized.values()):
        raise ValueError("인증 요일은 최소 1일 이상 선택해야 합니다.")
    return normalized


def validate_challenge_period(
    start_dt: str,
    start_tm: str,
    end_dt: str,
    end_tm: str,
) -> None:
    from app.core.challenge_utils import now_kst, parse_yymmdd_hhmm

    start_at = parse_yymmdd_hhmm(start_dt, start_tm)
    end_at = parse_yymmdd_hhmm(end_dt, end_tm)
    if end_at <= start_at:
        raise ValueError("종료 일시는 시작 일시 이후여야 합니다.")
    if end_at < now_kst():
        raise ValueError("종료 일시는 현재 시간 이후여야 합니다.")


EXPO_PUSH_TOKEN_PATTERN = re.compile(
    r"^(ExponentPushToken|ExpoPushToken)\[[A-Za-z0-9_-]+\]$"
)


def validate_expo_push_token(value: str) -> str:
    normalized = value.strip()
    if not EXPO_PUSH_TOKEN_PATTERN.fullmatch(normalized):
        raise ValueError(
            "Expo Push Token 형식이 올바르지 않습니다. "
            "ExponentPushToken[...] 또는 ExpoPushToken[...] 형태여야 합니다."
        )
    return normalized

