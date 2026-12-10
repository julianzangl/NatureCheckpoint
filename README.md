# NatureCheckpoint

**IoT checkpoints that motivate people in Bilbao to spend more time in green spaces.**

Visitors tap a card on a small checkpoint in a park (or open its page on their phone) and collect a digital stamp. Stamps collected during a month unlock a (simulated) reward. At the same time, every checkpoint measures local environmental conditions, rates them as *good / fair / poor for a walk* and shows the result on an LED, so people get useful information on site without staring at their phone.

Final project of the course *End-to-end system solution for the Internet of Things 2026-27*, theme **"IoT for Reconnecting with Nature"**.

| | |
|---|---|
| **Status** | MVP complete (Sprint 3, release `v1.0`). Tested end to end on a Raspberry Pi 5 with the real hardware. |
| **Project board** | [Nature Checkpoint Kanban](https://github.com/users/julianzangl/projects/2) |
| **Documentation** | [Wiki](https://github.com/julianzangl/NatureCheckpoint/wiki) |
| **Proposal** | [IoT Challenge proposal (PDF)](docs/IoT_Challenge_Chahil_Sylkaj_Zangl.pdf) |

---

## Contents

- [What the system does](#what-the-system-does)
- [MVP scope](#mvp-scope)
- [Architecture](#architecture)
- [Hardware: sensors and actuators](#hardware-sensors-and-actuators)
- [Tech stack](#tech-stack)
- [Repository structure](#repository-structure)
- [Getting started](#getting-started)
- [Interfaces](#interfaces)
- [Privacy](#privacy)
- [Project management](#project-management)
- [Team](#team)

---

## What the system does

The demo park has **two checkpoints**. A checkpoint is a Raspberry Pi 5 with Grove sensors, a status LED, a 16x2 LCD and an NFC card reader. For the demo, one Pi carries both card readers and publishes its readings for both checkpoints ([decision D22](docs/architecture.md#2-decisions)).

**1. Sensor flow: "Is now a good time for a walk?"**

1. The sensor node reads temperature, humidity and light every 10 s.
2. Missing or out-of-range values are discarded.
3. The readings are rated as **good / fair / poor** walk conditions and shown on the LED and the LCD immediately, without waiting for the server. A sensor fault has its own LED state.
4. The readings are published via MQTT, stored in InfluxDB and shown in Grafana and on a map in the web app.

**2. Stamp flow: "Collect stamps, unlock a reward"**

There are two ways to check in:

| | Card at the reader (main flow) | Phone in the browser |
|---|---|---|
| How | Tap any 13.56 MHz card (e.g. campus card, key fob) on the checkpoint's reader | Scan the station's QR code or tap its NFC sticker; both open `http://<pi>:8000/c/<station_id>`. The phone must be in the same network as the Pi. |
| Pseudonym | Salted SHA-256 hash of the card UID, made on the Pi. The UID never leaves the Pi. | Random UUID in the `nc_visitor` cookie |
| Request | The Pi calls `POST /api/checkins/card` with a device token | The page calls `POST /api/checkins` |
| Feedback | LCD, e.g. `Stamp! 4/6` | Web page with progress bar |

`python tools/make_station_codes.py --base-url http://abc.local:8000` writes the QR codes; how to print them and write the NFC stickers: [Wiki → Hardware and Wiring](https://github.com/julianzangl/NatureCheckpoint/wiki/Hardware-and-Wiring#phone-check-in-qr-code-and-nfc-sticker).

Phones cannot be used on the reader itself: a phone shows the reader a new random ID on every tap (and iPhones cannot be read like a card at all). The Pi detects random IDs and does not create a check-in.

The backend applies the same rules to both ways:

1. Max. **one stamp per station and day** (Europe/Madrid). Repeated taps return `already_stamped`.
2. With **6 stamps at 2 or more different stations** in a calendar month, the visitor gets a mock voucher `NC-XXXXXXXX` (on the LCD or the web page).
3. Max. 10 check-in requests per visitor per minute.

There is no name, no email and no GPS tracking.

## MVP scope

The MVP is done when:

1. A sensor reading changes the local LED state.
2. A card tap at a checkpoint creates a check-in that is stored in the backend.
3. Duplicate check-ins are handled according to the documented rules.
4. Monthly progress unlocks a mock reward.
5. The dashboard shows sensor history and check-in counts.
6. A visitor can finish the interaction in seconds and put the phone away.

Not part of the MVP: solar power, outdoor-certified enclosures, LoRaWAN, real partner vouchers, secure NTAG 424 DNA tags and a city-wide deployment. These are described as future work in the [proposal](docs/IoT_Challenge_Chahil_Sylkaj_Zangl.pdf).

## Architecture

```mermaid
flowchart LR
    subgraph PI["Checkpoint - Raspberry Pi 5 (systemd)"]
        S["Grove sensors<br/>DHT11, light"] --> SN["sensor-node<br/>(Python)"]
        SN --> OUT["Status LED + LCD"]
        NFC["2x NFC card reader"] --> SN
        H["health.sh<br/>(timer)"]
    end

    SN -- "MQTT / JSON" --> MQ["Mosquitto"]
    H -- "MQTT / JSON" --> MQ
    MQ --> ING["mqtt-ingest"] --> TS[("InfluxDB")]
    TS --> GF["Grafana<br/>2 dashboards"]
    SN -- "REST: card check-in" --> BE["Backend (FastAPI)<br/>API + web pages"]
    Phone["Visitor phone"] -- "REST / HTML" --> BE
    BE --> DB[("SQLite<br/>stations, check-ins, vouchers")]
    TS --> BE
    BE -- "check-in counts" --> TS
    EXT["Open-Meteo"] --> BE
```

In the demo, Mosquitto, InfluxDB and Grafana run as system services on the same Pi, and backend and ingest run from the project venv with systemd. On a laptop, Docker Compose in `deploy/` runs the same server stack.

All technical decisions, interface contracts and the repository layout are in [docs/architecture.md](docs/architecture.md).

Details: [Wiki → Architecture](https://github.com/julianzangl/NatureCheckpoint/wiki/Architecture).

## Hardware: sensors and actuators

| Component | Interface | Grove port | Role |
|---|---|---|---|
| Raspberry Pi 5 + Grove Base HAT | - | - | Edge node; the HAT provides the Grove ports and the ADC (I2C `0x08`) |
| Grove Temperature & Humidity Sensor (DHT11) | Digital GPIO | **D18** | Temperature and humidity for the walk rating |
| Grove Light Sensor | Analogue (HAT ADC) | **A2** | Relative brightness (dark / shade / sun) |
| Grove Red LED Button (LED only) | Digital GPIO | **D16** | Status LED: walk rating and sensor faults |
| Grove 16x2 LCD | I2C (`0x3E`) | **I2C** | Rating, values and check-in feedback |
| M5Stack Unit RFID 2 (reader 1, `station-1`) | I2C (`0x28`), bus 1 | **I2C** | Card check-in |
| M5Stack Unit RFID 2 (reader 2, `station-2`) | I2C (`0x28`), software bus 3 | **D22** | Card check-in |

The set covers the three sensor types the course requires: digital GPIO, analogue and I2C. Both readers have the fixed address `0x28`, so reader 2 runs on a second, software I2C bus on D22.

The status LED shows each rating with its own pattern: **good** = on, **fair** = long on, short off, **poor** = fast blinking, **sensor fault** = blinking every 0.5 s.

Barometer, sound level and UV sensors were planned but are **not** part of the MVP.

Wiring details, manual tests and the Pi settings: [Wiki → Hardware and Wiring](https://github.com/julianzangl/NatureCheckpoint/wiki/Hardware-and-Wiring).

## Tech stack

Reasons for each choice: [docs/architecture.md](docs/architecture.md#2-decisions).

| Layer | Technology |
|---|---|
| Sensor node | Python 3.13, `lgpio` (DHT11), grove.py (ADC, LCD), `gpiozero` (LED), `smbus2` (NFC readers), `paho-mqtt`, systemd |
| Messaging | MQTT, Mosquitto 2 (local broker) |
| Backend | FastAPI + Uvicorn, OpenAPI docs at `/docs` |
| Ingest | `mqtt-ingest` Python service: MQTT → InfluxDB |
| Storage | InfluxDB 2.7 (sensor data), SQLite via SQLModel (stations, check-ins, vouchers) |
| Dashboards | Grafana, provisioned from files |
| Web app | Server-rendered pages (Jinja2, Pico.css), Leaflet + OpenStreetMap |
| External data | Open-Meteo (current weather and UV, no API key) |
| Deployment | Natively on the Pi with systemd (demo); Docker Compose as the alternative on a laptop |
| Quality | ruff, pytest, GitHub Actions |

## Repository structure

```text
NatureCheckpoint/
├── sensor-node/                # runs on the Raspberry Pi
│   ├── nc_sensor/
│   │   ├── sensors/            # temp_humidity.py + dht_lgpio.py (DHT11), light.py, nfc.py
│   │   ├── actuators/          # led.py (status LED), lcd.py (16x2 LCD)
│   │   ├── conditions.py       # good / fair / poor rating (pure function)
│   │   ├── payload.py          # MQTT payloads as in the contract
│   │   ├── publisher.py        # MQTT client
│   │   ├── checkin.py          # card check-in client (POST /api/checkins/card)
│   │   ├── settings.py         # .env settings
│   │   └── main.py             # sampling loop, NFC loop, local reading log
│   ├── tests/
│   ├── config.toml             # thresholds, LED, light levels, LCD, NFC readers
│   ├── requirements.txt        # portable dependencies (CI)
│   └── requirements-pi.txt     # + grove.py, smbus2, rpi-lgpio (Pi only)
├── backend/
│   ├── app/
│   │   ├── main.py             # FastAPI app, /health, start-up (seed, retention)
│   │   ├── routers/            # stations, checkins, progress, reports, weather, pages, map
│   │   ├── services/           # rules, rewards, ratelimit, stations, influx, history, reports, weather, retention
│   │   ├── models.py           # SQLModel tables
│   │   ├── templates/          # check-in, progress, map, history, privacy pages
│   │   └── static/             # map.js, map.css, history.js
│   ├── ingest/                 # mqtt-ingest: MQTT → InfluxDB
│   ├── tests/
│   ├── Dockerfile
│   └── requirements.txt
├── deploy/
│   ├── pi/                     # systemd units, install-services.sh, health.sh, provision_native.py
│   ├── grafana/                # provisioning + dashboards (environment.json, operator.json)
│   ├── mosquitto/              # mosquitto.conf, add-user.sh (Docker Compose only)
│   ├── docker-compose.yml      # server stack on a laptop
│   └── stations.json           # the two demo checkpoints
├── tools/                      # fake_station.py (test data without a Pi), make_station_codes.py (QR codes)
├── docs/                       # architecture.md, proposal, assignment
├── wiki/                       # source of the GitHub wiki pages
├── .github/                    # CI workflow, PR template
├── .env.example                # all configuration keys, without secrets
├── pyproject.toml              # ruff + pytest configuration
└── requirements-dev.txt        # ruff, pytest
```

## Getting started

Configuration lives in a `.env` file, created from `.env.example`. **Never commit `.env`.** The repository is public.

### Local development (no hardware needed)

Requires Python 3.11+ (we use 3.13).

```bash
git clone https://github.com/julianzangl/NatureCheckpoint.git && cd NatureCheckpoint
python3 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt -r sensor-node/requirements.txt -r requirements-dev.txt
ruff check . && ruff format --check . && pytest
```

To run the whole server stack on a laptop, use Docker Compose: create the broker users with `bash deploy/mosquitto/add-user.sh`, then `docker compose -f deploy/docker-compose.yml up -d --build`. `python tools/fake_station.py` sends test readings without a Pi. Step by step: [Setup Guide, section 1](https://github.com/julianzangl/NatureCheckpoint/wiki/Setup-Guide#1-server-stack-with-docker-compose-laptop).

### Demo deployment on the Raspberry Pi

The Pi runs Raspberry Pi OS (Debian 13), has I2C enabled and already runs Mosquitto, InfluxDB 2 and Grafana as system services. There is no Docker on the Pi.

```bash
sudo apt install python3-gpiozero python3-lgpio mosquitto-clients i2c-tools
git clone https://github.com/julianzangl/NatureCheckpoint.git && cd NatureCheckpoint
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -r sensor-node/requirements-pi.txt -r backend/requirements.txt
cp .env.example .env          # set DEVICE_TOKEN, CARD_SALT, STATION_IDS, ...

# once: org, bucket, token, Grafana data source and dashboards
INFLUX_OPERATOR_TOKEN=... GRAFANA_ADMIN_PASSWORD=... .venv/bin/python deploy/pi/provision_native.py

# backend, ingest, sensor node and health timer as systemd services
sudo deploy/pi/install-services.sh
```

Then open `http://<pi>:8000/map`, `http://<pi>:8000/docs` and Grafana on `http://<pi>:3000`. Phones must be in the same network as the Pi. Full guide, including the second I2C bus for reader 2: [Wiki → Setup Guide](https://github.com/julianzangl/NatureCheckpoint/wiki/Setup-Guide).

## Interfaces

**REST API.** JSON over HTTP. Once the backend runs, the full OpenAPI specification is served at `/docs`.

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | Service status |
| `GET` | `/api/stations` | Checkpoints with location and latest reading |
| `POST` | `/api/checkins` | Collect a stamp with the phone (cookie) |
| `POST` | `/api/checkins/card` | Collect a stamp with a card (sent by the Pi, device token) |
| `GET` | `/api/progress` | Monthly stamps and reward status of the visitor |
| `GET` | `/api/stations/{station_id}/history` | Sensor history for the chart (averages per time bucket, `?hours=1…168`) |
| `GET` | `/api/reports/daily` | Daily average, median, min, max and trend per sensor |
| `GET` | `/api/weather` | Current regional weather from Open-Meteo (cached 10 min) |

**Web pages:** `/c/<station_id>` (check-in), `/qr/<station_id>` and `/qr` (check-in QR codes to scan with a phone, linked from the map), `/progress`, `/map` (Leaflet map), `/history/<station_id>` (Chart.js line chart of the last 6 h, 24 h or 7 days, linked from the map) and `/privacy`.

Sensor readings do not go through REST. They arrive via MQTT.

**MQTT topics:**

| Topic | Payload |
|---|---|
| `naturecheckpoint/<station_id>/readings` | Sensor readings (JSON) |
| `naturecheckpoint/<station_id>/health` | CPU temperature, load, uptime (JSON) |

Details: [Wiki → Backend and API](https://github.com/julianzangl/NatureCheckpoint/wiki/Backend-and-API).

## Privacy

- Visitors are identified only by a pseudonym: a random cookie ID, or the salted hash of their card's UID.
- No GPS, no cameras, no audio recording, no advertising profiles.
- The operator statistics in Grafana contain counts per station only, no visitor IDs.
- Check-ins and vouchers older than 12 months are deleted when the backend starts; sensor data expires after 90 days.
- The LED and the walk rating give general information, not medical or safety advice.

See [Wiki → Privacy and Ethics](https://github.com/julianzangl/NatureCheckpoint/wiki/Privacy-and-Ethics).

## Project management

We work in Scrum sprints and manage everything on GitHub:

- Backlog, sprint backlog and status are on the [project board](https://github.com/users/julianzangl/projects/2).
- Every item is an issue with a user story and a Definition of Done.
- Work happens on branches. Each pull request is reviewed by a teammate before merging and references its issue, e.g. `Closes #12`.

| Sprint | Dates | Goal |
|---|---|---|
| Sprint 1 | 3 Nov → 17 Nov 2026 | Repo and board set up, architecture defined, sensors and actuators tested |
| Sprint 2 | 17 Nov → 3 Dec 2026 | At least one complete flow from sensor to storage and visualisation |
| Sprint 3 | 3 Dec → 11 Dec 2026 | MVP delivered, release `v1.0` |

## Team

| Name | GitHub |
|---|---|
| Hischam Chahil | [@MA-Hischam](https://github.com/MA-Hischam) |
| Florian Sylkaj | [@fsylkaj](https://github.com/fsylkaj) |
| Julian Zangl | [@julianzangl](https://github.com/julianzangl) |
