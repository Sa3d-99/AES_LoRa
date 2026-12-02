# Original soldered wiring

| NRF24L01+ | ESP32 DevKit | Arduino Nano ATmega328P |
|---|---|---|
| VCC | 3.3V | regulated 3.3V |
| GND | GND | GND |
| CE | GPIO21 | D9 |
| CSN | GPIO14 | D10 |
| SCK | GPIO18 | D5 (software SPI) |
| MOSI | GPIO23 | D11 |
| MISO | GPIO34 | D12 |
| IRQ | NC | NC |

Nano implements software SPI in the sketch; no RF24 library configuration changes are needed. ESP32 uses RF24 and custom hardware SPI pins. Relays D7/D8 are unused; do not activate them. GPIO34 is reserved for MISO; do not use it for a button simultaneously. Use stable 3.3V, common ground, 10–100 uF and 100 nF near each radio. Never supply 5V to radio VCC. Check breakout logic-level requirements. Each board connects to a PC via USB.
