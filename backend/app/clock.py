from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

DHAKA = ZoneInfo("Asia/Dhaka")


def utc_boundary(day: date, time_of_day: time = time()) -> datetime:
    return datetime.combine(day, time_of_day, DHAKA).astimezone(UTC).replace(tzinfo=None)
