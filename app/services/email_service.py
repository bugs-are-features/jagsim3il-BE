import logging
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from app.core.config import get_settings
from app.core.email_templates import render_email_template
from app.core.exceptions import AppError

logger = logging.getLogger(__name__)


def _build_verification_plain_text(*, verify_url: str) -> str:
    return (
        "회원가입을 완료하려면 아래 링크를 클릭해주세요.\n\n"
        f"{verify_url}\n\n"
        "링크는 24시간 동안 유효합니다."
    )


def _build_password_reset_plain_text(*, reset_url: str) -> str:
    return (
        "비밀번호를 재설정하려면 아래 링크를 클릭해주세요.\n\n"
        f"{reset_url}\n\n"
        "링크는 10분 동안 유효합니다."
    )


def send_verification_email(*, to_email: str, verify_url: str, alias: str) -> None:
    settings = get_settings()
    subject = f"[{settings.app_name}] 이메일 인증"
    html_body = render_email_template(
        "verification",
        app_name=settings.app_name,
        alias=alias,
        verify_url=verify_url,
    )
    plain_body = _build_verification_plain_text(verify_url=verify_url)

    if not settings.smtp_enabled:
        if settings.debug:
            logger.warning(
                "SMTP 비활성화 — 인증 링크 (debug): to=%s url=%s",
                to_email,
                verify_url,
            )
            return
        raise AppError(500, "이메일 발송 설정이 되어 있지 않습니다.")

    message = MIMEMultipart("alternative")
    message["Subject"] = subject
    message["From"] = settings.smtp_sender
    message["To"] = to_email
    message.attach(MIMEText(plain_body, "plain", "utf-8"))
    message.attach(MIMEText(html_body, "html", "utf-8"))

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=30) as server:
            if settings.smtp_use_tls:
                server.starttls()
            server.login(settings.smtp_user, settings.smtp_password)
            server.sendmail(settings.smtp_sender, [to_email], message.as_string())
    except smtplib.SMTPException as exc:
        logger.exception("SMTP send failed")
        raise AppError(500, "인증 메일 발송에 실패했습니다.") from exc


def send_password_reset_email(*, to_email: str, reset_url: str, alias: str) -> None:
    settings = get_settings()
    subject = f"[{settings.app_name}] 비밀번호 재설정"
    html_body = render_email_template(
        "password_reset",
        app_name=settings.app_name,
        alias=alias,
        reset_url=reset_url,
    )
    plain_body = _build_password_reset_plain_text(reset_url=reset_url)

    if not settings.smtp_enabled:
        if settings.debug:
            logger.warning(
                "SMTP 비활성화 — 비밀번호 재설정 링크 (debug): to=%s url=%s",
                to_email,
                reset_url,
            )
            return
        raise AppError(500, "이메일 발송 설정이 되어 있지 않습니다.")

    message = MIMEMultipart("alternative")
    message["Subject"] = subject
    message["From"] = settings.smtp_sender
    message["To"] = to_email
    message.attach(MIMEText(plain_body, "plain", "utf-8"))
    message.attach(MIMEText(html_body, "html", "utf-8"))

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=30) as server:
            if settings.smtp_use_tls:
                server.starttls()
            server.login(settings.smtp_user, settings.smtp_password)
            server.sendmail(settings.smtp_sender, [to_email], message.as_string())
    except smtplib.SMTPException as exc:
        logger.exception("SMTP send failed")
        raise AppError(500, "비밀번호 재설정 메일 발송에 실패했습니다.") from exc
