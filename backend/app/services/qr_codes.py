"""QR codes for the phone check-in: one code per station, pointing to `/c/<station_id>`."""

from urllib.parse import quote, urlsplit

import segno

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "0.0.0.0"}


def base_url(public_base_url: str, request_base_url: str) -> str:
    """Address a phone should open, without a trailing slash.

    `PUBLIC_BASE_URL` wins when it names a real host. When it is left at localhost (as on the
    demo Pi), the address the browser used for this page is taken instead: whoever opens the
    QR page via `http://<pi-ip>:8000` gets codes with that IP, which phones in the same
    network can reach.
    """
    configured = public_base_url.strip().rstrip("/")
    if urlsplit(configured).hostname not in LOCAL_HOSTS:
        return configured
    return request_base_url.strip().rstrip("/")


def checkin_url(base: str, station_id: str) -> str:
    return f"{base}/c/{quote(station_id, safe='')}"


def qr_svg(url: str, title: str) -> str:
    """Inline SVG of the QR code that scales with the page (viewBox, no fixed size).

    Level M survives small scratches on a print; a border of 4 modules is the spec minimum.
    """
    qr = segno.make(url, error="m")
    return qr.svg_inline(scale=8, border=4, dark="#000", light="#fff", omitsize=True, title=title)
