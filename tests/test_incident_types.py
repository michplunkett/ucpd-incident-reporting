"""Test how incident types are split, parsed and counted."""

import pytest

from incident_reporting.utils.incident_types import (
    count_incident_types,
    parse_incident_types,
    split_incident_types,
)


@pytest.mark.parametrize(
    ("incident_type", "expected"),
    [
        ("Theft", ["Theft"]),
        ("Theft / Battery", ["Theft", "Battery"]),
        ("Theft/Battery", ["Theft", "Battery"]),
        ("  Theft  /  Battery  ", ["Theft", "Battery"]),
        ("Theft / ", ["Theft"]),
        ("Theft /  / Battery", ["Theft", "Battery"]),
        ("Criminal\nDamage / Theft", ["Criminal Damage", "Theft"]),
        ("/", []),
        ("", []),
        (None, []),
    ],
)
def test_split_incident_types(incident_type, expected):
    assert split_incident_types(incident_type) == expected


@pytest.mark.parametrize(
    ("incident_types", "expected"),
    [
        (["Theft", "Battery"], ["Battery", "Theft"]),
        (["Theft / Battery", "Theft"], ["Battery", "Theft"]),
        (["Theft / ", "Battery /"], ["Battery", "Theft"]),
        (["Theft", None, ""], ["Theft"]),
        ([], []),
    ],
)
def test_parse_incident_types(incident_types, expected):
    assert parse_incident_types(incident_types) == expected


@pytest.mark.parametrize(
    ("incident_types", "expected"),
    [
        (["Theft / Battery", "Theft"], {"Theft": 2, "Battery": 1}),
        # A type repeated inside one incident is only counted once.
        (["Theft / Theft"], {"Theft": 1}),
        # A type that contains another type's name is a separate type.
        (["Attempted Theft", "Theft"], {"Attempted Theft": 1, "Theft": 1}),
        (["Theft", None, ""], {"Theft": 1}),
        ([], {}),
    ],
)
def test_count_incident_types(incident_types, expected):
    assert dict(count_incident_types(incident_types)) == expected
