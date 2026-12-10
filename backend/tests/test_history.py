from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.services.history import (
    MAX_POINTS,
    bucket_minutes,
    rows_to_points,
    station_history,
)

T0 = datetime(2026, 12, 10, 10, 0, tzinfo=UTC)


def at(minutes: int) -> datetime:
    return T0 + timedelta(minutes=minutes)


class FakeInflux:
    """Stands in for InfluxDBClient: records the query, returns fixed rows or raises."""

    def __init__(self, rows=(), error: Exception | None = None) -> None:
        self.rows, self.error, self.queries = list(rows), error, []

    def query_api(self):
        return self

    def close(self) -> None:
        pass

    def query(self, query: str):
        self.queries.append(query)
        if self.error:
            raise self.error
        records = [
            SimpleNamespace(
                get_time=lambda t=t: t, get_field=lambda f=f: f, get_value=lambda v=v: v
            )
            for t, f, v in self.rows
        ]
        return [SimpleNamespace(records=records)]


@pytest.fixture
def make_client(park_settings: Settings):
    clients: list[TestClient] = []

    def make(influx) -> TestClient:
        app = create_app(park_settings)
        client = TestClient(app)
        client.__enter__()  # runs the lifespan: database and stations
        app.state.influx = influx  # after the lifespan, which sets None without a token
        clients.append(client)
        return client

    yield make
    for client in clients:
        client.__exit__(None, None, None)


# --- bucket size ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("hours", "minutes"),
    [(1, 1), (2, 1), (3, 2), (6, 5), (12, 5), (24, 10), (48, 30), (72, 30), (168, 120)],
)
def test_bucket_minutes(hours: int, minutes: int) -> None:
    assert bucket_minutes(hours) == minutes


@pytest.mark.parametrize("hours", range(1, 169))
def test_chart_never_has_more_than_max_points(hours: int) -> None:
    assert hours * 60 / bucket_minutes(hours) <= MAX_POINTS


# --- rows to points -------------------------------------------------------------------------


def test_rows_are_grouped_by_time_and_sorted() -> None:
    rows = [
        (at(10), "temperature", 17.456),
        (at(0), "humidity", 60.0),
        (at(0), "temperature", 16.0),
        (at(10), "humidity", 61.0),
        (at(10), "light", 540),
        (at(0), "light", 500.0),
    ]

    assert rows_to_points(rows) == [
        {"time": at(0), "temperature": 16.0, "humidity": 60.0, "light": 500.0},
        {"time": at(10), "temperature": 17.46, "humidity": 61.0, "light": 540.0},
    ]


def test_missing_sensor_in_a_bucket_stays_none() -> None:
    rows = [(at(0), "temperature", 16.0), (at(0), "light", 300.0)]

    assert rows_to_points(rows) == [
        {"time": at(0), "temperature": 16.0, "humidity": None, "light": 300.0}
    ]


def test_unknown_fields_and_non_numbers_are_ignored() -> None:
    rows = [(at(0), "condition", "good"), (at(0), "temperature", None), (at(0), "uptime", 5)]

    assert rows_to_points(rows) == []


# --- query ----------------------------------------------------------------------------------


def test_query_uses_bucket_station_and_window() -> None:
    influx = FakeInflux()

    assert station_history(influx, "environment", "station-1", 24) == []

    query = influx.queries[0]
    assert 'from(bucket: "environment")' in query
    assert "range(start: -24h)" in query
    assert 'r.station_id == "station-1"' in query
    assert "aggregateWindow(every: 10m, fn: mean" in query


def test_station_id_is_quoted_as_a_flux_string() -> None:
    influx = FakeInflux()

    station_history(influx, "environment", 'x" or true or "', 1)

    assert 'r.station_id == "x\\" or true or \\""' in influx.queries[0]


def test_no_client_or_influx_error_gives_none() -> None:
    assert station_history(None, "environment", "station-1", 24) is None
    assert (
        station_history(FakeInflux(error=OSError("down")), "environment", "station-1", 24) is None
    )


# --- endpoint and page ----------------------------------------------------------------------


def test_history_endpoint(make_client) -> None:
    client = make_client(FakeInflux([(at(0), "temperature", 16.0), (at(10), "temperature", 17.0)]))

    response = client.get("/api/stations/station-1/history", params={"hours": 6})

    assert response.status_code == 200
    body = response.json()
    assert body["station_id"] == "station-1"
    assert body["hours"] == 6
    assert body["bucket_minutes"] == 5
    assert [p["temperature"] for p in body["points"]] == [16.0, 17.0]
    assert body["points"][0]["humidity"] is None


def test_history_defaults_to_24_hours(make_client) -> None:
    influx = FakeInflux()

    body = make_client(influx).get("/api/stations/station-2/history").json()

    assert body == {"station_id": "station-2", "hours": 24, "bucket_minutes": 10, "points": []}


def test_unknown_station_is_404(make_client) -> None:
    response = make_client(FakeInflux()).get("/api/stations/station-9/history")

    assert response.status_code == 404


@pytest.mark.parametrize("hours", [0, 169, "abc"])
def test_invalid_hours_is_422(make_client, hours) -> None:
    response = make_client(FakeInflux()).get(
        "/api/stations/station-1/history", params={"hours": hours}
    )

    assert response.status_code == 422


def test_influx_unavailable_is_503(make_client) -> None:
    assert make_client(None).get("/api/stations/station-1/history").status_code == 503
    client = make_client(FakeInflux(error=OSError("down")))
    assert client.get("/api/stations/station-1/history").status_code == 503


def test_history_page(make_client) -> None:
    response = make_client(None).get("/history/station-1")

    assert response.status_code == 200
    assert "Duck pond" in response.text
    assert "chart.js@4.4.7" in response.text
    assert 'window.NC_STATION_ID = "station-1"' in response.text


def test_history_page_unknown_station_is_404(make_client) -> None:
    assert make_client(None).get("/history/station-9").status_code == 404


def test_map_popup_links_to_the_chart(make_client) -> None:
    script = make_client(None).get("/static/map.js").text

    assert "/history/" in script
