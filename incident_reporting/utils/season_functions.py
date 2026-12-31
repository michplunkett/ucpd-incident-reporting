"""Build the hourly, per-season incident counts shown on the charts."""

from collections.abc import Iterable
from datetime import datetime

import polars as pl

from incident_reporting.utils.constants import (
    KEY_REPORTED,
    KEY_SEASON,
    KEY_TYPE,
    TYPE_INFORMATION,
)
from incident_reporting.utils.incident_types import split_incident_types

SEASONS = ("Fall", "Spring", "Summer", "Winter")
HOURS_IN_DAY = 24
SEASON_INCIDENT_THRESHOLD = 4
TOTAL_INCIDENT_THRESHOLD = 20

type HourlyTypeCounts = dict[int, dict[str, int]]
type SortedHourlyTypeCounts = dict[int, list[tuple[str, int]]]


def create_empty_hours() -> HourlyTypeCounts:
    """Return a type-count dictionary with an empty entry for every hour."""
    return {hour: {} for hour in range(HOURS_IN_DAY)}


def create_or_increment_type(
    hour_dict: HourlyTypeCounts, i_type: str, reported_dt: datetime
) -> None:
    """Add one to the count of an incident type at the reported hour."""
    hour_counts = hour_dict[reported_dt.hour]
    hour_counts[i_type] = hour_counts.get(i_type, 0) + 1


def type_counts_to_sorted_list(
    hour_dict: HourlyTypeCounts,
) -> SortedHourlyTypeCounts:
    """Turn each hour's type counts into a list sorted by count, descending."""
    return {
        hour: sorted(type_counts.items(), key=lambda tc: tc[1], reverse=True)
        for hour, type_counts in hour_dict.items()
    }


def create_seasonal_incident_totals(
    df: pl.DataFrame,
    types: Iterable[str],
) -> tuple[
    SortedHourlyTypeCounts,
    SortedHourlyTypeCounts,
    SortedHourlyTypeCounts,
    SortedHourlyTypeCounts,
    SortedHourlyTypeCounts,
]:
    """Count incident types per hour for each season and for all seasons.

    The result is ordered fall, spring, summer, total and winter. Incidents
    are counted once per type, and 'Information' incidents are ignored.
    """
    tracked_types = {t for t in types if t != TYPE_INFORMATION}
    season_hours = {season: create_empty_hours() for season in SEASONS}
    total_hours = create_empty_hours()

    for incident in df.to_dicts():
        reported = incident[KEY_REPORTED]
        incident_types = tracked_types.intersection(
            split_incident_types(incident[KEY_TYPE])
        )
        for i_type in incident_types:
            create_or_increment_type(total_hours, i_type, reported)
            if incident[KEY_SEASON] in season_hours:
                create_or_increment_type(
                    season_hours[incident[KEY_SEASON]], i_type, reported
                )

    return (
        type_counts_to_sorted_list(season_hours["Fall"]),
        type_counts_to_sorted_list(season_hours["Spring"]),
        type_counts_to_sorted_list(season_hours["Summer"]),
        type_counts_to_sorted_list(total_hours),
        type_counts_to_sorted_list(season_hours["Winter"]),
    )


def create_hour_and_breakdown_counts(
    season_count: SortedHourlyTypeCounts, is_total: bool = False
) -> tuple[list[dict], list[dict]]:
    """Create the per-hour totals and their drilldown breakdowns.

    Type counts at or above a threshold get their own entry in an hour's
    breakdown, and all smaller counts are grouped together as 'Other'.
    """
    breakdown_counts: list[dict] = []
    hour_counts: list[dict] = []
    # If we are looking at all seasons, we want to raise the threshold.
    incident_threshold = (
        TOTAL_INCIDENT_THRESHOLD if is_total else SEASON_INCIDENT_THRESHOLD
    )

    for hour in range(HOURS_IN_DAY):
        total_incidents = 0
        other_incidents = 0
        key = f"{hour}:00"
        breakdown_obj = {"name": key, "id": key, "data": []}
        for type_count in season_count[hour]:
            _, i_count = type_count
            total_incidents += i_count
            if i_count >= incident_threshold:
                breakdown_obj["data"].append(type_count)
            else:
                other_incidents += i_count
        breakdown_obj["data"].append(("Other", other_incidents))
        breakdown_counts.append(breakdown_obj)
        hour_counts.append(
            {"name": key, "y": total_incidents, "drilldown": key}
        )

    return hour_counts, breakdown_counts
