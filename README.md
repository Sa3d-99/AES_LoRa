# AirLink — AES secure wireless transfer

ESP32 + Arduino Nano + nRF24L01+, using original soldered connections. The repository name says LoRa, but the radio is NRF24. AES-256-GCM is performed in the desktop app. 

- [Wiring](docs/WIRING.md)
- [Setup and testing](docs/SETUP.md)
- [ESP32 firmware](firmware/ESP32/ESP32.ino)
- [Nano firmware](firmware/Nano/Nano.ino)

Flash each board once. Windows: double-click AirLink.bat (requires Python and internet on initial dependency installation). Linux: `bash AirLink.sh`. Launch two instances for two boards, select separate serial ports and verify matching pairing codes on first contact. The radio transfer itself is offline. This is an academic prototype; physical hardware validation remains necessary.

## Uninstall / reclaim disk space
Close all AirLink windows. On Windows double-click `Uninstall.bat`; on Ubuntu run `bash Uninstall.sh`. Confirm with `YES` to remove the project's virtual environment, installed dependencies and generated build/cache files. Received files in the default `received/` folder are removed only after a separate YES. Custom output folders, source files, Git history, system Python and shared caches are not touched. To remove the entire local project afterward, delete its folder manually (and any separately downloaded EXE or ZIP). Flashing or erasing firmware is not part of PC cleanup. Launch AirLink again to reinstall dependencies; launchers now use pip's no-cache mode to avoid leaving extra downloads in the shared pip cache.

## Automatic pairing and desktop installation (v2)
No key entry or copying. Start receiver on the other laptop, then send a message/file. Compare the first-contact code on BOTH screens, click Yes only if identical; later transfers to the pinned peer negotiate new AES keys automatically with X25519 and HKDF-SHA256. Changed identities are rejected. To intentionally re-pair, close both apps and remove their `.airlink-pairings` directories (or use uninstall and opt in to identity removal). Private identity files are local, not encrypted at rest; static X25519 identities do not provide forward secrecy if later compromised. Handshake and delivery proofs use HMAC-SHA256. For v3 flash both updated sketches; v1/v2 firmware is incompatible.

Windows: GitHub Actions builds `AirLink-Setup.exe` (normal installer, desktop and Start Menu shortcuts, Windows uninstall entry) and portable `AirLink.exe`. Alternatively run AirLink.bat once; it creates a desktop shortcut and installs Python dependencies in the project. Linux launcher creates a Desktop entry; some desktops require Allow Launching. Cleanup removes its own shortcuts and offers to delete saved identities. Build and actual hardware testing must be verified before use.

## v3 fast transport and updates
Flash both v3 sketches once (same wiring); use v3 on both PCs. USB 500000 baud, 2 Mbps radio, up to 8 RF packets per USB batch. Nano direct port SPI preserves D5/D11/D12. Radio hardware auto ACK/retries remain; a failed batch aborts transfer rather than silently corrupting it. AES-GCM and end-to-end confirmation remain. Speed and ETA are measured during sending. No measured throughput or firmware compile verified yet. At startup the app checks for updates in the background, and Check for updates repeats the check. For a Git clone on main, with public repository access, accept the prompt to fast-forward and relaunch without uninstalling. Dirty/diverged clones are not overwritten. For installed Windows builds (v3.0.1+), the public GitHub Releases API requires no login. When a newer release has an AirLink-Setup.exe asset with SHA256 digest, the app downloads it after approval, verifies size and digest, closes and launches the installer in place. Tagged builds publish release assets after tests. Older builds need one manual update to v3.0.1. ZIP source downloads cannot self-update. GitHub Actions artifacts alone are not releases. Internet is only needed for updates, not transfer. Pairing identities and received files are preserved by normal in-place updates.

## v3.0.2 RF reliability hotfix
Reflash both sketches and update both desktop apps. Firmware marker READY31, radio 1 Mbps, 4-packet USB batches, 1 ms inter-packet pacing, hardware retries plus up to 3 send attempts per packet. Duplicate packets are ignored; receiver times out after 30 seconds of inactivity and can accept a new handshake after an interrupted file. Keep both radios 1–2 m apart for the first test, stable 3.3 V and local decoupling. Test small files in both directions before large files. No physical verification yet.

## v3.1.0 throughput improvement (experimental)
Flash both new sketches (READY32) and update both PCs; no wiring changes. 1 Mbps radio, 500000 baud UART, 12 packets per USB batch, 450 us pacing, 27 payload bytes per 32-byte packet, and optional zlib compression before AES-256-GCM (only when smaller). Nano stays in TX mode for the whole batch. Radio retry and duplicate handling remain. Use v3.0.2 as the known slower configuration if this experimental build is unstable. No adaptive radio rate, selective batch retransmission or persistent resume implemented yet. Speed displayed is encrypted wire payload throughput; compression may reduce time for compressible files, but JPEG/ZIP/PDF may see little benefit. Validate in both directions and compare SHA-256. Hardware speed and compilation not verified.
