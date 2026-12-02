# Setup and testing

The hardware is ESP32 + classic ATmega328P Arduino Nano, each with its own nRF24L01+. AES-256-GCM is executed by the desktop applications, not the boards. See WIRING.md. Use hardware SPI.

1. Install Arduino IDE, ESP32 and AVR board support, RF24 by TMRh20. Upload the matching sketches in firmware/ESP32 and firmware/Nano. Select the old bootloader for Nano if necessary.
2. Install Python 3.10+, create a virtual environment and activate it. Run `pip install -r requirements.txt`.
3. Run `python desktop/app.py` twice. Select distinct USB serial ports. Close Serial Monitor. On Ubuntu, dialout group membership may be necessary.
4. Generate a key in one app, show it, and securely copy the same 64 hex characters into the other app. Never commit keys.
5. Start receiver and wait for Radio ready. Send a message from the other app. Confirm authenticated and saved in receiver log. Try a small file and compare SHA256 hashes. Stop both and swap roles for reverse transfer.
6. Run `python -m unittest discover -s tests -v` for software tests. Test wrong keys, interference and interrupted transfers physically.

Limits: 10 MiB application limit; actual transfers are slow because each RF packet carries 22 bytes and uses stop-and-wait serial acknowledgements. Start with tiny files. RF ACK does not guarantee authenticated delivery; verify receiver log. Replay checks are session-only. No resume or simultaneous sending. Local files are plaintext. No physical test, firmware compilation or GUI execution verified. Academic prototype, not audited production security.
