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
