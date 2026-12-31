"""Test the Datastore client without ever connecting to Google Cloud."""

import gzip
from contextlib import contextmanager
from datetime import date, timedelta

import polars as pl
import pytest
from google.cloud.datastore.helpers import GeoPoint

from incident_reporting.external import google_nbd
from incident_reporting.external.google_nbd import GoogleNBD
from incident_reporting.utils.constants import (
    KEY_ID,
    KEY_REPORTED,
    KEY_REPORTED_DATE,
    KEY_TYPE,
    KEY_VALIDATED_ADDRESS,
    KEY_VALIDATED_LOCATION,
)


class FakeClient:
    @contextmanager
    def context(self):
        yield


class FakeIncident:
    """Stands in for a stored Datastore incident."""

    def __init__(self, record):
        self._record = record

    def to_dict(self):
        return dict(self._record)


def raw_incident(ucpd_id, incident_type, reported_date, location="41.79,-87.6"):
    return {
        KEY_ID: ucpd_id,
        KEY_TYPE: incident_type,
        KEY_REPORTED: f"{reported_date}T14:30:00+0000",
        KEY_REPORTED_DATE: reported_date,
        KEY_VALIDATED_LOCATION: location,
        KEY_VALIDATED_ADDRESS: "ellis avenue",
    }


def standardized_df(*records):
    columns = {key: [r[key] for r in records] for key in records[0]}
    return GoogleNBD._standardize_df(pl.DataFrame(columns))


@pytest.fixture
def nbd():
    return GoogleNBD(client=FakeClient())


@pytest.fixture
def fetched(monkeypatch):
    """Replace the Datastore query, recording the dates it was asked for."""
    calls = []
    incidents = []

    def fake_fetch(reported_date):
        calls.append(reported_date)
        return incidents

    monkeypatch.setattr(
        GoogleNBD, "_fetch_incidents_after", staticmethod(fake_fetch)
    )
    return calls, incidents


@pytest.mark.parametrize(
    ("incident_type", "expected"),
    [
        ("Theft", False),
        ("Stalking", True),
        ("Theft / Stalking", True),
        ("Theft/Stalking", True),
        ("Medical Call / Theft", True),
        ("Domestic Battery", True),
        ("", False),
        (None, False),
    ],
)
def test_includes_excluded(incident_type, expected):
    assert GoogleNBD._includes_excluded(incident_type) is expected


def test_standardize_df():
    df = standardized_df(raw_incident("24-1", "Theft", "2024-05-31"))

    assert df[KEY_REPORTED_DATE][0] == date(2024, 5, 31)
    # 14:30 UTC is 9:30 in Chicago, which is on daylight saving time in May.
    assert df[KEY_REPORTED][0].hour == 9
    assert df[KEY_VALIDATED_LOCATION].to_list() == [[41.79, -87.6]]
    assert df[KEY_VALIDATED_ADDRESS][0] == "Ellis Avenue"


def test_process_incidents_turns_geo_points_into_locations():
    incidents = []
    for ucpd_id, geo_point in [
        ("24-1", GeoPoint(41.79, -87.6)),
        ("24-2", GeoPoint(41.8, -87.61)),
    ]:
        record = raw_incident(ucpd_id, "Theft", "2024-05-31")
        record[KEY_VALIDATED_LOCATION] = geo_point
        incidents.append(FakeIncident(record))

    df = GoogleNBD._process_incidents(incidents)

    assert df[KEY_ID].to_list() == ["24-1", "24-2"]
    assert df[KEY_VALIDATED_LOCATION].to_list() == [
        [41.79, -87.6],
        [41.8, -87.61],
    ]


def test_get_stored_incidents_without_a_data_file(monkeypatch, tmp_path):
    monkeypatch.setattr(google_nbd.resources, "files", lambda _: tmp_path)

    df = GoogleNBD._get_stored_incidents()

    assert df.is_empty()


def test_get_stored_incidents_reads_the_data_file(monkeypatch, tmp_path):
    csv_text = (
        "ucpd_id,incident,reported,reported_date,validated_location,"
        "validated_address\n"
        '24-1,Theft,2024-05-31T14:30:00+0000,2024-05-31,"41.79,-87.6",'
        "ellis avenue\n"
    )
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "incident_dump.csv.gz").write_bytes(
        gzip.compress(csv_text.encode())
    )
    monkeypatch.setattr(google_nbd.resources, "files", lambda _: tmp_path)

    df = GoogleNBD._get_stored_incidents()

    assert df[KEY_ID].to_list() == ["24-1"]
    assert df[KEY_REPORTED_DATE][0] == date(2024, 5, 31)
    assert df[KEY_VALIDATED_LOCATION].to_list() == [[41.79, -87.6]]


def test_incidents_newer_than_the_stored_file_are_added(
    monkeypatch, nbd, fetched
):
    calls, incidents = fetched
    incidents.append(
        FakeIncident(raw_incident("24-3", "Battery", "2024-06-01"))
    )
    monkeypatch.setattr(
        GoogleNBD,
        "_get_stored_incidents",
        staticmethod(
            lambda: standardized_df(
                raw_incident("24-1", "Theft", "2024-05-30"),
                raw_incident("24-2", "Theft", "2024-05-31"),
            )
        ),
    )

    df = nbd._get_incidents_back_x_days()

    assert calls == [date(2024, 5, 31)]
    assert df[KEY_ID].to_list() == ["24-3", "24-2", "24-1"]


def test_stored_incidents_are_used_when_nothing_is_newer(
    monkeypatch, nbd, fetched
):
    calls, _ = fetched
    monkeypatch.setattr(
        GoogleNBD,
        "_get_stored_incidents",
        staticmethod(
            lambda: standardized_df(
                raw_incident("24-1", "Theft", "2024-05-30"),
            )
        ),
    )

    df = nbd._get_incidents_back_x_days()

    assert calls == [date(2024, 5, 30)]
    assert df[KEY_ID].to_list() == ["24-1"]


@pytest.mark.parametrize("has_stored_file", [True, False])
def test_everything_is_queried_when_no_stored_incident_is_recent_enough(
    monkeypatch, nbd, fetched, has_stored_file
):
    calls, incidents = fetched
    incidents.append(
        FakeIncident(raw_incident("24-9", "Battery", "2024-06-01"))
    )
    monkeypatch.setattr(
        GoogleNBD,
        "_get_stored_incidents",
        staticmethod(
            lambda: (
                standardized_df(raw_incident("24-1", "Theft", "2024-01-15"))
                if has_stored_file
                else pl.DataFrame()
            )
        ),
    )

    df = nbd._get_incidents_back_x_days(date(2024, 5, 1))

    assert calls == [date(2024, 5, 1)]
    assert df[KEY_ID].to_list() == ["24-9"]


def test_incidents_with_excluded_types_can_be_left_out(
    monkeypatch, nbd, fetched
):
    _, incidents = fetched
    incidents.extend(
        [
            FakeIncident(raw_incident("24-1", "Theft", "2024-06-01")),
            FakeIncident(
                raw_incident("24-2", "Stalking / Theft", "2024-06-01")
            ),
            FakeIncident(raw_incident("24-3", "Battery", "2024-06-02")),
        ]
    )
    monkeypatch.setattr(
        GoogleNBD, "_get_stored_incidents", staticmethod(pl.DataFrame)
    )

    everything = nbd._get_incidents_back_x_days(exclude=False)
    filtered = nbd._get_incidents_back_x_days(exclude=True)

    assert sorted(everything[KEY_ID].to_list()) == ["24-1", "24-2", "24-3"]
    assert filtered[KEY_ID].to_list() == ["24-3", "24-1"]


@pytest.mark.parametrize(
    ("method", "days"),
    [
        ("get_last_30_days_of_incidents", 30),
        ("get_last_90_days_of_incidents", 90),
        ("get_last_year_of_incidents", 365),
    ],
)
def test_recent_incidents_use_the_right_date_limit(
    monkeypatch, nbd, method, days
):
    received = []

    def fake_get_incidents(date_limit, exclude):
        received.append((date_limit, exclude))
        return pl.DataFrame({KEY_TYPE: ["Theft / Battery", "Theft", None]})

    monkeypatch.setattr(nbd, "_get_incidents_back_x_days", fake_get_incidents)
    today = date(2026, 12, 31)
    monkeypatch.setattr(google_nbd, "chicago_today", lambda: today)

    df, types = getattr(nbd, method)(True)

    assert received == [(today - timedelta(days=days), True)]
    assert df.height == 3
    assert types == ["Battery", "Theft"]


def test_all_incidents_have_no_date_limit(monkeypatch, nbd):
    received = []

    def fake_get_incidents(date_limit=None, exclude=False):
        received.append((date_limit, exclude))
        return pl.DataFrame({KEY_TYPE: ["Theft"]})

    monkeypatch.setattr(nbd, "_get_incidents_back_x_days", fake_get_incidents)

    _, types = nbd.get_all_incidents()

    assert received == [(None, False)]
    assert types == ["Theft"]
