"""The FastAPI application that presents the scraped UCPD incident data."""

import json
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date
from http import HTTPMethod, HTTPStatus
from pathlib import Path
from threading import Lock
from typing import Annotated

import polars as pl
from cachetools import TTLCache, cached
from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import (
    HTMLResponse,
    JSONResponse,
    Response,
    StreamingResponse,
)
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from incident_reporting.external.google_logger import init_logger
from incident_reporting.external.google_nbd import GoogleNBD
from incident_reporting.utils.clustering import (
    CATEGORIES,
    create_cluster_map,
)
from incident_reporting.utils.constants import (
    CSV_DATE_TIME_FORMAT,
    ENV_GOATCOUNTER_CODE,
    KEY_REPORTED,
    KEY_REPORTED_DATE,
    KEY_SEASON,
    KEY_TYPE,
    KEY_VALIDATED_ADDRESS,
    KEY_VALIDATED_LOCATION,
    SEASON_OPTIONS,
    TABLE_DATE_TIME_FORMAT,
    TYPE_INFORMATION,
    UCPD_DATE_FORMAT,
    UCPD_MDY_DATE_FORMAT,
)
from incident_reporting.utils.incident_types import count_incident_types
from incident_reporting.utils.season_functions import (
    create_hour_and_breakdown_counts,
    create_seasonal_incident_totals,
)

# Since there are a LARGE number of incident types, the yearly counts are
# limited to types that have a frequency higher than this.
MINIMUM_YEARLY_TYPE_COUNT = 20
SEASON_NAMES = ("fall", "spring", "summer", "total", "winter")
# Clustering takes a while and the data changes rarely, so reuse the result.
CLUSTER_CACHE_SECONDS = 60 * 60
cluster_cache: TTLCache = TTLCache(maxsize=1, ttl=CLUSTER_CACHE_SECONDS)

base_dir = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Set up logging and the Datastore client when the application starts."""
    init_logger()
    app.state.client = GoogleNBD()
    yield


app = FastAPI(lifespan=lifespan)

app.mount(
    "/static",
    StaticFiles(directory=str(Path(base_dir, "static"))),
    name="static",
)
templates = Jinja2Templates(directory=str(Path(base_dir, "templates")))
templates.env.globals["goatcounter_code"] = ENV_GOATCOUNTER_CODE

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://0.0.0.0:8000",
        "https://0.0.0.0:8000",
        "https://total-thinker-381819.uc.r.appspot.com/",
        "https://ucpd-incident-reporter.michplunkett.com/",
    ],
    allow_credentials=True,
    allow_methods=[HTTPMethod.GET],
    allow_headers=["*"],
)


def get_client(request: Request) -> GoogleNBD:
    """Provide the Datastore client. Tests override this dependency."""
    return request.app.state.client


IncidentClient = Annotated[GoogleNBD, Depends(get_client)]


def get_client_ip(request: Request) -> str:
    """Find the IP address of the visitor, even behind a proxy."""
    forwarded_for = request.headers.get("X-Forwarded-For")

    if forwarded_for:
        # X-Forwarded-For may contain multiple IPs, the first one is the
        # client's IP.
        return forwarded_for.split(",")[0].strip()

    # If the X-Forwarded-For header is not available, fall back to
    # request.client, which is missing for some kinds of connections.
    return request.client.host if request.client else "unknown"


def log_page_visit(page: str, request: Request) -> None:
    logging.info(
        "%s requested from this IP address: %s", page, get_client_ip(request)
    )


def serialize_map_incidents(df: pl.DataFrame) -> list[dict]:
    """Convert incidents with valid addresses into JSON-friendly dicts."""
    incidents = df.filter(pl.col(KEY_VALIDATED_ADDRESS) != "").to_dicts()
    for incident in incidents:
        incident[KEY_REPORTED] = incident[KEY_REPORTED].strftime(
            UCPD_MDY_DATE_FORMAT
        )
        incident[KEY_REPORTED_DATE] = incident[KEY_REPORTED_DATE].strftime(
            UCPD_DATE_FORMAT
        )
    return incidents


def incidents_to_csv(df: pl.DataFrame) -> str:
    """Write incidents as CSV, with the location as "latitude,longitude"."""
    location = pl.col(KEY_VALIDATED_LOCATION).cast(pl.List(pl.String))
    return df.with_columns(location.list.join(",")).write_csv(
        datetime_format=CSV_DATE_TIME_FORMAT
    )


def rank_yearly_type_counts(incident_types: list[str]) -> list[tuple[str, int]]:
    """Rank the types seen more than the minimum number of times."""
    counts = count_incident_types(incident_types)
    return [
        (i_type, count)
        for i_type, count in counts.most_common()
        if count > MINIMUM_YEARLY_TYPE_COUNT and i_type != TYPE_INFORMATION
    ]


@cached(cluster_cache, key=lambda _client: "clusters", lock=Lock())
def get_cluster_map(client: GoogleNBD) -> dict:
    """Cluster all incidents, including the privacy-sensitive types.

    Only counts per hexagon are returned, and never fewer than MIN_HEX_COUNT.
    """
    df, _ = client.get_all_incidents()
    return create_cluster_map(
        df.select(
            KEY_TYPE,
            KEY_SEASON,
            KEY_VALIDATED_LOCATION,
            KEY_VALIDATED_ADDRESS,
        ).iter_rows()
    )


@app.get("/", response_class=HTMLResponse, status_code=HTTPStatus.OK)
def home(request: Request) -> Response:
    log_page_visit("Home page", request)
    return templates.TemplateResponse(request, "home.html")


@app.get("/status", response_class=JSONResponse, status_code=HTTPStatus.OK)
def status() -> JSONResponse:
    logging.debug("Successful status check.")
    return JSONResponse(content="Everything is 💯")


@app.get(
    "/thirty_day_map", response_class=HTMLResponse, status_code=HTTPStatus.OK
)
def thirty_day_map(request: Request, client: IncidentClient) -> Response:
    _, types = client.get_last_30_days_of_incidents(True)
    types = sorted(t for t in types if t != TYPE_INFORMATION)

    return templates.TemplateResponse(
        request, "thirty_day_map.html", {"types": types}
    )


@app.get(
    "/incidents/map", response_class=JSONResponse, status_code=HTTPStatus.OK
)
def get_map_incidents(request: Request, client: IncidentClient) -> JSONResponse:
    log_page_visit("Incident map", request)
    df, _ = client.get_last_30_days_of_incidents(True)

    return JSONResponse(content={"incidents": serialize_map_incidents(df)})


@app.get(
    "/hourly_summation", response_class=HTMLResponse, status_code=HTTPStatus.OK
)
def hourly_summation(request: Request) -> Response:
    log_page_visit("Hourly summation", request)
    return templates.TemplateResponse(
        request, "hourly_summation.html", {"seasons": SEASON_OPTIONS}
    )


@app.get(
    "/incidents/hourly", response_class=JSONResponse, status_code=HTTPStatus.OK
)
def get_hourly_incidents(client: IncidentClient) -> JSONResponse:
    # Create incident type totals by hour per season, then break those totals
    # down to counts by hour and breakdowns per hour.
    seasonal_totals = create_seasonal_incident_totals(
        *client.get_all_incidents()
    )

    content = {}
    for name, hours in zip(SEASON_NAMES, seasonal_totals, strict=True):
        hour_counts, breakdown_counts = create_hour_and_breakdown_counts(
            hours, name == "total"
        )
        content[f"{name}_hour_counts"] = hour_counts
        content[f"{name}_breakdown_counts"] = breakdown_counts

    return JSONResponse(content=content)


@app.get(
    "/hex_clusters", response_class=HTMLResponse, status_code=HTTPStatus.OK
)
def hex_clusters(request: Request) -> Response:
    log_page_visit("Hex clusters", request)
    return templates.TemplateResponse(
        request,
        "hex_clusters.html",
        {"categories": CATEGORIES, "seasons": SEASON_OPTIONS},
    )


@app.get(
    "/incidents/clusters",
    response_class=JSONResponse,
    status_code=HTTPStatus.OK,
)
def get_incident_clusters(client: IncidentClient) -> JSONResponse:
    return JSONResponse(content=get_cluster_map(client))


@app.get(
    "/yearly_table", response_class=HTMLResponse, status_code=HTTPStatus.OK
)
def yearly_table(request: Request) -> Response:
    log_page_visit("Yearly table", request)
    return templates.TemplateResponse(request, "yearly_table.html")


@app.get(
    "/yearly_summation", response_class=HTMLResponse, status_code=HTTPStatus.OK
)
def yearly_summation(request: Request) -> Response:
    log_page_visit("Yearly summation", request)
    return templates.TemplateResponse(request, "yearly_summation.html")


@app.get(
    "/incidents/yearly",
    response_class=JSONResponse,
    status_code=HTTPStatus.OK,
)
def get_yearly_incidents(client: IncidentClient) -> JSONResponse:
    df, _ = client.get_last_year_of_incidents()

    incidents = df.to_dicts()
    for incident in incidents:
        incident[KEY_REPORTED] = incident[KEY_REPORTED].strftime(
            TABLE_DATE_TIME_FORMAT
        )

    return JSONResponse(
        content={"incidents": json.dumps(incidents, default=str)}
    )


@app.get(
    "/incidents/yearly/counts",
    response_class=JSONResponse,
    status_code=HTTPStatus.OK,
)
def get_yearly_incident_counts(client: IncidentClient) -> JSONResponse:
    df, _ = client.get_last_year_of_incidents(True)
    type_counts = rank_yearly_type_counts(df[KEY_TYPE].to_list())

    return JSONResponse(
        content={
            "counts": [count for _, count in type_counts],
            "types": [i_type for i_type, _ in type_counts],
        }
    )


@app.get(
    "/incidents/all",
    response_class=StreamingResponse,
    status_code=HTTPStatus.OK,
)
def get_all_incidents_as_file(
    request: Request, client: IncidentClient
) -> StreamingResponse:
    log_page_visit("All incidents CSV", request)
    df, _ = client.get_last_year_of_incidents()
    today = date.today().strftime("%m-%d-%Y")
    headers = {
        "Content-Disposition": f"attachment; filename=ucpd-incident-data.{today}.csv"
    }

    return StreamingResponse(
        iter([incidents_to_csv(df)]),
        media_type="text/csv",
        headers=headers,
    )
