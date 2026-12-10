# Hardware and Wiring

The demo park has **two checkpoints**. Each one has the hardware below.

## Components

| Component | Interface | Purpose | Limitation | Issue |
|---|---|---|---|---|
| Raspberry Pi 5 | - | Runs the sensor node | Mains powered (USB-C) in the MVP | [#3](https://github.com/julianzangl/NatureCheckpoint/issues/3) |
| Grove Base HAT | I2C (ADC) | Grove ports and analogue inputs | - | [#3](https://github.com/julianzangl/NatureCheckpoint/issues/3) |
| Temperature & humidity sensor | Digital GPIO (Grove DHT11) | Comfort rating | Must be shaded from direct sun | [#4](https://github.com/julianzangl/NatureCheckpoint/issues/4) |
| Light sensor | Analogue | Sun / shade context | Relative values only | [#5](https://github.com/julianzangl/NatureCheckpoint/issues/5) |
| Status LED (Grove Red LED Button) | Digital GPIO | Shows walk rating and sensor faults | General information only | [#8](https://github.com/julianzangl/NatureCheckpoint/issues/8) |
| NFC reader (M5Stack Unit RFID 2) | I2C | Check-in | Reads 13.56 MHz cards and tags; iPhones cannot be read like a card | [#9](https://github.com/julianzangl/NatureCheckpoint/issues/9) |
| Barometer *(planned)* | I2C | Pressure trend | Not a weather forecast | [#27](https://github.com/julianzangl/NatureCheckpoint/issues/27) |
| Sound level sensor *(planned)* | Analogue | Relative noise level | Never records audio | [#27](https://github.com/julianzangl/NatureCheckpoint/issues/27) |
| UV sensor *(planned)* | Analogue | UV indication | Not an official UV alert | [#27](https://github.com/julianzangl/NatureCheckpoint/issues/27) |

The set covers the three sensor types required by the course:

- **Digital GPIO**
- **Analogue** (via the HAT ADC)
- **I2C**

## Connections

The final wiring of the demo. In the demo one Raspberry Pi hosts both checkpoints (see [docs/architecture.md](https://github.com/julianzangl/NatureCheckpoint/blob/main/docs/architecture.md#6-hardware-defaults), D22): the sensors, the LED and the LCD serve both stations, and each station has its own NFC reader.

| Component | Exact model | Grove port | Library | Checkpoint 1 | Checkpoint 2 |
|---|---|---|---|---|---|
| Temperature & humidity | Grove Temperature & Humidity Sensor (DHT11) | **D18** (data on GPIO18, GPIO19 unused) | own lgpio driver (`sensors/dht_lgpio.py`) | ☑ | ☑ (shared) |
| Light | Grove Light Sensor (photoresistor) | **A2** (signal on ADC channel 2, channel 3 unused) | grove.py ADC (HAT at I2C `0x08`) | ☑ | ☑ (shared) |
| Status LED | Grove Red LED Button (LED on GPIO16, button on GPIO17 unused) | **D16** | gpiozero (`[led] type = "single"`) | ☑ | ☑ (shared) |
| LCD 16x2 | Grove 16x2 LCD (JHD1802), white on blue (`0x3E`) | **I2C** (bus 1) | grove.py | ☑ | ☑ (shared) |
| NFC reader 1 | M5Stack Unit RFID 2, WS1850S (`0x28`) | **I2C** (bus 1) | RC522-compatible, over I2C | ☑ | - |
| NFC reader 2 | M5Stack Unit RFID 2, WS1850S (`0x28`) | **D22** (software I2C, bus 3) | RC522-compatible, over I2C | - | ☑ |

Add a photo or diagram of the wiring of each checkpoint here.

## Temperature and humidity sensor

([#4](https://github.com/julianzangl/NatureCheckpoint/issues/4))

| Item | Value |
|---|---|
| Model | Grove Temperature & Humidity Sensor, DHT11 (single-wire digital) |
| Grove port | **D18** on the Base HAT. The socket carries GPIO18 and GPIO19; the DHT data line is GPIO18. |
| Code | `sensor-node/nc_sensor/sensors/temp_humidity.py`, class `TempHumiditySensor` |
| Driver | Our own lgpio driver, `sensor-node/nc_sensor/sensors/dht_lgpio.py`. grove.py has no DHT11 module, and RPi.GPIO-based drivers miss edges on the Pi 5. |
| Range accepted | -20 to 50 °C, 0 to 100 % (other values are dropped as implausible) |

`TempHumiditySensor().read()` returns `{"temperature": float | None, "humidity": float | None}` in °C and %. A failed read is retried 3 times with 2 s between tries (the DHT11 needs at least 1 s between reads). After that both values are `None`; the sensor never raises into the main loop.

Manual test on the Pi, inside the project venv:

```bash
cd sensor-node
python -m nc_sensor.sensors.temp_humidity            # DHT11 on D18, prints every 2 s
python -m nc_sensor.sensors.temp_humidity --type 22  # if a DHT22 is fitted instead
```

If DHT reads turn out unreliable on the Pi 5, the fallback is a DHT20 on an I2C port (address `0x38`, check with `i2cdetect -y 1`).

## Light sensor

([#5](https://github.com/julianzangl/NatureCheckpoint/issues/5))

| Item | Value |
|---|---|
| Model | Grove Light Sensor (photoresistor, analogue) |
| Grove port | **A2** on the Base HAT. The socket carries ADC channels 2 and 3; the signal is on channel 2. |
| Code | `sensor-node/nc_sensor/sensors/light.py`, class `LightSensor` |
| Driver | `grove.adc.ADC` from grove.py (the HAT's ADC, read over I2C) |
| Value | `0` (dark) to `1000` (full scale), relative to the supply voltage. Relative brightness, **not lux**. |

`LightSensor().read()` returns `{"light": float | None}`. A failed read is retried 3 times; after that the value is `None`, and the sensor never raises into the main loop.

Manual test on the Pi, inside the project venv. It also prints the level from the thresholds:

```bash
cd sensor-node
python -m nc_sensor.sensors.light               # A2, prints every 2 s
python -m nc_sensor.sensors.light --channel 0   # if the sensor is moved to A0
```

### Light levels

`sensor-node/config.toml` maps the value to a level: below `dark_below` is **dark**, above `sun_above` is **sun**, in between is **shade**.

| Situation | Measured value | Level |
|---|---|---|
| Demo room, ceiling light (10 Dec 2026) | 690 to 705 | sun |
| Demo room, lowest value of the day | 387 | shade |

Thresholds: `dark_below = 100`, `sun_above = 600`. Indoors the room light is already above `sun_above`, so the level shows `sun`; the walk rating does not use the light level. Outdoor values were not measured, since the MVP runs indoors. Raise `sun_above` if the checkpoint is used outdoors.

## Notes

- **GPIO library:** use `gpiozero` or the Grove library. `RPi.GPIO` does **not** work on the Raspberry Pi 5.
- **I2C:** enable it with `raspi-config` and check connected devices with `i2cdetect -y 1`.
- **Temperature sensor placement:** keep it out of direct sunlight, otherwise it reads too high.
- **Power:** the MVP runs indoors or at a supervised demo on mains power. Solar power and weatherproof enclosures are future work.

## NFC readers

([#9](https://github.com/julianzangl/NatureCheckpoint/issues/9))

For the demo, one Pi carries both readers: reader 1 stands for checkpoint 1 (`station-1`), reader 2 for checkpoint 2 (`station-2`).

| Item | Reader 1 | Reader 2 |
|---|---|---|
| Model | M5Stack Unit RFID 2 (WS1850S, RC522-compatible) | same |
| Grove port | any `I2C` port of the Base HAT | **D22** |
| Linux bus | `/dev/i2c-1` | `/dev/i2c-3` (software I2C) |
| Address | `0x28` | `0x28` |
| Power | 3.3 V from the HAT port | 3.3 V from the HAT port |

**Why a second bus:** the address `0x28` is fixed, and all three `I2C` ports of the HAT are the same bus. Two readers on that bus would collide. An I2C hub does not help, because it only shares the one bus.

**Pi setting** (already done on the Pi, needs a reboot after a change). Last line of `/boot/firmware/config.txt`, in the `[all]` section:

```text
dtoverlay=i2c-gpio,bus=3,i2c_gpio_sda=23,i2c_gpio_scl=22
```

On Grove ports the first pin (yellow wire position) is **SCL**. On D22 that pin is GPIO22, so GPIO22 = SCL and GPIO23 = SDA. With the two swapped, bus 3 exists but stays empty. The original file is kept as `/boot/firmware/config.txt.bak-i2c3`.

**Check** (`i2cdetect` and `i2cget` are in `/usr/sbin`, which is not on the PATH of a plain SSH command):

```bash
/usr/sbin/i2cdetect -y 1       # 08 = HAT ADC, 28 = reader 1, 3e = LCD
/usr/sbin/i2cdetect -y 3       # 28 = reader 2
/usr/sbin/i2cget -y 1 0x28 0x37   # version register, 0x15 on both readers
/usr/sbin/i2cget -y 3 0x28 0x37
```

Both readers were detected and returned version `0x15` on 26 Nov 2026. Card reading from Python works since 3 Dec 2026 (`sensors/nfc.py`, see [Sensor Node](Sensor-Node#nfc-card-check-in-and-lcd)).

**Limitations:** the readers read cards, key fobs and NTAG stickers. They cannot open a URL on a phone, and iPhones cannot be read like a card.

## Phone check-in: QR code and NFC sticker

The proposal promised that a phone tap opens the web app. The readers above cannot do that, so every station also carries a printed **QR code** and a passive **NFC sticker** (NTAG213 or NTAG215). Both hold the URL of the station's check-in page:

```text
http://<pi-host>:8000/c/<station_id>
```

Use the address a phone in the same network can reach, e.g. `http://abc.local:8000` or `http://<pi-ip>:8000` on a phone hotspot. There is no public URL in the MVP (D15 in docs/architecture.md). If the address changes, print new codes and rewrite the stickers.

**Why the reader does not work with phones:** a phone that emulates a card (Apple Pay, Google Wallet, host card emulation) sends a **random UID** that changes with every tap, and the reader cannot push a URL to the phone. A phone tap on the reader therefore cannot identify a visitor or open the web app. The sensor node detects random UIDs (they start with `0x08`), ignores them and shows `Phone/random ID` / `Use a card` on the LCD. Phones use the QR code or the sticker instead; cards and key fobs use the reader.

### Print the QR codes

`tools/make_station_codes.py` reads `deploy/stations.json` and writes one SVG per station:

```bash
python tools/make_station_codes.py --base-url http://abc.local:8000
# station-codes/station-1.svg: http://abc.local:8000/c/station-1
# station-codes/station-2.svg: http://abc.local:8000/c/station-2
```

`--out <folder>` changes the output folder (default `station-codes/`, ignored by git) and `--stations <file>` the station list.

1. Open the SVG in a browser or an image editor and print it at **at least 3 x 3 cm**, black on white, without scaling it unevenly.
2. Write the station name under the code, so visitors know where they are.
3. Scan the print with a phone camera before you put it up; it must open the check-in page of the right station.
4. Fix it at the station next to the reader, out of direct rain (or in a plastic sleeve).

### Write the NFC sticker

Use the free app **NFC Tools** (Android and iPhone; on an iPhone, writing needs an iPhone 7 or newer):

1. Open NFC Tools, tab **Write**.
2. **Add a record** → **URL / URI**. Enter the URL of the station, e.g. `http://abc.local:8000/c/station-1`, and confirm.
3. Tap **Write** and hold the phone on the sticker until the app confirms.
4. Tab **Read**: tap the sticker again and check that the record is the right URL.
5. Optional, once the URL is final: **Other** → **Lock tag**, so nobody can overwrite it. This cannot be undone.

Put the sticker next to the QR code, not on the reader, so a phone tap on the sticker is not mistaken for a card tap. The sticker can be copied, see [Privacy and Ethics](Privacy-and-Ethics).
