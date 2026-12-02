# AirLink — AES secure wireless transfer

ESP32 + Arduino Nano + nRF24L01+, using original soldered connections. The repository name says LoRa, but the radio is NRF24. AES-256-GCM is performed in the desktop app. 

- [Wiring](docs/WIRING.md)
- [Setup and testing](docs/SETUP.md)
- [ESP32 firmware](firmware/ESP32/ESP32.ino)
- [Nano firmware](firmware/Nano/Nano.ino)

Flash each board once. Windows: double-click AirLink.bat (requires Python and internet on initial dependency installation). Linux: `bash AirLink.sh`. Launch two instances for two boards, select separate serial ports and use the same key. The radio transfer itself is offline. This is an academic prototype; physical hardware validation remains necessary.
