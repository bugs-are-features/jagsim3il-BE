import json
import logging
import urllib.error
import urllib.request
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.push_token import PushToken

logger = logging.getLogger(__name__)

EXPO_PUSH_URL = "https://exp.host/--/api/v2/push/send"
INVALID_TOKEN_ERRORS = frozenset({"DeviceNotRegistered", "InvalidCredentials"})


def _build_message(
    *,
    token: str,
    title: str,
    body: str,
    data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    message: dict[str, Any] = {
        "to": token,
        "title": title,
        "body": body,
        "sound": "default",
    }
    if data:
        message["data"] = data
    return message


def _send_to_expo(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not messages:
        return []

    settings = get_settings()
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    if settings.expo_access_token:
        headers["Authorization"] = f"Bearer {settings.expo_access_token}"

    request = urllib.request.Request(
        EXPO_PUSH_URL,
        data=json.dumps(messages).encode("utf-8"),
        headers=headers,
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        logger.error("Expo push HTTP error: status=%s body=%s", exc.code, body)
        return []
    except urllib.error.URLError as exc:
        logger.exception("Expo push request failed")
        return []

    tickets = payload.get("data")
    if not isinstance(tickets, list):
        logger.error("Unexpected Expo push response: %s", payload)
        return []
    return tickets


def _remove_invalid_tokens(db: Session, tickets: list[dict[str, Any]], tokens: list[str]) -> None:
    invalid_tokens: set[str] = set()
    for ticket, token in zip(tickets, tokens, strict=False):
        if ticket.get("status") != "error":
            continue
        details = ticket.get("details") or {}
        error_code = details.get("error")
        if error_code in INVALID_TOKEN_ERRORS:
            invalid_tokens.add(token)

    if not invalid_tokens:
        return

    db.execute(delete(PushToken).where(PushToken.token.in_(invalid_tokens)))
    db.commit()
    logger.info("Removed %d invalid push token(s)", len(invalid_tokens))


def send_push_to_tokens(
    db: Session,
    *,
    tokens: list[str],
    title: str,
    body: str,
    data: dict[str, Any] | None = None,
) -> None:
    if not tokens:
        return

    settings = get_settings()
    if not settings.push_enabled:
        if settings.debug:
            logger.warning(
                "Push 비활성화 — debug: tokens=%d title=%s body=%s data=%s",
                len(tokens),
                title,
                body,
                data,
            )
        return

    messages = [
        _build_message(token=token, title=title, body=body, data=data)
        for token in tokens
    ]

    batch_size = 100
    for start in range(0, len(messages), batch_size):
        batch_messages = messages[start : start + batch_size]
        batch_tokens = tokens[start : start + batch_size]
        tickets = _send_to_expo(batch_messages)
        if tickets:
            _remove_invalid_tokens(db, tickets, batch_tokens)


def get_tokens_for_users(db: Session, user_ids: list[str]) -> list[str]:
    if not user_ids:
        return []
    rows = db.scalars(
        select(PushToken.token).where(PushToken.user_id.in_(user_ids))
    ).all()
    return list(dict.fromkeys(rows))


def send_push_to_users(
    db: Session,
    *,
    user_ids: list[str],
    title: str,
    body: str,
    data: dict[str, Any] | None = None,
    exclude_user_ids: list[str] | None = None,
) -> None:
    exclude = set(exclude_user_ids or [])
    target_ids = [user_id for user_id in user_ids if user_id not in exclude]
    tokens = get_tokens_for_users(db, target_ids)
    send_push_to_tokens(db, tokens=tokens, title=title, body=body, data=data)
