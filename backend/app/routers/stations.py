"""Checkpoint metadata and latest conditions."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, status
from sqlmodel import Session

from app.db import get_session
from app.models import Station
from app.schemas import StationHistory, StationResponse
from app.services import history, influx
from app.services.stations import list_stations

router = APIRouter(prefix="/api", tags=["stations"])


def get_latest_readings(request: Request) -> dict[str, dict[str, Any]]:
    """Dependency, so tests can replace InfluxDB with fixed data."""
    return influx.latest_readings(
        request.app.state.influx, request.app.state.settings.influxdb_bucket
    )


@router.get("/stations", summary="Checkpoints with location and current conditions")
def get_stations(
    session: Annotated[Session, Depends(get_session)],
    latest: Annotated[dict[str, dict[str, Any]], Depends(get_latest_readings)],
) -> list[StationResponse]:
    """All checkpoints with their coordinates and the newest reading.

    `latest` is null for a station that has not sent any data in the last 30 days, or when
    the time-series database is not reachable.
    """
    return [
        StationResponse(**station.model_dump(), latest=latest.get(station.station_id))
        for station in list_stations(session)
    ]


@router.get(
    "/stations/{station_id}/history",
    summary="Sensor history of a checkpoint",
    responses={
        404: {"description": "Unknown station"},
        503: {"description": "Time-series database not reachable"},
    },
)
def get_station_history(
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    station_id: Annotated[str, Path(pattern=r"^[A-Za-z0-9_-]{1,64}$")],
    hours: Annotated[int, Query(ge=1, le=168, description="Time span up to now")] = 24,
) -> StationHistory:
    """Average temperature, humidity and light per time bucket over the last `hours`.

    The bucket size is chosen so that the chart has at most about 150 points (10 min for
    24 h). Used by the chart page `/history/<station_id>`.
    """
    if session.get(Station, station_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Unknown station")
    settings = request.app.state.settings
    points = history.station_history(
        request.app.state.influx, settings.influxdb_bucket, station_id, hours
    )
    if points is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, detail="Time-series database not reachable"
        )
    return StationHistory(
        station_id=station_id,
        hours=hours,
        bucket_minutes=history.bucket_minutes(hours),
        points=points,
    )
