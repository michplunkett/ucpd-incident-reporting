"""Contains code relating to the Google Cloud Platform Datastore service."""

import gzip
from datetime import date, timedelta
from importlib import resources

import polars as pl
from google.cloud.datastore.helpers import GeoPoint
from google.cloud.ndb import Client, GeoPtProperty, Model, StringProperty

from incident_reporting.external.gcp_credentials import get_credentials
from incident_reporting.utils.constants import (
    KEY_REPORTED,
    KEY_REPORTED_DATE,
    KEY_TYPE,
    KEY_VALIDATED_ADDRESS,
    KEY_VALIDATED_LOCATION,
    TIMEZONE_CHICAGO,
    UCPD_MDY_KEY_DATE_FORMAT,
    UTC_DATE_TIME_FORMAT,
)
from incident_reporting.utils.incident_types import (
    parse_incident_types,
    split_incident_types,
)

# Incidents of these types have been excluded from the list for the sake of
# victim's privacy and due to the nature the incidents included in this list.
EXCLUDED_INCIDENT_TYPES = [
    "Aggravated Criminal Sexual Assault",
    "Aggravated Domestic Assault",
    "Aggravated Domestic Battery",
    "Attempted Sexual Assault",
    "Criminal Sexual Abuse",
    "Criminal Sexual Assault",
    "Dating Violence",
    "Domestic Aggravated Assault",
    "Domestic Aggravated Battery",
    "Domestic Assault",
    "Domestic Battery",
    "Domestic Dispute",
    "Domestic Disturbance",
    "Domestic Issue",
    "Domestic",
    "Eavesdropping",
    "Fondling",
    "Harassing Messages",
    "Harassment by Electronic Means",
    "Harassment",
    "Indecent Exposure",
    "Information Harassment",
    "Luring a Minor",
    "Medical Call",
    "Medical Transport",
    "Mental Health",
    "Order of Protection Arrest",
    "Order of Protection Notification",
    "Order of Protection",
    "Sex Crime",
    "Sex Offender",
    "Sex Offense",
    "Sex Related",
    "Sexual Abuse",
    "Sexual Assault",
    "Stalking",
    "Suspicious Mail",
    "Threatening Phone Call",
    "Violation of Order of Protection",
    "Warrant",
    "Well-Being",
]
EXCLUDED_INCIDENT_TYPE_SET = frozenset(EXCLUDED_INCIDENT_TYPES)
STORED_INCIDENTS_FILE = ("data", "incident_dump.csv.gz")


class Incident(Model):
    """Standard data structure for recovered UCPD incidents."""

    ucpd_id = StringProperty(indexed=True)
    incident = StringProperty(indexed=True)
    predicted_incident = StringProperty()
    reported = StringProperty()
    reported_date = StringProperty(indexed=True)
    occurred = StringProperty()
    comments = StringProperty()
    disposition = StringProperty()
    location = StringProperty()
    season = StringProperty(indexed=True)
    validated_address = StringProperty()
    validated_location = GeoPtProperty()


class GoogleNBD:
    """Create the client and access GCP NBD functionality."""

    ENTITY_TYPE = "Incident"

    def __init__(self, client: Client | None = None):
        self.client = client or Client(credentials=get_credentials())

    @staticmethod
    def _list_to_parsed_list(unparsed_list: list[str]) -> list[str]:
        return parse_incident_types(unparsed_list)

    @staticmethod
    def _standardize_df(df: pl.DataFrame) -> pl.DataFrame:
        return df.with_columns(
            pl.col(KEY_REPORTED)
            .str.strptime(pl.Datetime, format=UTC_DATE_TIME_FORMAT)
            .dt.convert_time_zone(TIMEZONE_CHICAGO),
            pl.col(KEY_REPORTED_DATE).str.strptime(
                pl.Date, format=UCPD_MDY_KEY_DATE_FORMAT
            ),
            pl.col(KEY_VALIDATED_LOCATION)
            .str.split(",")
            .cast(pl.List(pl.Float64)),
            pl.col(KEY_VALIDATED_ADDRESS).str.to_titlecase(),
        )

    @staticmethod
    def _process_incidents(incidents: list[Incident]) -> pl.DataFrame:
        incident_list = []
        for i in incidents:
            record = {}
            for key, value in i.to_dict().items():
                if isinstance(value, GeoPoint):
                    record[key] = f"{value.latitude},{value.longitude}"
                    continue
                record[key] = value
            incident_list.append(record)

        return GoogleNBD._standardize_df(
            pl.from_dicts(incident_list, infer_schema_length=None)
        )

    @staticmethod
    def _get_stored_incidents() -> pl.DataFrame:
        dump = resources.files("incident_reporting").joinpath(
            *STORED_INCIDENTS_FILE
        )

        if not dump.is_file():
            return pl.DataFrame()

        # Every stored column is text, so none of them should be inferred.
        return GoogleNBD._standardize_df(
            pl.read_csv(gzip.decompress(dump.read_bytes()), infer_schema=False)
        )

    @staticmethod
    def _includes_excluded(i_type: str) -> bool:
        return not EXCLUDED_INCIDENT_TYPE_SET.isdisjoint(
            split_incident_types(i_type)
        )

    @staticmethod
    def _fetch_incidents_after(reported_date: date) -> list[Incident]:
        """Fetch incidents reported after a date. Needs an NDB context."""
        return (
            Incident.query(
                Incident.reported_date
                > reported_date.strftime(UCPD_MDY_KEY_DATE_FORMAT)
            )
            .order(-Incident.reported_date)
            .fetch()
        )

    def _get_incidents_back_x_days(
        self, date_limit: date | None = None, exclude: bool = False
    ) -> pl.DataFrame:
        if not date_limit:
            date_limit = date(2000, 1, 1)

        stored_df = self._get_stored_incidents()
        if not stored_df.is_empty():
            stored_df = stored_df.filter(
                pl.col(KEY_REPORTED_DATE) >= date_limit
            )

        with self.client.context():
            if stored_df.is_empty():
                result = self._process_incidents(
                    self._fetch_incidents_after(date_limit)
                )
            else:
                # Only the incidents newer than the stored file are queried.
                newer = self._fetch_incidents_after(
                    stored_df[KEY_REPORTED_DATE].max()
                )
                result = (
                    pl.concat(
                        [stored_df, self._process_incidents(newer)],
                        how="diagonal_relaxed",
                    )
                    if newer
                    else stored_df
                )

            if exclude:
                result = result.filter(
                    ~pl.col(KEY_TYPE).map_elements(
                        self._includes_excluded, return_dtype=pl.Boolean
                    )
                )

            return result.sort(
                [KEY_REPORTED_DATE, KEY_REPORTED], descending=True
            )

    def _get_recent_incidents(
        self, days: int, exclude: bool = False
    ) -> tuple[pl.DataFrame, list[str]]:
        df = self._get_incidents_back_x_days(
            date.today() - timedelta(days=days), exclude
        )
        return df, parse_incident_types(df[KEY_TYPE].to_list())

    def get_last_30_days_of_incidents(
        self, exclude: bool = False
    ) -> tuple[pl.DataFrame, list[str]]:
        return self._get_recent_incidents(30, exclude)

    def get_last_90_days_of_incidents(
        self, exclude: bool = False
    ) -> tuple[pl.DataFrame, list[str]]:
        return self._get_recent_incidents(90, exclude)

    def get_last_year_of_incidents(
        self, exclude: bool = False
    ) -> tuple[pl.DataFrame, list[str]]:
        return self._get_recent_incidents(365, exclude)

    def get_all_incidents(
        self, exclude: bool = False
    ) -> tuple[pl.DataFrame, list[str]]:
        df = self._get_incidents_back_x_days(exclude=exclude)
        return df, parse_incident_types(df[KEY_TYPE].to_list())
