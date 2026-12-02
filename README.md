# AirLink — AES secure wireless transfer

ESP32 + Arduino Nano + nRF24L01+, using original soldered connections. The repository name says LoRa, but the radio is NRF24. AES-256-GCM is performed in the desktop app. 

- [Wiring](docs/WIRING.md)
- [Setup and testing](docs/SETUP.md)
- [ESP32 firmware](firmware/ESP32/ESP32.ino)
- [Nano firmware](firmware/Nano/Nano.ino)

Flash each board once. Windows: double-click AirLink.bat (requires Python and internet on initial dependency installation). Linux: `bash AirLink.sh`. Launch two instances for two boards, select separate serial ports and use the same key. The radio transfer itself is offline. This is an academic prototype; physical hardware validation remains necessary.

## Uninstall / reclaim disk space
Close all AirLink windows. On Windows double-click `Uninstall.bat`; on Ubuntu run `bash Uninstall.sh`. Confirm with `YES` to remove the project's virtual environment, installed dependencies and generated build/cache files. Received files in the default `received/` folder are removed only after a separate YES. Custom output folders, source files, Git history, system Python and shared caches are not touched. To remove the entire local project afterward, delete its folder manually (and any separately downloaded EXE or ZIP). Flashing or erasing firmware is not part of PC cleanup. Launch AirLink again to reinstall dependencies; launchers now use pip's no-cache mode to avoid leaving extra downloads in the shared pip cache.
