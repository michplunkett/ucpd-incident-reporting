"""Test the Chicago date helper."""

from datetime import UTC, date, datetime

import pytest

from incident_reporting.utils.dates import chicago_today


@pytest.mark.parametrize(
    ("now", "expected"),
    [
        # Chicago is six hours behind UTC in winter and five in summer.
        (datetime(2027, 1, 1, 5, 59, tzinfo=UTC), date(2026, 12, 31)),
        (datetime(2027, 1, 1, 6, 0, tzinfo=UTC), date(2027, 1, 1)),
        (datetime(2026, 7, 1, 4, 59, tzinfo=UTC), date(2026, 6, 30)),
        (datetime(2026, 7, 1, 5, 0, tzinfo=UTC), date(2026, 7, 1)),
    ],
)
def test_chicago_today(now, expected):
    assert chicago_today(now) == expected
