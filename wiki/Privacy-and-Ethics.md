# Privacy and Ethics

## What is stored

| Data | Why | Where |
|---|---|---|
| Random pseudonymous visitor ID | Count stamps per visitor | SQLite, cookie on the phone |
| Salted hash of a tapped card's UID | Count stamps per card visitor | SQLite |
| Station + timestamp of each check-in | Stamp and reward rules | SQLite |
| Voucher code | Reward | SQLite |
| Environmental readings | Walk rating, dashboards | InfluxDB |
| Pi health data | Maintenance | InfluxDB |

## What is never stored

- Name, email or phone number
- GPS location or continuous tracking
- Camera images
- Audio (the checkpoints have no microphone)
- Advertising or behavioural profiles

A pseudonymous ID combined with station and time can still count as personal data. **Pseudonymous is not anonymous.**

What we do about it:

- Store only what the rules need.
- The operator dashboard shows only counts per station; there are no public statistics in the MVP. Hiding small counts is planned for a public version.
- Retention: check-ins and vouchers older than 12 months are deleted when the backend starts (`app/services/retention.py`, [#34](https://github.com/julianzangl/NatureCheckpoint/issues/34)). Readings expire after 90 days in InfluxDB.
- Card check-ins: the Pi sends only a salted hash of the card UID (`CARD_SALT` stays on the Pi). The backend cannot recover the card number.
- The operator statistics (`checkins` measurement) contain no visitor ID.
- The privacy notice is shown at `/privacy` and linked on every page.

## Safety and inclusion

- The walk rating and the LED give **general information**. They are not medical advice, and they do not guarantee that air or UV levels are safe.
- Rewards never depend on speed or physical performance.
- Access to green spaces never depends on owning a smartphone. Using the system is optional.
- Severe weather or a closure overrides any prompt to go outside.

## Security notes

- **Cards:** the reader uses the card's UID, which can be copied to another card. This is a known limitation of the MVP. Production would use cards or tags that authenticate every read, e.g. NTAG 424 DNA.
- **NFC stickers and QR codes** only hold the public URL of the check-in page. A sticker can be copied or, if not locked, overwritten; lock it once the URL is final. Check-ins still need the visitor's cookie and follow the daily stamp rule.
- **Device token:** card check-ins need `DEVICE_TOKEN`, so only our Pis can call `POST /api/checkins/card`.
- **Network:** the demo runs in a local network. The backend uses plain HTTP there; a public deployment would need HTTPS.
- **Secrets:** API keys, tokens and passwords live only in `.env` and are never committed.

## Environmental footprint

- The MVP uses mains power and runs indoors or at a supervised demo.
- A real deployment should use:
  - repairable modules
  - low transmit frequency
  - minimal LED use
  - proper e-waste handling
