import json

import pytest
from make_station_codes import checkin_url, load_station_ids, write_codes


@pytest.mark.parametrize(
    "base_url",
    ["http://abc.local:8000", "http://abc.local:8000/", "  http://abc.local:8000//  "],
)
def test_checkin_url_joins_base_and_station(base_url):
    assert checkin_url(base_url, "station-1") == "http://abc.local:8000/c/station-1"


def test_checkin_url_keeps_https_and_path_prefix():
    url = checkin_url("https://park.example.org/nc", "station-2")
    assert url == "https://park.example.org/nc/c/station-2"


def test_checkin_url_escapes_station_id():
    assert checkin_url("http://pi:8000", "a b/c") == "http://pi:8000/c/a%20b%2Fc"


@pytest.mark.parametrize(
    "base_url",
    ["abc.local:8000", "ftp://abc.local", "http://", "http://pi:8000/?x=1", "http://pi:8000/#a"],
)
def test_checkin_url_rejects_bad_base_url(base_url):
    with pytest.raises(ValueError):
        checkin_url(base_url, "station-1")


def test_checkin_url_rejects_empty_station():
    with pytest.raises(ValueError):
        checkin_url("http://pi:8000", "")


def test_load_station_ids(tmp_path):
    path = tmp_path / "stations.json"
    path.write_text(
        json.dumps([{"station_id": "station-1", "name": "A"}, {"station_id": "station-2"}]),
        encoding="utf-8",
    )
    assert load_station_ids(path) == ["station-1", "station-2"]


def test_write_codes_writes_one_svg_per_station(tmp_path):
    out = tmp_path / "codes"
    paths = write_codes("http://pi:8000", ["station-1", "station-2"], out)

    assert [p.name for p in paths] == ["station-1.svg", "station-2.svg"]
    for path in paths:
        assert path.read_text(encoding="utf-8").lstrip().startswith(("<?xml", "<svg"))
