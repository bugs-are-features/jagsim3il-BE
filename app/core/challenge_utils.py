import secrets
from datetime import date, datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from app.models.challenge import Chal, ChalPromise

KST = ZoneInfo("Asia/Seoul")
ChallengeStatus = Literal["preparing", "active", "ended"]

JOIN_CD_CHARS = "ABCDEFGHJKMNPQRSTUVWXYZabcdefghjkmnpqrstuvwxyz23456789"
WEEKDAY_FIELDS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def now_kst() -> datetime:
    return datetime.now(KST)


def today_kst() -> date:
    return now_kst().date()


def parse_yymmdd_hhmm(yymmdd: str, hhmm: str) -> datetime:
    year = 2000 + int(yymmdd[0:2])
    month = int(yymmdd[2:4])
    day = int(yymmdd[4:6])
    hour = int(hhmm[0:2])
    minute = int(hhmm[2:4])
    return datetime(year, month, day, hour, minute, tzinfo=KST)


def format_yymmdd_hhmm(dt: datetime) -> tuple[str, str]:
    yymmdd = f"{dt.year % 100:02d}{dt.month:02d}{dt.day:02d}"
    hhmm = f"{dt.hour:02d}{dt.minute:02d}"
    return yymmdd, hhmm


def get_start_datetime(challenge: Chal) -> datetime | None:
    if not challenge.start_dt or not challenge.start_tm:
        return None
    return parse_yymmdd_hhmm(challenge.start_dt, challenge.start_tm)


def get_end_datetime(challenge: Chal) -> datetime | None:
    if not challenge.end_dt or not challenge.end_tm:
        return None
    return parse_yymmdd_hhmm(challenge.end_dt, challenge.end_tm)


def get_challenge_status(challenge: Chal, *, at: datetime | None = None) -> ChallengeStatus:
    current = at or now_kst()
    end_at = get_end_datetime(challenge)
    if end_at and current > end_at:
        return "ended"
    if challenge.started_at is not None:
        return "active"
    return "preparing"


def generate_join_cd() -> str:
    return "".join(secrets.choice(JOIN_CD_CHARS) for _ in range(4))


def cert_days_from_promise(promise: ChalPromise) -> dict[str, bool]:
    return {
        "mon": promise.cert_mon,
        "tue": promise.cert_tue,
        "wed": promise.cert_wed,
        "thu": promise.cert_thu,
        "fri": promise.cert_fri,
        "sat": promise.cert_sat,
        "sun": promise.cert_sun,
    }


def apply_cert_days_to_promise(promise: ChalPromise, cert_days: dict[str, bool]) -> None:
    promise.cert_mon = cert_days["mon"]
    promise.cert_tue = cert_days["tue"]
    promise.cert_wed = cert_days["wed"]
    promise.cert_thu = cert_days["thu"]
    promise.cert_fri = cert_days["fri"]
    promise.cert_sat = cert_days["sat"]
    promise.cert_sun = cert_days["sun"]


def weekday_key(d: date) -> str:
    return WEEKDAY_FIELDS[d.weekday()]


def is_cert_day(promise: ChalPromise, d: date) -> bool:
    return cert_days_from_promise(promise)[weekday_key(d)]


def iter_dates_inclusive(start: date, end: date):
    current = start
    while current <= end:
        yield current
        current += timedelta(days=1)


def get_cert_evaluation_end_date(challenge: Chal) -> date | None:
    """패널티·인증 집계에 포함할 마지막 날짜(KST). 진행 중이면 어제까지."""
    if not challenge.end_dt or not challenge.end_tm:
        return None
    end_date = parse_yymmdd_hhmm(challenge.end_dt, challenge.end_tm).date()
    if get_challenge_status(challenge) == "ended":
        return end_date
    return min(end_date, today_kst() - timedelta(days=1))


def compute_cert_counts(
    challenge: Chal,
    promise: ChalPromise,
    uploaded_dates: set[date],
) -> tuple[int, int]:
    """
    약속 인증 요일마다 챌린지 기간 내 참여 여부를 계산합니다.
    Returns: (missed_count, uploaded_count)
    """
    if not challenge.start_dt or not challenge.start_tm:
        return 0, 0

    start_date = parse_yymmdd_hhmm(challenge.start_dt, challenge.start_tm).date()
    eval_end_date = get_cert_evaluation_end_date(challenge)
    if eval_end_date is None or eval_end_date < start_date:
        return 0, 0

    missed_count = 0
    uploaded_count = 0
    for cert_date in iter_dates_inclusive(start_date, eval_end_date):
        if not is_cert_day(promise, cert_date):
            continue
        if cert_date in uploaded_dates:
            uploaded_count += 1
        else:
            missed_count += 1
    return missed_count, uploaded_count
