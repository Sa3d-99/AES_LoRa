# Setup and testing

Flash each sketch once using Arduino IDE. ESP32 needs Espressif board support and RF24 by TMRh20; Nano needs AVR board support only (software SPI included in sketch). Follow WIRING.md. Select ATmega328P or Old Bootloader as appropriate. Close Serial Monitor.

## Desktop
Windows: double-click AirLink.bat (Python 3.10+ installed with pip; first launch installs dependencies). Ubuntu: run `bash AirLink.sh` (Python 3 and venv required). Later launches reuse the virtual environment. Or install requirements and run `python desktop/app.py`. Launch twice for same-PC testing, with different ports. Generate a key in one window and securely copy the same key to the other window. Start receiver, wait for Radio ready, then send a message or file. Stop both before swapping roles. See receiver log for authenticated delivery. 

## Tests
`python -m unittest discover -s tests -v` in the virtual environment. Start with a short message, a tiny image, then PDF; compare SHA-256. Test wrong key and unplugged receiver. No firmware compile or physical test yet. 10 MiB limit; actual speed is lower than raw RF speed. No resume, persistent replay protection or simultaneous send. AES runs on the PC; only ciphertext passes over radio. Local files remain plaintext.

## Uninstall / reclaim disk space
Close all AirLink windows. On Windows double-click `Uninstall.bat`; on Ubuntu run `bash Uninstall.sh`. Confirm with `YES` to remove the project's virtual environment, installed dependencies and generated build/cache files. Received files in the default `received/` folder are removed only after a separate YES. Custom output folders, source files, Git history, system Python and shared caches are not touched. To remove the entire local project afterward, delete its folder manually (and any separately downloaded EXE or ZIP). Flashing or erasing firmware is not part of PC cleanup. Launch AirLink again to reinstall dependencies; launchers now use pip's no-cache mode to avoid leaving extra downloads in the shared pip cache.
