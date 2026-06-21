import mimetypes
import shutil
import uuid
from dataclasses import dataclass
from pathlib import Path

from app.core.challenge_constants import AUTH_TP_IMAGE, AUTH_TP_VIDEO
from app.core.config import get_settings
from app.core.exceptions import AppError

# 허용 확장자 (소문자, 점 제외)
IMAGE_EXTENSIONS: frozenset[str] = frozenset({"jpg", "jpeg", "png", "gif", "webp"})
VIDEO_EXTENSIONS: frozenset[str] = frozenset({"mp4", "mov", "webm"})

# 타입별 최대 용량
IMAGE_MAX_BYTES = 10 * 1024 * 1024  # 10MB
VIDEO_MAX_BYTES = 90 * 1024 * 1024  # 90MB

# 디스크 용량 부족 시 사용할 응답 코드(사유는 노출하지 않고 코드로만 구분)
STORAGE_FULL_CODE = 507

_IMAGE_DIR = "images"
_VIDEO_DIR = "videos"
_PROFILE_DIR = "profiles"

PROFILE_MAX_BYTES = 5 * 1024 * 1024  # 5MB


@dataclass(frozen=True)
class SavedFile:
    stored_name: str  # 실제 저장 파일명 (uuid4 + 확장자)
    original_name: str  # 업로드 원본 파일명 (DB 기록용)
    size: int  # 바이트


def _category_config(auth_tp: int) -> tuple[str, frozenset[str], int]:
    if auth_tp == AUTH_TP_IMAGE:
        return _IMAGE_DIR, IMAGE_EXTENSIONS, IMAGE_MAX_BYTES
    if auth_tp == AUTH_TP_VIDEO:
        return _VIDEO_DIR, VIDEO_EXTENSIONS, VIDEO_MAX_BYTES
    raise AppError(400, "파일 업로드가 지원되지 않는 인증 타입입니다.")


def get_storage_root() -> Path:
    raw = get_settings().upload_dir
    path = Path(raw)
    if not path.is_absolute():
        # app/core/file_storage.py -> app/core -> app -> 프로젝트 루트
        project_root = Path(__file__).resolve().parents[2]
        path = project_root / path
    return path


def _category_dir(auth_tp: int) -> Path:
    sub, _, _ = _category_config(auth_tp)
    directory = get_storage_root() / sub
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def check_disk_capacity() -> None:
    """서버 디스크 사용률이 한계 이상이면 업로드를 거부한다.

    사유 메시지는 노출하지 않고 코드(STORAGE_FULL_CODE)로만 구분한다.
    """
    root = get_storage_root()
    root.mkdir(parents=True, exist_ok=True)
    usage = shutil.disk_usage(root)
    if usage.total <= 0:
        return
    if usage.used / usage.total >= get_settings().disk_usage_limit:
        raise AppError(STORAGE_FULL_CODE, "요청을 처리할 수 없습니다.")


def _extract_extension(filename: str | None) -> str:
    if not filename:
        raise AppError(400, "파일 이름이 올바르지 않습니다.")
    ext = Path(filename).suffix.lower().lstrip(".")
    if not ext:
        raise AppError(400, "파일 확장자를 확인할 수 없습니다.")
    return ext


def _check_image_magic(header: bytes) -> bool:
    if header.startswith(b"\xff\xd8\xff"):  # JPEG
        return True
    if header.startswith(b"\x89PNG\r\n\x1a\n"):  # PNG
        return True
    if header.startswith((b"GIF87a", b"GIF89a")):  # GIF
        return True
    if header[0:4] == b"RIFF" and header[8:12] == b"WEBP":  # WEBP
        return True
    return False


def _check_video_magic(header: bytes) -> bool:
    if header[4:8] == b"ftyp":  # MP4 / MOV (ISO Base Media)
        return True
    if header.startswith(b"\x1a\x45\xdf\xa3"):  # Matroska / WEBM
        return True
    if header[0:4] == b"RIFF" and header[8:12] == b"AVI ":  # AVI (혹시 모를 대비)
        return True
    return False


def _check_magic(auth_tp: int, header: bytes) -> bool:
    if auth_tp == AUTH_TP_IMAGE:
        return _check_image_magic(header)
    if auth_tp == AUTH_TP_VIDEO:
        return _check_video_magic(header)
    return False


def save_upload(auth_tp: int, *, filename: str | None, content: bytes) -> SavedFile:
    """업로드 바이트를 검증하고 uuid4 파일명으로 저장한다.

    검증 순서: 디스크 용량 -> 확장자 -> 용량 -> 매직 헤더.
    """
    check_disk_capacity()

    sub, allowed_exts, max_bytes = _category_config(auth_tp)
    ext = _extract_extension(filename)
    if ext not in allowed_exts:
        raise AppError(
            400,
            f"허용되지 않는 확장자입니다. 가능: {', '.join(sorted(allowed_exts))}",
        )

    size = len(content)
    if size == 0:
        raise AppError(400, "빈 파일은 업로드할 수 없습니다.")
    if size > max_bytes:
        raise AppError(413, f"파일 용량은 최대 {max_bytes // (1024 * 1024)}MB까지 가능합니다.")

    if not _check_magic(auth_tp, content[:16]):
        raise AppError(400, "파일 형식이 확장자와 일치하지 않습니다.")

    stored_name = f"{uuid.uuid4().hex}.{ext}"
    target = _category_dir(auth_tp) / stored_name
    target.write_bytes(content)

    return SavedFile(
        stored_name=stored_name,
        original_name=Path(filename or stored_name).name,
        size=size,
    )


def resolve_file_path(auth_tp: int, stored_name: str) -> Path:
    # 경로 조작 방지: 파일명만 허용
    safe_name = Path(stored_name).name
    if safe_name != stored_name:
        raise AppError(404, "파일을 찾을 수 없습니다.")
    path = _category_dir(auth_tp) / safe_name
    if not path.is_file():
        raise AppError(404, "파일을 찾을 수 없습니다.")
    return path


def guess_media_type(stored_name: str) -> str:
    media_type, _ = mimetypes.guess_type(stored_name)
    return media_type or "application/octet-stream"


def delete_file(auth_tp: int, stored_name: str | None) -> None:
    if not stored_name:
        return
    safe_name = Path(stored_name).name
    path = _category_dir(auth_tp) / safe_name
    path.unlink(missing_ok=True)


def _profile_dir() -> Path:
    directory = get_storage_root() / _PROFILE_DIR
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def save_profile_image(*, filename: str | None, content: bytes) -> SavedFile:
    """프로필 이미지를 검증하고 uuid4 파일명으로 저장한다."""
    check_disk_capacity()

    ext = _extract_extension(filename)
    if ext not in IMAGE_EXTENSIONS:
        raise AppError(
            400,
            f"허용되지 않는 확장자입니다. 가능: {', '.join(sorted(IMAGE_EXTENSIONS))}",
        )

    size = len(content)
    if size == 0:
        raise AppError(400, "빈 파일은 업로드할 수 없습니다.")
    if size > PROFILE_MAX_BYTES:
        raise AppError(
            413,
            f"프로필 이미지 용량은 최대 {PROFILE_MAX_BYTES // (1024 * 1024)}MB까지 가능합니다.",
        )

    if not _check_image_magic(content[:16]):
        raise AppError(400, "파일 형식이 확장자와 일치하지 않습니다.")

    stored_name = f"{uuid.uuid4().hex}.{ext}"
    target = _profile_dir() / stored_name
    target.write_bytes(content)

    return SavedFile(
        stored_name=stored_name,
        original_name=Path(filename or stored_name).name,
        size=size,
    )


def resolve_profile_path(stored_name: str) -> Path:
    safe_name = Path(stored_name).name
    if safe_name != stored_name:
        raise AppError(404, "파일을 찾을 수 없습니다.")
    path = _profile_dir() / safe_name
    if not path.is_file():
        raise AppError(404, "파일을 찾을 수 없습니다.")
    return path


def delete_profile_file(stored_name: str | None) -> None:
    if not stored_name:
        return
    safe_name = Path(stored_name).name
    path = _profile_dir() / safe_name
    path.unlink(missing_ok=True)
