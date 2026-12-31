"""Cluster incident locations and count them in hexagons for the map.

HDBSCAN first drops the isolated incidents. The rest are counted in a grid of
equally sized hexagons, and sparsely filled hexagons are left off the map.
"""

import math
from collections.abc import Iterable

import numpy as np
from sklearn.cluster import HDBSCAN

from incident_reporting.utils.incident_categories import (
    NARCOTIC_TYPES,
    SEX_ASSAULT_GENDER_TYPES,
    VIOLENT_TYPES,
)
from incident_reporting.utils.incident_types import split_incident_types

ALL_SEASONS = "all"
CATEGORIES = {
    "violent": ("Violent", VIOLENT_TYPES),
    "sex_assault_gender": (
        "Sexual Assault and Gender-Based",
        SEX_ASSAULT_GENDER_TYPES,
    ),
    "narcotics": ("Narcotic-Related", NARCOTIC_TYPES),
}
# Listed in the same order as the other pages' season menus.
SEASON_OPTIONS = {
    ALL_SEASONS: "All Seasons",
    **{s.lower(): s for s in ("Spring", "Summer", "Fall", "Winter")},
}

# The smallest cluster HDBSCAN may form, as a share of the points.
CLUSTER_SHARE = 0.05
MIN_CLUSTER_SIZE = 5
# A hexagon needs this many incidents, or 1% of the clustered ones if higher.
MIN_HEX_COUNT = 5

# The area the hexagons cover: (south, west) and (north, east).
SOUTH_WEST = (41.774833, -87.611985)
NORTH_EAST = (41.829931, -87.569691)

HEX_WIDTH_METERS = 85
HEX_RADIUS_METERS = HEX_WIDTH_METERS / math.sqrt(3)
METERS_PER_DEGREE_LAT = 111_320
METERS_PER_DEGREE_LNG = METERS_PER_DEGREE_LAT * math.cos(
    math.radians(SOUTH_WEST[0])
)

type IncidentRow = tuple[str | None, str, list[float] | None, str | None]


def cluster_points(points: np.ndarray) -> np.ndarray:
    """Return the (lat, lng) points that HDBSCAN does not label as noise."""
    min_cluster_size = max(int(len(points) * CLUSTER_SHARE), MIN_CLUSTER_SIZE)
    if len(points) < min_cluster_size:
        return points[:0]

    model = HDBSCAN(min_cluster_size=min_cluster_size, copy=True)
    return points[model.fit(points).labels_ != -1]


def _nearest_cells(points: np.ndarray) -> np.ndarray:
    """Find the axial (q, r) coordinates of the hexagon holding each point."""
    y = (points[:, 0] - SOUTH_WEST[0]) * METERS_PER_DEGREE_LAT
    x = (points[:, 1] - SOUTH_WEST[1]) * METERS_PER_DEGREE_LNG
    q = (math.sqrt(3) * x - y) / (3 * HEX_RADIUS_METERS)
    r = 2 * y / (3 * HEX_RADIUS_METERS)
    s = -q - r

    # Round all three cube coordinates, then recompute whichever moved the
    # furthest so that they still add up to zero.
    rq, rr, rs = np.round(q), np.round(r), np.round(s)
    dq, dr, ds = np.abs(rq - q), np.abs(rr - r), np.abs(rs - s)
    fix_q = (dq > dr) & (dq > ds)
    fix_r = ~fix_q & (dr > ds)
    cells = np.column_stack(
        (np.where(fix_q, -rr - rs, rq), np.where(fix_r, -rq - rs, rr))
    )
    return cells.astype(int)


def _hexagon_path(q: int, r: int) -> list[dict[str, float]]:
    """Return the corners of a hexagon in the form Google Maps expects."""
    center_x = HEX_RADIUS_METERS * math.sqrt(3) * (q + r / 2)
    center_y = HEX_RADIUS_METERS * 1.5 * r
    path = []
    for corner in range(6):
        angle = math.radians(60 * corner + 30)
        x = center_x + HEX_RADIUS_METERS * math.cos(angle)
        y = center_y + HEX_RADIUS_METERS * math.sin(angle)
        path.append(
            {
                "lat": round(SOUTH_WEST[0] + y / METERS_PER_DEGREE_LAT, 6),
                "lng": round(SOUTH_WEST[1] + x / METERS_PER_DEGREE_LNG, 6),
            }
        )
    return path


def create_hexagons(points: np.ndarray) -> list[dict]:
    """Count (lat, lng) points per hexagon, leaving out the sparse ones."""
    min_count = max(MIN_HEX_COUNT, len(points) // 100)
    inside = np.all((points >= SOUTH_WEST) & (points <= NORTH_EAST), axis=1)
    if not inside.any():
        return []

    cells, counts = np.unique(
        _nearest_cells(points[inside]), axis=0, return_counts=True
    )
    return [
        {"count": int(count), "path": _hexagon_path(int(q), int(r))}
        for (q, r), count in zip(cells, counts, strict=True)
        if count >= min_count
    ]


def create_cluster_map(incidents: Iterable[IncidentRow]) -> dict:
    """Build the hexagons for every category, for each season and for all.

    Each incident is its type text, season, [lat, lng] location and validated
    address. Incidents without a location or an address are skipped.
    """
    located = [
        (set(split_incident_types(i_type)), season.lower(), location)
        for i_type, season, location, address in incidents
        if address and location and len(location) == 2 and None not in location
    ]
    content = {}
    for category, (_, category_types) in CATEGORIES.items():
        matching = [
            (season, location)
            for types, season, location in located
            if not category_types.isdisjoint(types)
        ]
        content[category] = {}
        for option in SEASON_OPTIONS:
            points = np.array(
                [
                    location
                    for season, location in matching
                    if option in (ALL_SEASONS, season)
                ],
                dtype=float,
            ).reshape(-1, 2)
            content[category][option] = create_hexagons(cluster_points(points))

    return content
