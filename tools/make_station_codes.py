"""Write one QR code (SVG) per station, pointing to the phone check-in page of that station.

The station list comes from deploy/stations.json. Each code encodes
`<base-url>/c/<station_id>`, the same URL that is written to the station's NFC sticker.

Examples (from the repository root, with the dev venv active):
    python tools/make_station_codes.py --base-url http://abc.local:8000
    python tools/make_station_codes.py --base-url https://example.ngrok-free.app --out codes/
"""

import argparse
import json
from pathlib import Path
from urllib.parse import quote, urlsplit

import segno

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_STATIONS = REPO_ROOT / "deploy" / "stations.json"
DEFAULT_OUT = REPO_ROOT / "station-codes"


def checkin_url(base_url: str, station_id: str) -> str:
    """URL of the check-in page of one station, e.g. http://abc.local:8000/c/station-1."""
    base = base_url.strip().rstrip("/")
    parts = urlsplit(base)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise ValueError(f"base URL must start with http:// or https://, got {base_url!r}")
    if parts.query or parts.fragment:
        raise ValueError(f"base URL must not contain a query or fragment, got {base_url!r}")
    if not station_id:
        raise ValueError("station_id must not be empty")
    return f"{base}/c/{quote(station_id, safe='')}"


def load_station_ids(path: Path) -> list[str]:
    stations = json.loads(path.read_text(encoding="utf-8"))
    return [station["station_id"] for station in stations]


def write_codes(base_url: str, station_ids: list[str], out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for station_id in station_ids:
        target = out_dir / f"{station_id}.svg"
        # Level M survives small scratches on a print; a border of 4 is the spec minimum.
        qr = segno.make(checkin_url(base_url, station_id), error="m")
        qr.save(target, kind="svg", scale=10, border=4)
        written.append(target)
    return written


def main() -> None:
    parser = argparse.ArgumentParser(description="Write one QR code (SVG) per station")
    parser.add_argument(
        "--base-url",
        required=True,
        help="address of the backend as seen by a phone, e.g. http://abc.local:8000",
    )
    parser.add_argument("--stations", type=Path, default=DEFAULT_STATIONS)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="output folder")
    args = parser.parse_args()

    for path in write_codes(args.base_url, load_station_ids(args.stations), args.out):
        print(f"{path}: {checkin_url(args.base_url, path.stem)}")


if __name__ == "__main__":
    main()
