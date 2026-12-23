"""Show every time in Europe/Amsterdam, 24 hour notation."""
import logging
import time
from datetime import datetime
from zoneinfo import ZoneInfo

AMSTERDAM = ZoneInfo("Europe/Amsterdam")


def to_amsterdam(value: float | str | None) -> str:
    """Format a unix timestamp or an ISO timestamp (with Z or offset) as 'YYYY-MM-DD HH:MM'."""
    if value is None or value == "":
        return "-"
    if isinstance(value, str):
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    else:
        moment = datetime.fromtimestamp(value, tz=AMSTERDAM)
    return moment.astimezone(AMSTERDAM).strftime("%Y-%m-%d %H:%M")


def amsterdam_log_time(seconds: float | None) -> time.struct_time:
    return datetime.fromtimestamp(seconds or time.time(), tz=AMSTERDAM).timetuple()


def use_amsterdam_in_logs() -> None:
    logging.Formatter.converter = staticmethod(amsterdam_log_time)
