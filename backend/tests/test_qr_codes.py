import pytest

from app.config import Settings
from app.services.qr_codes import base_url, checkin_url, qr_svg


@pytest.mark.parametrize(
    "public",
    ["http://localhost:8000", "http://127.0.0.1:8000/", "http://0.0.0.0:8000", "http://[::1]:8000"],
)
def test_local_public_url_falls_back_to_the_request_address(public: str) -> None:
    assert base_url(public, "http://10.0.0.5:8000/") == "http://10.0.0.5:8000"


def test_real_public_url_wins_over_the_request_address() -> None:
    assert base_url("https://park.example.org/", "http://10.0.0.5:8000/") == (
        "https://park.example.org"
    )


def test_checkin_url_escapes_the_station_id() -> None:
    assert checkin_url("http://pi:8000", "station-1") == "http://pi:8000/c/station-1"
    assert checkin_url("http://pi:8000", "a b/c") == "http://pi:8000/c/a%20b%2Fc"


def test_qr_svg_scales_with_the_page() -> None:
    svg = qr_svg("http://pi:8000/c/station-1", "Check-in QR code")

    assert svg.startswith("<svg viewBox=")
    assert "<title>Check-in QR code</title>" in svg
    assert "width=" not in svg.split(">", 1)[0]


@pytest.fixture
def settings(park_settings: Settings) -> Settings:
    return park_settings


def test_qr_page_of_one_station(client) -> None:
    response = client.get("/qr/station-1")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "Duck pond" in response.text
    assert "<svg" in response.text
    assert "http://testserver/c/station-1" in response.text


def test_qr_page_of_unknown_station_is_404(client) -> None:
    assert client.get("/qr/station-99").status_code == 404


def test_qr_overview_shows_every_station(client) -> None:
    response = client.get("/qr")

    assert response.status_code == 200
    assert response.text.count("<svg") == 2
    assert "http://testserver/c/station-1" in response.text
    assert "http://testserver/c/station-2" in response.text


def test_qr_page_uses_the_address_of_the_request(client) -> None:
    client.app.state.settings.public_base_url = "http://localhost:8000"

    response = client.get("/qr/station-2", headers={"host": "10.0.0.5:8000"})

    assert "http://10.0.0.5:8000/c/station-2" in response.text


def test_qr_page_does_not_stamp(client) -> None:
    client.get("/qr/station-1")

    assert client.get("/api/progress").json()["stamps"] == 0


def test_map_links_the_qr_codes(client) -> None:
    assert 'href="/qr"' in client.get("/map").text
    assert "/qr/" in client.get("/static/map.js").text
