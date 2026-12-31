"""Test the web application without ever connecting to Google Cloud."""

import csv
import io
import json
import re
from datetime import date, datetime

import polars as pl
import pytest
from fastapi.testclient import TestClient

from incident_reporting import main
from incident_reporting.utils.constants import (
    KEY_ID,
    KEY_REPORTED,
    KEY_REPORTED_DATE,
    KEY_SEASON,
    KEY_TYPE,
    KEY_TYPES,
    KEY_VALIDATED_ADDRESS,
    KEY_VALIDATED_LOCATION,
    SEASON_OPTIONS,
    TIMEZONE_CHICAGO,
)


class FakeNBD:
    """Stands in for the Datastore client and hands back a fixed data frame."""

    def __init__(self, df, types=()):
        self.df = df
        self.types = list(types)
        self.exclude_requests = []
        self.methods = []

    def _result(self, method, exclude):
        self.methods.append(method)
        self.exclude_requests.append(exclude)
        return self.df, list(self.types)

    def get_last_30_days_of_incidents(self, exclude=False):
        return self._result("get_last_30_days_of_incidents", exclude)

    def get_last_year_of_incidents(self, exclude=False):
        return self._result("get_last_year_of_incidents", exclude)

    def get_all_incidents(self, exclude=False):
        return self._result("get_all_incidents", exclude)


def incidents_df():
    return pl.DataFrame(
        {
            KEY_ID: ["24-1", "24-2", "24-3"],
            KEY_TYPE: ["Theft", "Theft / Battery", "Information"],
            KEY_REPORTED: [
                datetime(2024, 5, 31, 9, 30),
                datetime(2024, 5, 31, 9, 45),
                datetime(2024, 7, 4, 22, 15),
            ],
            KEY_REPORTED_DATE: [
                date(2024, 5, 31),
                date(2024, 5, 31),
                date(2024, 7, 4),
            ],
            KEY_SEASON: ["Spring", "Spring", "Summer"],
            KEY_VALIDATED_ADDRESS: ["Ellis Avenue", "", "Woodlawn Avenue"],
            KEY_VALIDATED_LOCATION: [
                [41.79, -87.6],
                [41.8, -87.61],
                [41.78, -87.59],
            ],
        }
    )


def zoned_incidents_df():
    """Give the report times a time zone, as the stored incidents have."""
    return incidents_df().with_columns(
        pl.col(KEY_REPORTED).dt.replace_time_zone(TIMEZONE_CHICAGO)
    )


@pytest.fixture
def fake_nbd():
    return FakeNBD(incidents_df(), types=["Battery", "Information", "Theft"])


@pytest.fixture
def client(fake_nbd):
    main.app.dependency_overrides[main.get_client] = lambda: fake_nbd
    main.cluster_cache.clear()
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


def test_lifespan_sets_up_logging_and_the_client(monkeypatch):
    calls = []
    sentinel = object()
    monkeypatch.setattr(main, "init_logger", lambda: calls.append("logger"))
    monkeypatch.setattr(main, "GoogleNBD", lambda: sentinel)

    with TestClient(main.app):
        assert main.app.state.client is sentinel

    assert calls == ["logger"]


def test_status(client):
    response = client.get("/status")

    assert response.status_code == 200
    assert response.json() == "Everything is 💯"


@pytest.mark.parametrize(
    "path",
    [
        "/",
        "/hex_clusters",
        "/hourly_summation",
        "/yearly_table",
        "/yearly_summation",
    ],
)
def test_pages_that_need_no_data(client, path):
    response = client.get(path)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")


@pytest.mark.parametrize(
    "path",
    [
        "/",
        "/thirty_day_map",
        "/hex_clusters",
        "/hourly_summation",
        "/yearly_table",
        "/yearly_summation",
    ],
)
@pytest.mark.parametrize(("code", "expected"), [("example", True), ("", False)])
def test_pages_load_goatcounter_only_with_a_code(
    client, monkeypatch, path, code, expected
):
    monkeypatch.setitem(main.templates.env.globals, "goatcounter_code", code)

    page = client.get(path).text

    tag = 'data-goatcounter="https://example.goatcounter.com/count"'
    assert (tag in page) is expected
    assert ("gc.zgo.at/count.js" in page) is expected
    # Without this, pages embedded in an iframe are not counted.
    assert ('"allow_frame": true' in page) is expected


def test_csv_download_clicks_are_counted(client):
    assert 'data-goatcounter-click="csv-download"' in client.get("/").text


def test_thirty_day_map_lists_the_types_without_information(client, fake_nbd):
    response = client.get("/thirty_day_map")

    assert response.status_code == 200
    assert '<option value="Battery">' in response.text
    assert '<option value="Theft">' in response.text
    assert '<option value="Information">' not in response.text
    assert response.text.index('value="Battery"') < response.text.index(
        'value="Theft"'
    )
    assert fake_nbd.exclude_requests == [True]


def test_map_incidents_only_include_valid_addresses(client, fake_nbd):
    response = client.get("/incidents/map")

    incidents = response.json()["incidents"]
    assert response.status_code == 200
    assert [i[KEY_ID] for i in incidents] == ["24-1", "24-3"]
    assert incidents[0][KEY_REPORTED] == "05/31/2024"
    assert incidents[0][KEY_REPORTED_DATE] == "05/31/24 12:00 AM"
    assert fake_nbd.exclude_requests == [True]


def test_hourly_incidents(client):
    response = client.get("/incidents/hourly")

    content = response.json()
    assert response.status_code == 200
    assert list(content) == [
        f"{season}_{kind}_counts"
        for season in ("fall", "spring", "summer", "total", "winter")
        for kind in ("hour", "breakdown")
    ]
    assert all(len(counts) == 24 for counts in content.values())
    # Theft twice and Battery once, all reported between 9:00 and 9:59.
    assert content["total_hour_counts"][9] == {
        "name": "9:00",
        "y": 3,
        "drilldown": "9:00",
    }
    assert content["spring_hour_counts"][9]["y"] == 3
    assert content["fall_hour_counts"][9]["y"] == 0
    # 'Information' incidents are never counted.
    assert content["summer_hour_counts"][22]["y"] == 0


@pytest.mark.parametrize(
    ("path", "select_id", "options"),
    [
        (
            "/hex_clusters",
            "category-select",
            ["violent", "sex_assault_gender", "narcotics"],
        ),
        *[
            (path, "season-select", list(SEASON_OPTIONS))
            for path in ("/hex_clusters", "/hourly_summation")
        ],
    ],
)
def test_page_menu_options(client, path, select_id, options):
    page = client.get(path).text

    select = page.split(f'id="{select_id}"')[1].split("</select>")[0]
    assert re.findall(r'value="(\w+)"', select) == options


def test_incident_clusters_are_cached_with_all_types(client, fake_nbd):
    first = client.get("/incidents/clusters")
    second = client.get("/incidents/clusters")

    assert first.status_code == 200
    assert list(first.json()) == list(main.CATEGORIES)
    assert second.json() == first.json()
    assert fake_nbd.exclude_requests == [False]


def test_yearly_incidents(client):
    response = client.get("/incidents/yearly")

    incidents = json.loads(response.json()["incidents"])
    assert response.status_code == 200
    assert [i[KEY_ID] for i in incidents] == ["24-1", "24-2", "24-3"]
    assert incidents[0][KEY_REPORTED] == "2024/05/31 09:30"


def test_yearly_incident_counts(fake_nbd, client):
    fake_nbd.df = pl.DataFrame(
        {
            KEY_TYPE: (
                ["Theft / Battery"] * 25
                + ["Battery"] * 10
                + ["Attempted Theft"] * 22
                + ["Information"] * 30
                + ["Trespass"] * 19
            )
        }
    )

    response = client.get("/incidents/yearly/counts")

    assert response.status_code == 200
    # Information and types seen fewer than 20 times are left out, and a type
    # that contains another type's name does not add to that type.
    assert response.json() == {
        "types": ["Battery", "Theft", "Attempted Theft"],
        "counts": [35, 25, 22],
    }
    assert fake_nbd.exclude_requests == [True]


def test_all_incidents_download(fake_nbd, client, monkeypatch):
    fake_nbd.df = zoned_incidents_df()
    monkeypatch.setattr(main, "chicago_today", lambda: date(2026, 12, 31))

    response = client.get("/incidents/all")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    disposition = response.headers["content-disposition"]
    assert disposition == (
        "attachment; filename=ucpd-incident-data.12-31-2026.csv"
    )
    assert response.text == main.incidents_to_csv(fake_nbd.df)


@pytest.mark.parametrize(
    ("path", "method"),
    [
        ("/incidents/map", "get_last_30_days_of_incidents"),
        ("/incidents/yearly", "get_last_year_of_incidents"),
        ("/incidents/all", "get_all_incidents"),
    ],
)
def test_data_routes_read_the_right_range(client, fake_nbd, path, method):
    fake_nbd.df = zoned_incidents_df()

    client.get(path)

    assert fake_nbd.methods == [method]


@pytest.mark.parametrize(
    ("row", "column", "expected"),
    [
        (0, KEY_ID, "24-1"),
        (0, KEY_REPORTED, "2024-05-31 09:30:00-05:00"),
        (2, KEY_REPORTED_DATE, "2024-07-04"),
        (0, KEY_VALIDATED_LOCATION, "41.79,-87.6"),
        (1, KEY_VALIDATED_ADDRESS, ""),
    ],
)
def test_incidents_to_csv(row, column, expected):
    text = main.incidents_to_csv(zoned_incidents_df())

    rows = list(csv.DictReader(io.StringIO(text)))
    assert len(rows) == 3
    assert rows[row][column] == expected


def test_serialize_map_incidents():
    incidents = main.serialize_map_incidents(incidents_df())

    assert len(incidents) == 2
    assert incidents[1][KEY_REPORTED] == "07/04/2024"
    assert incidents[1][KEY_VALIDATED_LOCATION] == [41.78, -87.59]


@pytest.mark.parametrize(
    ("row", "expected"),
    [(0, ["Theft"]), (1, ["Information"])],
)
def test_serialized_map_incidents_list_their_types(row, expected):
    assert (
        main.serialize_map_incidents(incidents_df())[row][KEY_TYPES] == expected
    )


@pytest.mark.parametrize(
    ("incident_type", "expected"),
    [
        ("Theft / Battery", ["Theft", "Battery"]),
        ("Attempted Theft", ["Attempted Theft"]),
        ("Motor Vehicle\nTheft", ["Motor Vehicle Theft"]),
    ],
)
def test_serialized_map_incident_types_are_whole(incident_type, expected):
    df = incidents_df().with_columns(pl.lit(incident_type).alias(KEY_TYPE))

    assert main.serialize_map_incidents(df)[0][KEY_TYPES] == expected


@pytest.mark.parametrize(
    ("incident_types", "expected"),
    [
        (["Theft"] * 21, [("Theft", 21)]),
        (["Theft"] * 20, [("Theft", 20)]),
        (["Theft"] * 19, []),
        (["Information"] * 30, []),
        (
            ["Theft / Battery"] * 21 + ["Battery"] * 5,
            [("Battery", 26), ("Theft", 21)],
        ),
        ([], []),
    ],
)
def test_rank_yearly_type_counts(incident_types, expected):
    assert main.rank_yearly_type_counts(incident_types) == expected
