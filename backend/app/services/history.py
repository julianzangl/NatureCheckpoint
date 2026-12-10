"""Sensor history of one station for the chart (#53): averages per time bucket from InfluxDB."""

import json
import logging
from collections.abc import Iterable
from datetime import datetime
from typing import Any

from influxdb_client import InfluxDBClient

log = logging.getLogger(__name__)

HISTORY_FIELDS = ("temperature", "humidity", "light")
MAX_POINTS = 150
# Bucket sizes a chart reader can make sense of. The smallest one that keeps the number of
# points at or below MAX_POINTS is used.
BUCKET_MINUTES = (1, 2, 5, 10, 15, 30, 60, 120)

HISTORY_QUERY = """
from(bucket: {bucket})
  |> range(start: -{hours}h)
  |> filter(fn: (r) => r._measurement == "environment" and r.station_id == {station})
  |> filter(fn: (r) => r._field == "temperature" or r._field == "humidity" or r._field == "light")
  |> aggregateWindow(every: {every}m, fn: mean, createEmpty: false)
  |> keep(columns: ["_time", "_field", "_value"])
"""

Row = tuple[datetime, str, Any]


def bucket_minutes(hours: int) -> int:
    """Smallest bucket size that keeps a chart over `hours` at or below MAX_POINTS points."""
    for minutes in BUCKET_MINUTES:
        if hours * 60 / minutes <= MAX_POINTS:
            return minutes
    return BUCKET_MINUTES[-1]


def rows_to_points(rows: Iterable[Row]) -> list[dict[str, Any]]:
    """Turn `(time, field, mean)` rows into one point per time, sorted by time.

    A sensor without data in a bucket stays None, so the chart shows a gap instead of a
    made-up value.
    """
    points: dict[datetime, dict[str, Any]] = {}
    for time, field, value in rows:
        if field not in HISTORY_FIELDS or not isinstance(value, int | float):
            continue
        point = points.setdefault(time, {"time": time, **dict.fromkeys(HISTORY_FIELDS)})
        point[field] = round(float(value), 2)
    return [points[time] for time in sorted(points)]


def station_history(
    client: InfluxDBClient | None, bucket: str, station_id: str, hours: int
) -> list[dict[str, Any]] | None:
    """History of one station, or None if InfluxDB is not configured or not reachable."""
    if client is None:
        return None
    query = HISTORY_QUERY.format(
        bucket=json.dumps(bucket),
        hours=int(hours),
        station=json.dumps(station_id),
        every=bucket_minutes(hours),
    )
    try:
        tables = client.query_api().query(query)
    except Exception:
        log.exception("could not read the history of %s from InfluxDB", station_id)
        return None
    return rows_to_points(
        (record.get_time(), record.get_field(), record.get_value())
        for table in tables
        for record in table.records
    )
