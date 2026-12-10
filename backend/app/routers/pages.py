"""Visitor pages: check-in (#18), check-in QR codes (#58), history chart (#53), privacy (#34)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import HTMLResponse
from sqlmodel import Session

from app.db import get_session
from app.models import Station
from app.services import qr_codes
from app.services.stations import list_stations
from app.templating import templates

router = APIRouter(tags=["pages"])


@router.get("/c/{station_id}", response_class=HTMLResponse, summary="Check-in page")
def checkin_page(
    station_id: str, request: Request, session: Annotated[Session, Depends(get_session)]
) -> HTMLResponse:
    """Opened by the NFC tag of a checkpoint. The page sends `POST /api/checkins` itself."""
    station = session.get(Station, station_id)
    if station is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Unknown station")
    goal = request.app.state.settings.reward_stamps
    return templates.TemplateResponse(request, "checkin.html", {"station": station, "goal": goal})


def _station_code(station: Station, base: str) -> dict[str, str]:
    url = qr_codes.checkin_url(base, station.station_id)
    return {"url": url, "svg": qr_codes.qr_svg(url, f"Check-in QR code for {station.name}")}


def _base_url(request: Request) -> str:
    return qr_codes.base_url(request.app.state.settings.public_base_url, str(request.base_url))


@router.get("/qr", response_class=HTMLResponse, summary="Check-in QR codes of all stations")
def qr_overview_page(
    request: Request, session: Annotated[Session, Depends(get_session)]
) -> HTMLResponse:
    """One QR code per station on one page, to print or to show on a screen."""
    base = _base_url(request)
    stations = [(s, _station_code(s, base)) for s in list_stations(session)]
    return templates.TemplateResponse(request, "qr.html", {"stations": stations})


@router.get("/qr/{station_id}", response_class=HTMLResponse, summary="Check-in QR code")
def qr_page(
    station_id: str, request: Request, session: Annotated[Session, Depends(get_session)]
) -> HTMLResponse:
    """Large QR code of one station. A phone camera opens `/c/<station_id>` from it."""
    station = session.get(Station, station_id)
    if station is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Unknown station")
    code = _station_code(station, _base_url(request))
    return templates.TemplateResponse(request, "qr.html", {"stations": [(station, code)]})


@router.get("/history/{station_id}", response_class=HTMLResponse, summary="Sensor history chart")
def history_page(
    station_id: str, request: Request, session: Annotated[Session, Depends(get_session)]
) -> HTMLResponse:
    """Chart of the last hours. The page loads `GET /api/stations/<id>/history` itself."""
    station = session.get(Station, station_id)
    if station is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Unknown station")
    return templates.TemplateResponse(request, "history.html", {"station": station})


@router.get("/privacy", response_class=HTMLResponse, summary="Privacy notice")
def privacy_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, "privacy.html")
