"""Test the hourly and seasonal incident count functions."""

from datetime import datetime

import pytest

from incident_reporting.utils.constants import (
    KEY_REPORTED,
    KEY_SEASON,
    KEY_TYPE,
)
from incident_reporting.utils.season_functions import (
    HOURS_IN_DAY,
    create_empty_hours,
    create_hour_and_breakdown_counts,
    create_or_increment_type,
    create_seasonal_incident_totals,
    type_counts_to_sorted_list,
)


class FakeFrame:
    """Stands in for a data frame, which only has to give back its rows."""

    def __init__(self, rows):
        self._rows = rows

    def to_dicts(self):
        return self._rows


def incident(incident_type, season, hour):
    return {
        KEY_TYPE: incident_type,
        KEY_SEASON: season,
        KEY_REPORTED: datetime(2024, 5, 31, hour, 30),
    }


def empty_season_counts():
    return {hour: [] for hour in range(HOURS_IN_DAY)}


def test_create_empty_hours():
    hours = create_empty_hours()

    assert list(hours) == list(range(HOURS_IN_DAY))
    assert all(type_counts == {} for type_counts in hours.values())


def test_create_empty_hours_does_not_share_hours():
    hours = create_empty_hours()
    hours[0]["Theft"] = 1

    assert hours[1] == {}


@pytest.mark.parametrize(
    ("existing", "expected"),
    [
        ({}, {"Theft": 1}),
        ({"Theft": 2}, {"Theft": 3}),
        ({"Battery": 4}, {"Battery": 4, "Theft": 1}),
    ],
)
def test_create_or_increment_type(existing, expected):
    hours = create_empty_hours()
    hours[14] = dict(existing)

    create_or_increment_type(hours, "Theft", datetime(2024, 5, 31, 14, 59))

    assert hours[14] == expected
    assert hours[13] == {}


@pytest.mark.parametrize(
    ("type_counts", "expected"),
    [
        ({}, []),
        ({"Theft": 1}, [("Theft", 1)]),
        (
            {"Theft": 1, "Battery": 3, "Damage": 2},
            [("Battery", 3), ("Damage", 2), ("Theft", 1)],
        ),
    ],
)
def test_type_counts_to_sorted_list(type_counts, expected):
    assert type_counts_to_sorted_list({7: type_counts}) == {7: expected}


def test_create_seasonal_incident_totals():
    df = FakeFrame(
        [
            incident("Theft", "Fall", 14),
            incident("Theft / Battery", "Fall", 14),
            incident("Battery", "Winter", 3),
            incident("Information", "Spring", 3),
            incident("Theft", "Not a Season", 20),
        ]
    )

    fall, spring, summer, total, winter = create_seasonal_incident_totals(
        df, ["Battery", "Information", "Theft"]
    )

    assert fall[14] == [("Theft", 2), ("Battery", 1)]
    assert winter[3] == [("Battery", 1)]
    assert total[14] == [("Theft", 2), ("Battery", 1)]
    assert total[3] == [("Battery", 1)]
    # Only the total counts an incident that has an unknown season.
    assert total[20] == [("Theft", 1)]
    assert all(type_counts == [] for type_counts in spring.values())
    assert all(type_counts == [] for type_counts in summer.values())
    # 'Information' incidents are never counted.
    assert all(
        i_type != "Information"
        for hours in (fall, spring, summer, total, winter)
        for type_counts in hours.values()
        for i_type, _ in type_counts
    )


def test_create_seasonal_incident_totals_ignores_untracked_types():
    df = FakeFrame([incident("Theft / Battery", "Fall", 14)])

    fall, *_ = create_seasonal_incident_totals(df, ["Theft"])

    assert fall[14] == [("Theft", 1)]


@pytest.mark.parametrize("types", [["Theft"], ["Theft", "Information"]])
def test_create_seasonal_incident_totals_keeps_the_types_it_is_given(types):
    original = list(types)

    create_seasonal_incident_totals(FakeFrame([]), types)

    assert types == original


@pytest.mark.parametrize(
    ("is_total", "type_counts", "expected_total", "expected_data"),
    [
        # Season counts of 4 or more get their own entry.
        (
            False,
            [("Theft", 5), ("Battery", 4), ("Damage", 3)],
            12,
            [("Theft", 5), ("Battery", 4), ("Other", 3)],
        ),
        (False, [("Theft", 3), ("Battery", 1)], 4, [("Other", 4)]),
        # The total needs 20 or more.
        (
            True,
            [("Theft", 25), ("Battery", 19)],
            44,
            [("Theft", 25), ("Other", 19)],
        ),
        (True, [("Theft", 5)], 5, [("Other", 5)]),
        (False, [], 0, [("Other", 0)]),
    ],
)
def test_create_hour_and_breakdown_counts(
    is_total, type_counts, expected_total, expected_data
):
    season_count = empty_season_counts()
    season_count[9] = type_counts

    hour_counts, breakdown_counts = create_hour_and_breakdown_counts(
        season_count, is_total
    )

    assert hour_counts[9] == {
        "name": "9:00",
        "y": expected_total,
        "drilldown": "9:00",
    }
    assert breakdown_counts[9] == {
        "name": "9:00",
        "id": "9:00",
        "data": expected_data,
    }


def test_create_hour_and_breakdown_counts_covers_every_hour():
    hour_counts, breakdown_counts = create_hour_and_breakdown_counts(
        empty_season_counts()
    )

    assert [hour["name"] for hour in hour_counts] == [
        f"{hour}:00" for hour in range(HOURS_IN_DAY)
    ]
    assert all(hour["y"] == 0 for hour in hour_counts)
    assert all(
        breakdown["data"] == [("Other", 0)] for breakdown in breakdown_counts
    )
