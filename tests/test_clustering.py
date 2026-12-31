import numpy as np
import pytest

from incident_reporting.utils.clustering import (
    CATEGORIES,
    cluster_points,
    create_cluster_map,
    create_hexagons,
)
from incident_reporting.utils.constants import SEASON_OPTIONS
from incident_reporting.utils.incident_categories import (
    NARCOTIC_TYPES,
    SEX_ASSAULT_GENDER_TYPES,
    VIOLENT_TYPES,
)

# Two spots a few blocks apart, both inside the mapped area.
FIRST_SPOT = (41.79, -87.60)
SECOND_SPOT = (41.80, -87.59)
NARCOTIC_TYPE = min(NARCOTIC_TYPES)
SEX_ASSAULT_GENDER_TYPE = min(SEX_ASSAULT_GENDER_TYPES)
VIOLENT_TYPE = min(VIOLENT_TYPES)


def points_at(*groups):
    """Build an array of points from (location, count) pairs."""
    return np.array(
        [location for location, count in groups for _ in range(count)],
        dtype=float,
    ).reshape(-1, 2)


def rows(i_type, season, location, count, address="Ellis Avenue"):
    return [(i_type, season, list(location), address)] * count


@pytest.mark.parametrize(
    ("points", "expected_count"),
    [
        (points_at(), 0),
        (points_at((FIRST_SPOT, 4)), 0),
        (points_at((FIRST_SPOT, 20), (SECOND_SPOT, 20)), 40),
        (
            points_at(
                (FIRST_SPOT, 20), (SECOND_SPOT, 20), ((41.82, -87.575), 1)
            ),
            40,
        ),
    ],
    ids=["empty", "too-few", "two-groups", "outlier-dropped"],
)
def test_cluster_points(points, expected_count):
    assert len(cluster_points(points)) == expected_count


@pytest.mark.parametrize(
    ("groups", "expected_counts"),
    [
        ([], []),
        ([(FIRST_SPOT, 4)], []),
        ([(FIRST_SPOT, 5)], [5]),
        # 1% of 609 points is 6, and of 1009 points is 10.
        ([(FIRST_SPOT, 600), (SECOND_SPOT, 9)], [9, 600]),
        ([(FIRST_SPOT, 1000), (SECOND_SPOT, 9)], [1000]),
        # Outside the mapped area.
        ([((41.90, -87.60), 50)], []),
    ],
)
def test_create_hexagons_counts(groups, expected_counts):
    hexagons = create_hexagons(points_at(*groups))

    assert sorted(h["count"] for h in hexagons) == expected_counts


@pytest.mark.parametrize(
    "location", [FIRST_SPOT, SECOND_SPOT, (41.775, -87.6119)]
)
def test_hexagon_surrounds_its_points(location):
    (hexagon,) = create_hexagons(points_at((location, 5)))
    lats = [corner["lat"] for corner in hexagon["path"]]
    lngs = [corner["lng"] for corner in hexagon["path"]]

    assert len(hexagon["path"]) == 6
    assert min(lats) <= location[0] <= max(lats)
    assert min(lngs) <= location[1] <= max(lngs)


@pytest.mark.parametrize(
    ("category", "season", "expected_counts"),
    [
        ("violent", "all", [40, 40]),
        ("violent", "spring", [20, 20]),
        ("violent", "fall", [20, 20]),
        ("violent", "winter", []),
        ("narcotics", "all", [10, 10]),
        ("narcotics", "summer", [10, 10]),
        ("narcotics", "spring", []),
        # Both spots, then one spot that is below the minimum.
        ("sex_assault_gender", "all", [5, 9]),
        ("sex_assault_gender", "fall", []),
    ],
)
def test_create_cluster_map(category, season, expected_counts):
    incidents = [
        *rows(VIOLENT_TYPE, "Spring", FIRST_SPOT, 20),
        *rows(VIOLENT_TYPE, "Spring", SECOND_SPOT, 20),
        *rows(f"Theft / {VIOLENT_TYPE}", "Fall", FIRST_SPOT, 20),
        *rows(VIOLENT_TYPE, "Fall", SECOND_SPOT, 20),
        *rows(NARCOTIC_TYPE, "Summer", FIRST_SPOT, 10),
        *rows(NARCOTIC_TYPE, "Summer", SECOND_SPOT, 10),
        *rows(SEX_ASSAULT_GENDER_TYPE, "Spring", FIRST_SPOT, 5),
        *rows(SEX_ASSAULT_GENDER_TYPE, "Spring", SECOND_SPOT, 5),
        *rows(SEX_ASSAULT_GENDER_TYPE, "Fall", FIRST_SPOT, 4),
        *rows(SEX_ASSAULT_GENDER_TYPE, "Fall", SECOND_SPOT, 0),
        # None of these can be counted.
        *rows("Information", "Winter", FIRST_SPOT, 20),
        *rows(VIOLENT_TYPE, "Winter", FIRST_SPOT, 20, address=""),
        (VIOLENT_TYPE, "Winter", None, "Ellis Avenue"),
        (VIOLENT_TYPE, "Winter", [], "Ellis Avenue"),
        (None, "Winter", list(FIRST_SPOT), "Ellis Avenue"),
    ]

    content = create_cluster_map(incidents)

    assert list(content) == list(CATEGORIES)
    assert list(content[category]) == list(SEASON_OPTIONS)
    assert sorted(h["count"] for h in content[category][season]) == (
        expected_counts
    )
