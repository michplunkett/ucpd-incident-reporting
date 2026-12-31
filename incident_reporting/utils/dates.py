"""Work out dates in Chicago, where the incidents are reported."""

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from incident_reporting.utils.constants import TIMEZONE_CHICAGO


def chicago_today(now: datetime | None = None) -> date:
    """Return today's date in Chicago, whatever the server's time zone is."""
    now = now or datetime.now(UTC)
    return now.astimezone(ZoneInfo(TIMEZONE_CHICAGO)).date()
