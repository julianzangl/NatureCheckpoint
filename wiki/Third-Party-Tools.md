# Third-Party Tools

Tools chosen in [docs/architecture.md](https://github.com/julianzangl/NatureCheckpoint/blob/main/docs/architecture.md#2-decisions). Pinned versions are in `backend/requirements.txt`, `sensor-node/requirements*.txt` and `requirements-dev.txt`.

## Hardware

| Tool | Purpose | Link |
|---|---|---|
| grove.py | Grove Base HAT ADC (light sensor) and the 16x2 LCD | https://github.com/Seeed-Studio/grove.py |
| lgpio | Our own DHT11 driver on the Raspberry Pi 5 | https://abyz.me.uk/lg/py_lgpio.html |
| gpiozero | Status LED | https://gpiozero.readthedocs.io/ |
| smbus2 | I2C access to the NFC readers (M5Stack Unit RFID 2) | https://pypi.org/project/smbus2/ |
| rpi-lgpio | `RPi.GPIO` API for grove.py on the Pi 5 | https://pypi.org/project/rpi-lgpio/ |

## Communication

| Tool | Purpose | Link |
|---|---|---|
| Eclipse Mosquitto 2 | Local MQTT broker | https://mosquitto.org/ |
| paho-mqtt 2.x | MQTT client in Python | https://pypi.org/project/paho-mqtt/ |
| mosquitto-clients | `mosquitto_pub` in `health.sh` | https://mosquitto.org/ |

## Backend and web app

| Tool | Purpose | Link |
|---|---|---|
| FastAPI + Uvicorn | REST API, OpenAPI docs, web pages | https://fastapi.tiangolo.com/ |
| SQLModel (SQLite) | Stations, visitors, check-ins, vouchers | https://sqlmodel.tiangolo.com/ |
| Jinja2 | Server-rendered pages | https://jinja.palletsprojects.com/ |
| Pico.css | Minimal styling, no build step | https://picocss.com/ |
| Leaflet + OpenStreetMap | Checkpoint map | https://leafletjs.com/ |
| influxdb-client | Write and query InfluxDB | https://github.com/influxdata/influxdb-client-python |
| httpx | Calls to external APIs | https://www.python-httpx.org/ |

## Storage and visualisation

| Tool | Purpose | Link |
|---|---|---|
| InfluxDB 2.7 | Time-series storage | https://docs.influxdata.com/influxdb/v2/ |
| Grafana | Dashboards, provisioned from files | https://grafana.com/docs/grafana/latest/administration/provisioning/ |

## Deployment and quality

| Tool | Purpose | Link |
|---|---|---|
| systemd | Demo deployment on the Pi: backend, ingest, sensor node, health timer | - |
| Docker Compose | Alternative: server stack on a laptop | https://docs.docker.com/compose/ |
| ruff | Lint and format | https://docs.astral.sh/ruff/ |
| pytest | Tests | https://docs.pytest.org/ |
| GitHub Actions | CI on every pull request | https://docs.github.com/actions |

## Open data

| Source | Data | Link |
|---|---|---|
| Open-Meteo | Current weather and UV index (no key) | https://open-meteo.com/ |

Open Data Euskadi (air quality) and Bilbao Open Data (Anillo Verde route) were evaluated but are not used in the MVP. See [Data and Dashboards](Data-and-Dashboards#external-data).

## Other

| Tool | Purpose |
|---|---|
| i2c-tools | `i2cdetect`, `i2cget` to check the I2C devices on the Pi |
| segno | QR codes for the station check-in URLs (`tools/make_station_codes.py`) |
| NFC Tools (mobile app) | Write and lock the NFC stickers with the check-in URL |
| httpx | Pi provisioning script (`deploy/pi/provision_native.py`) |
