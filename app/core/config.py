from functools import lru_cache
from pathlib import Path
from urllib.parse import quote_plus

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "jagsim3il API Server"
    app_base_url: str = "http://localhost:8080"
    debug: bool = False

    # 인증 첨부파일(이미지/비디오) 저장 루트. 프로젝트 루트 기준 상대 경로 또는 절대 경로.
    upload_dir: str = "db"
    # 서버 디스크 사용률이 이 비율 이상이면 업로드를 거부한다.
    disk_usage_limit: float = 0.80

    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_user: str = "postgres"
    postgres_password: str = "password"
    postgres_db: str = "jagsim3il_db"

    proxy_trusted_hosts: str = "*"

    smtp_enabled: bool = False
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_use_tls: bool = True

    push_enabled: bool = False
    expo_access_token: str = ""

    @property
    def smtp_sender(self) -> str:
        return self.smtp_from or self.smtp_user

    def build_verify_email_url(self, token: str) -> str:
        base = self.app_base_url.rstrip("/")
        return f"{base}/api/v1/user/verify-email?token={token}"

    def build_reset_password_url(self, token: str) -> str:
        base = self.app_base_url.rstrip("/")
        return f"{base}/api/v1/user/reset-password?token={token}"

    def build_profile_image_path(self, stored_name: str) -> str:
        safe_name = Path(stored_name).name
        return f"/api/v1/user/profile/image/{safe_name}"

    def build_public_url(self, path: str) -> str:
        base = self.app_base_url.rstrip("/")
        if path.startswith("/"):
            return f"{base}{path}"
        return f"{base}/{path}"

    @property
    def database_url(self) -> str:
        password = quote_plus(self.postgres_password)
        return (
            f"postgresql+psycopg://{self.postgres_user}:{password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
