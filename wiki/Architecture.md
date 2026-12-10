# Architecture

> The full list of technical decisions and the exact interface contracts (MQTT payloads, InfluxDB schema, REST responses) are in [docs/architecture.md](https://github.com/julianzangl/NatureCheckpoint/blob/main/docs/architecture.md). This page gives the overview.

## Overview

The system has three parts:

1. **Sensor node.** Python on a Raspberry Pi 5. It reads the sensors, rates walk conditions, drives the LED and the LCD, publishes readings and reads the NFC card readers.
2. **Backend.** FastAPI REST API and web pages, plus the `mqtt-ingest` service that stores the readings. It validates check-ins, applies the reward rules and fetches the weather.
3. **Frontend.** Mobile web app for visitors (check-in, progress, map) and Grafana dashboards for operators.

```mermaid
flowchart LR
    subgraph CP["Checkpoint - Raspberry Pi 5"]
        S["Grove sensors"] --> SN["Sensor node (Python)"]
        SN --> LED["Status LED + LCD"]
        NFC["NFC card readers"] --> SN
    end
    Phone["Visitor phone"]
    SN -- "MQTT / JSON" --> MQ["Mosquitto"]
    MQ --> ING["mqtt-ingest"] --> TS[("InfluxDB")]
    SN -- "REST: card check-in" --> BE["Backend REST API + web pages"]
    Phone -- "HTTP / REST / JSON" --> BE
    TS --> BE
    BE --> DB[("SQLite")]
    TS --> GF["Grafana"]
    EXT["Open-Meteo"] --> BE
```

**Where things run:**

- **Demo:** everything runs natively on one Raspberry Pi with `systemd` (decision D22). Mosquitto, InfluxDB and Grafana are system services from the course labs; backend, `mqtt-ingest` and the sensor node run from the project venv. There is no Docker on the Pi. The Pi carries both card readers and publishes its readings for both checkpoints.
- **Development:** Docker Compose runs the server stack on a laptop; `tools/fake_station.py` replaces the Pi.
- **Phones** reach the backend in the same network as the Pi (`http://abc.local:8000` or the Pi's IP). There is no public URL in the MVP.

## Data flows

### Sensor flow

```mermaid
sequenceDiagram
    participant S as Sensors
    participant N as Sensor node
    participant L as LED
    participant M as MQTT broker
    participant B as mqtt-ingest
    participant I as InfluxDB
    loop every 10 seconds
        N->>S: read values
        N->>N: validate, drop invalid values
        N->>N: rate good / fair / poor
        N->>L: update LED (local, no cloud needed)
        N->>M: publish readings (JSON)
        M->>B: deliver
        B->>I: store with station_id + timestamp
    end
```

The LED reacts locally, so the checkpoint still gives feedback when the network is down. While the broker is unreachable, the MQTT client queues up to 1000 messages, and every reading is also appended to a local log file (`readings.jsonl`) ([#12](https://github.com/julianzangl/NatureCheckpoint/issues/12)).

### Stamp flow

**Card at the reader (main flow, [#9](https://github.com/julianzangl/NatureCheckpoint/issues/9)):**

```mermaid
sequenceDiagram
    participant V as Visitor card
    participant P as Pi (NFC reader + LCD)
    participant B as Backend
    participant D as SQLite
    V->>P: tap
    P->>P: read UID, hash it with CARD_SALT
    P->>B: POST /api/checkins/card (device token)
    B->>B: validate station, duplicate + rate rules, reward
    B->>D: store check-in (and voucher)
    B-->>P: stamps this month (and voucher code)
    P-->>V: LCD "Stamp! 4/6"
```

**Phone in the browser:** the visitor scans the station's QR code or taps its NFC sticker, which opens `/c/<station_id>` on a phone in the same network as the Pi. The page calls `POST /api/checkins`; the visitor is the random ID in the `nc_visitor` cookie. Same rules, the result is shown on the page.

Phones cannot use the reader itself: they show it a new random ID on every tap, and iPhones cannot be read like a card. The Pi detects random IDs and creates no check-in.

## Communication

| Link | Technology | Format |
|---|---|---|
| Card → checkpoint | NFC (ISO 14443-A), M5Stack Unit RFID 2 over I2C | Card UID (stays on the Pi) |
| Sensor node → ingest | MQTT (local Mosquitto broker) | JSON |
| Sensor node → backend | REST over HTTP (card check-in, device token) | JSON |
| Phone / web app ↔ backend | REST over HTTP, same network | JSON / HTML |
| Backend → Open-Meteo | REST over HTTPS | JSON |

MQTT runs on a **local broker** (Pi or laptop), because outbound MQTT ports are closed on the campus network.

## Data model

```mermaid
erDiagram
    STATION ||--o{ READING : measures
    STATION ||--o{ CHECKIN : receives
    VISITOR ||--o{ CHECKIN : makes
    VISITOR ||--o{ VOUCHER : earns
    STATION {
        string station_id PK
        string name
        float lat
        float lon
    }
    READING {
        string station_id
        datetime timestamp
        float temperature
        float humidity
        float light
        string condition
    }
    VISITOR {
        string visitor_id PK
        datetime created_at
        string card_hash
    }
    CHECKIN {
        int id PK
        string visitor_id FK
        string station_id FK
        datetime ts_utc
        date local_date
        bool qualifying
    }
    VOUCHER {
        int id PK
        string visitor_id FK
        string month
        string code
        datetime issued_at
    }
```

- `READING` lives in **InfluxDB**: `station_id` is a tag, sensor values are fields.
- All other entities live in **SQLite**. `card_hash` is only set for card visitors. A partial unique index on `(visitor_id, station_id, local_date)` for qualifying check-ins enforces one stamp per station and day.

## Key design decisions

The full list (D1–D22) is in [docs/architecture.md](https://github.com/julianzangl/NatureCheckpoint/blob/main/docs/architecture.md#2-decisions).

| Decision | Reason |
|---|---|
| MQTT only for sensor data, REST only for the app | Each protocol has one clear job. Two protocols for the course requirements. |
| FastAPI serves the API **and** the web pages | One deployment, OpenAPI docs for free, no frontend build step |
| InfluxDB + Grafana, provisioned from files | Built for time series; reproducible dashboards |
| SQLite for check-ins | The duplicate rule is a unique index. No extra server. |
| LED logic on the edge | Feedback works without network |
| Pseudonymous cookie ID instead of login | Minimal personal data, check-in in seconds |
| Card readers on the Pi instead of NFC tags | Works with any card, only a salted hash leaves the Pi, feedback on the LCD |
| Native systemd deployment on the demo Pi | The Pi already runs the lab services; no Docker needed, same contracts as Docker Compose |
