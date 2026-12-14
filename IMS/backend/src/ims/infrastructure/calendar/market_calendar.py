"""TWSE/TPEX (Asia/Taipei) and NYSE/NASDAQ (America/New_York with DST) Market Calendar."""

from __future__ import annotations

from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

from ims.domain.models.core import MarketSession

TZ_TAIPEI = ZoneInfo("Asia/Taipei")
TZ_NEW_YORK = ZoneInfo("America/New_York")

_MARKET_TZ: dict[str, ZoneInfo] = {
    "TWSE": TZ_TAIPEI,
    "TPEX": TZ_TAIPEI,
    "NYSE": TZ_NEW_YORK,
    "NASDAQ": TZ_NEW_YORK,
}


def is_us_dst_active(dt_utc: datetime) -> bool:
    """Return True if America/New_York is currently in Daylight Saving Time (EDT)."""
    ny = dt_utc.astimezone(TZ_NEW_YORK)
    dst_offset = ny.dst()
    return dst_offset is not None and dst_offset.total_seconds() > 0


def to_display_timezone(dt_utc: datetime, tz_name: str = "Asia/Taipei") -> datetime:
    return dt_utc.astimezone(ZoneInfo(tz_name))


def get_market_session(
    market_code: str,
    dt_utc: datetime,
    *,
    holidays: set[str] | None = None,
) -> MarketSession:
    """Determine PRE_MARKET / REGULAR / POST_MARKET / CLOSED accurately across DST."""
    code = market_code.upper()
    tz = _MARKET_TZ.get(code)
    if tz is None:
        return "UNKNOWN"

    local_dt = dt_utc.astimezone(tz)
    if local_dt.weekday() >= 5:
        return "CLOSED"
    if holidays and local_dt.date().isoformat() in holidays:
        return "CLOSED"

    t = local_dt.time()
    if code in {"TWSE", "TPEX"}:
        if time(9, 0) <= t <= time(13, 30):
            return "REGULAR"
        return "CLOSED"

    # US equities (NYSE / NASDAQ): 04:00-09:30 Pre, 09:30-16:00 Regular, 16:00-20:00 Post
    if time(4, 0) <= t < time(9, 30):
        return "PRE_MARKET"
    if time(9, 30) <= t < time(16, 0):
        return "REGULAR"
    if time(16, 0) <= t < time(20, 0):
        return "POST_MARKET"
    return "CLOSED"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)
