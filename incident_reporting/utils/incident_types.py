"""Helpers for the incident types attached to each UCPD incident."""

from collections import Counter
from collections.abc import Iterable

TYPE_SEPARATOR = "/"


def split_incident_types(incident_type: str | None) -> list[str]:
    """Split one incident's type text into its individual, cleaned types.

    The UCPD joins the types of a single incident with a slash. Types are
    stripped, newlines inside a type become spaces and empty parts are dropped.
    """
    if not incident_type:
        return []

    types = []
    for part in incident_type.split(TYPE_SEPARATOR):
        cleaned = part.strip().replace("\n", " ")
        if cleaned:
            types.append(cleaned)
    return types


def parse_incident_types(incident_types: Iterable[str | None]) -> list[str]:
    """Return the sorted, unique individual types found in many incidents."""
    unique_types: set[str] = set()
    for incident_type in incident_types:
        unique_types.update(split_incident_types(incident_type))
    return sorted(unique_types)


def count_incident_types(incident_types: Iterable[str | None]) -> Counter[str]:
    """Count how many incidents include each type, once per incident."""
    counts: Counter[str] = Counter()
    for incident_type in incident_types:
        counts.update(set(split_incident_types(incident_type)))
    return counts
