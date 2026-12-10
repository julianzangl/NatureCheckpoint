# End-to-end test of the checkpoint

([#36](https://github.com/julianzangl/NatureCheckpoint/issues/36))

The whole chain from the sensors to the dashboards and the stamp card, tested on the demo Raspberry Pi on **10 Dec 2026** (steps 9 and 11 on 3 Dec, in Sprint Review 2). The code under test is `main` with the QR code tool and LCD fix (#54) and the history chart (#55).

## Setup

| Item | Value |
|---|---|
| Device | Raspberry Pi 5, 4 GB, Debian 13 (trixie), Python 3.13.5 |
| Hardware | Grove Base HAT, DHT11 on D18, light sensor on A2, Grove Red LED Button on D16, Grove 16x2 LCD (`0x3E`), two M5Stack Unit RFID 2 readers (I2C bus 1 and bus 3 on D22) |
| Services | `nc-sensor-node`, `nc-backend`, `nc-ingest`, `nc-health.timer` (systemd), Mosquitto 2, InfluxDB 2, Grafana 13.2.4 |
| Stations | `station-1` (reader 1) and `station-2` (reader 2), both served by the one Pi (D22 in [architecture.md](architecture.md)) |
| Demo setting | `REWARD_STAMPS=2` in `.env`, so the voucher can be shown in a few taps. The default rule (6 stamps at 2 or more stations) is covered by the unit tests. |

## Results

| # | Step | Expected | Result |
|---|---|---|---|
| 1 | Boot the Pi and wait 1 min | All four project units `active` and `enabled`, no failed units | Pass |
| 2 | `/usr/sbin/i2cdetect -y 1` and `-y 3` | Bus 1: `08` (ADC), `28` (reader 1), `3e` (LCD). Bus 3: `28` (reader 2) | Pass. Both readers report version `0x15` in the sensor-node log at start. |
| 3 | `journalctl -u nc-sensor-node -f` | A reading every 10 s for both stations, with rating and reason | Pass: `station-1, station-2: good (all values in comfort range)`. The DHT11 sometimes drops bits (`only 37 of 40 bits received`); the retry reads it on the next try. |
| 4 | `mosquitto_sub -t 'naturecheckpoint/#' -v` | JSON on `naturecheckpoint/<station_id>/readings` as in the contract | Pass: `temperature`, `humidity`, `light`, `condition`, `condition_reason`, UTC `timestamp` |
| 5 | `GET /api/stations` | `latest` of each station is at most one sample old | Pass: timestamp of the last sample, values match the log |
| 6 | `GET /api/reports/daily?station_id=station-1` | Average, median, min, max and trend for today | Pass: 298 samples, trend `steady` for all three values |
| 7 | `GET /api/stations/station-1/history?hours=6`, `24`, `168` | Averages per bucket from InfluxDB (5, 10, 120 min) | Pass: 11, 6 and 3 points since the Pi was set up in this room |
| 8 | Health timer | `device_health` in InfluxDB every 60 s | Pass: `cpu_temp` 52.4 °C, `load1` 0.3, `uptime_s` 3360 |
| 9 | Grafana `GET :3000/api/health` and the dashboards *NatureCheckpoint – Environment* and *Operator* | Grafana up, panels filled | Pass. Panels were shown live in Sprint Review 2 (3 Dec) and are provisioned from `deploy/grafana/`. |
| 10 | Tap a card on reader 1, then on reader 2, then again | Stamp on the first tap per station and day, `Already n/goal` after that, LCD shows the result for 5 s | Pass: `check-in at station-1: already_stamped` / `station-2: already_stamped` for a card stamped earlier the same day |
| 11 | Tap a phone (Apple Pay / Google Wallet) on a reader | Rejected: random UID | Pass (3 Dec): LCD shows `Phone/random ID` / `Use a card`, no request to the backend |
| 12 | Phone flow: open `/c/station-1`, check in twice | `stamped`, then `already_stamped` | Pass |
| 13 | Phone flow: check in at `station-1` and `station-2` | Voucher on reaching the goal, `/api/progress` shows `unlocked` and the code | Pass: voucher `NC-…` returned with the second stamp, `/progress` page 200 |
| 14 | Card check-in without the device token | Rejected | Pass: request refused (422 for an invalid body, 401 without a token in the unit tests) |
| 15 | `GET /api/weather` | Current weather from Open-Meteo, cached 10 min | Pass: temperature, humidity, UV index, description |
| 16 | MQTT connection lost while the sensor node runs | The node reconnects and keeps publishing | Pass: `MQTT disconnected` in the log, readings continue without a restart of the node |
| 17 | `/docs` and `/openapi.json` | OpenAPI documentation of all endpoints | Pass |
| 18 | `ruff check .`, `ruff format --check .`, `pytest` | All green | Pass: 590 tests |

## Known limitations

- **Goal display after lowering the goal:** a card that already had more stamps than the new goal shows e.g. `4/2`. Only happens when `REWARD_STAMPS` is changed in the middle of a month.
- **Light levels indoors:** the demo room reads about 700, which is above `sun_above = 600`, so the light level is `sun` indoors. The walk rating does not depend on it. Outdoor values were not measured, since the MVP runs indoors.
- **Phone check-in** needs a phone in the same network as the Pi (QR code or NFC sticker with `http://<pi>:8000/c/<station_id>`). There is no public URL in the MVP (D15).
- **One Pi for both stations:** both stations share the same sensor values in the demo (D22).
