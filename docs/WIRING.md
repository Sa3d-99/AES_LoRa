# Wiring

| NRF24L01+ | ESP32 DevKit | Arduino Nano ATmega328P |
|---|---|---|
| VCC | 3.3V | regulated 3.3V |
| GND | GND | GND |
| CE | GPIO4 | D7 |
| CSN | GPIO5 | D8 |
| SCK | GPIO18 | D13 |
| MOSI | GPIO23 | D11 |
| MISO | GPIO19 | D12 |
| IRQ | NC | NC |

Fit 10–100 uF plus 100 nF across radio VCC/GND. Never supply 5V to radio VCC. Use suitable level shifting for Nano outputs if required by your breakout. Use a stable external 3.3V regulator for PA/LNA versions. Common grounds. This design uses hardware SPI, not SoftSPI. USB connects each board to its own app instance.
