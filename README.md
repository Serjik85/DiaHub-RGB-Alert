# DiaHub RGB Alert

Created by **Serhii Tkachenko** · [serhii@tkachenko.guru](mailto:serhii@tkachenko.guru)

[![Windows tests](https://github.com/Serjik85/DiaHub-RGB-Alert/actions/workflows/tests.yml/badge.svg)](https://github.com/Serjik85/DiaHub-RGB-Alert/actions/workflows/tests.yml)
[![Release](https://img.shields.io/github/v/release/Serjik85/DiaHub-RGB-Alert?include_prereleases)](https://github.com/Serjik85/DiaHub-RGB-Alert/releases)
[![MIT license](https://img.shields.io/github/license/Serjik85/DiaHub-RGB-Alert)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows%2011-blue)](#supported-hardware)

[Download Windows ZIP](https://github.com/Serjik85/DiaHub-RGB-Alert/releases) ·
[Quick start](#quick-start-windows-release) · [Setup](#connect-nightscout) ·
[Troubleshooting](#troubleshooting) · [Contributing](CONTRIBUTING.md)

Temporary Nightscout glucose alerts on a Keychron K1 V6 ISO RGB keyboard.
Your own lighting stays in place during normal operation and returns after each
alert. Uses the original firmware; no flashing or custom firmware required.

![Real application dashboard, no patient data](screenshots/dashboard.png)

[Light theme](screenshots/dashboard-light.png) · [TEST simulator](screenshots/simulator.png) ·
[About and author](screenshots/about.png)

**Supplementary visual indicator only.** This is not a medical device or a
replacement for Dexcom, Libre or other official warning systems. Do not use it for
insulin dosing or automatic control of medical devices. Keep official medical
alarms enabled. Computer sleep, delayed data, disconnected USB or application
errors can prevent alerts; detection of every dangerous condition is not guaranteed.

## Features

- English PySide6 desktop UI with dark/light themes, dashboard and system tray.
- Background HTTPS Nightscout polling (30 seconds by default), explicit network
  status, exponential retry backoff up to 15 minutes and responsive stop controls.
- Per-event enable, threshold where applicable, HSV color, brightness, duration,
  cooldown and Solid/Pulse effects. Urgent Low defaults to a moderate red pulse.
- One HID owner, priority preemption, current-color snapshots and verified restore.
- Crash/disconnect recovery with a prompt before old colors are replayed.
- Six TEST simulator scenarios, preview-only default and optional physical tests.
- Windows Credential Manager, no plaintext token fallback, memory-only history
  that can be cleared or disabled, and opt-in Windows startup.
- Qt translation entry points for future Russian, Ukrainian and Danish catalogs.
  English is the only shipped translation.

## Supported hardware

Only **Keychron K1 Version 6 / K1X ISO RGB / ISO Nordic**, stock **V1.1.1**,
88 LEDs, USB `3434:0D11`. Raw HID usage `FF60:61`, interface 1, VIA 12,
Keychron RGB protocol 1. Bluetooth RGB control and other QMK keyboards are not
claimed to work. The maintainer has confirmed working physical TEST output on this
model. Automated tests use mocks and do not certify hardware behavior. Actual
crash/USB-loss recovery still requires broader manual acceptance.

| Item | Supported target |
| --- | --- |
| Manufacturer / model | Keychron K1 Version 6 / K1X ISO RGB |
| Layout | ISO Nordic, 88 LEDs |
| Firmware | Original Keychron QMK V1.1.1 |
| Connection | USB only |
| VID / PID | `0x3434 / 0x0D11` |
| Raw HID | Usage page `0xFF60`, usage `0x61`, interface 1 |
| Protocols | VIA 12, Keychron RGB 1 |

Support for other devices requires a separate documented and tested adapter.
The application does not claim compatibility with every Keychron or QMK keyboard.

## Quick start (Windows release)

1. Open [Releases](https://github.com/Serjik85/DiaHub-RGB-Alert/releases) and download
   the Windows x64 ZIP for the version you want. Early `0.x` releases are previews.
2. **Extract the entire archive** to a normal folder. Python is not required.
3. Open `DiaHub-RGB-Alert/DiaHub-RGB-Alert.exe`. Keep `_internal` next to the EXE.
   Do not launch from inside the ZIP or copy only the EXE elsewhere.
4. Enable Per-key RGB in Launcher, close Launcher, then detect and connect the
   keyboard in the application's **Keyboard** page.
5. Try a Simulator scenario. To change the real LEDs, explicitly check
   **Send TEST alerts to the connected keyboard**; otherwise it is preview-only.
6. Enter your Nightscout settings and start monitoring when ready.

Each release includes `SHA256SUMS.txt`. Compare the ZIP digest with:

```powershell
Get-FileHash .\DiaHub-RGB-Alert-v0.1.0-windows-x64.zip -Algorithm SHA256
```

The binary is unsigned and has no installer or automatic updater. To update, exit
the old app from its tray menu, extract the new ZIP into a separate folder, and
launch the new EXE. Settings and credentials remain in local app data and Windows
Credential Manager. Review release notes for compatibility changes.

## Install and run (Windows 11)

For development or running from source, use Python 3.10+ and Git:

```powershell
git clone https://github.com/Serjik85/DiaHub-RGB-Alert.git
cd DiaHub-RGB-Alert
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m diahub_rgb
```

Activation of the environment is optional. `diahub-rgb` is also installed as a GUI
entry point. For minimized startup use `--minimized`. A single-instance lock avoids
two copies controlling the same keyboard. The app starts idle: monitoring and USB
connection are explicit actions.

## Connect Nightscout

1. Create a dedicated read-only subject in your own Nightscout instance.
2. In **Nightscout**, enter the base HTTPS server URL and access token. The token is
   hidden by default. Do not embed a token in the URL field.
3. Choose **Test Connection**, then **Save credentials & settings** if desired.
   Tokens are stored in Windows Credential Manager; URLs/settings are stored only
   in local app data. An unsaved token can be used for the current session.
4. Set poll interval and maximum data age; start monitoring on **Dashboard**.
   Saved network settings take effect on the next monitoring start.

Requests use `/api/v1/entries.json?count=3&token=…`; TLS verification is enabled
and redirects rejected. Both an entries array and a `{ "value": [...] }` envelope
are accepted. `sgv / 18.0` is displayed in mmol/L. The latest `date` in milliseconds
is used for age and deduplication. Noisy readings, malformed/out-of-range values,
missing data, stale timestamps and timestamps over two minutes into the future
are not treated as current glucose. Unknown direction displays `?`; `delta` is
not used because its units may differ between uploaders.

## Enable Per-key RGB

Connect by USB, open [Keychron Launcher](https://launcher.keychron.com/) in a
supported browser, and enable **Per-key RGB** manually. Close Launcher before
connecting from this app. A reported type of 0 does not prove Per-key RGB is active.
This app never changes the firmware RGB mode, keymap, bootloader or EEPROM.
If values change but no light is visible, check the Per-key RGB setting.

Use **Keyboard → Detect devices → Connect selected**. Protocol and LED count must
match before writes are allowed. The preview shows the verified **electrical LED
matrix**, not a full physical key layout; only Esc/F1/F2 are labeled as confirmed.

## Default alerts

| Priority | Event | Condition | HSV | Duration |
| --- | --- | --- | --- | --- |
| 1 | Stale Data | Missing/unreliable or age > 10 min | 170,255,255 | 10 s |
| 2 | Urgent Low | < 3.0 mmol/L | 0,255,255, Pulse | 30 s |
| 3 | Low Glucose | < 3.9 mmol/L | 0,255,255 | 20 s |
| 4 | Fast Falling | SingleDown / DoubleDown | 21,255,255 | 10 s |
| 5 | High Glucose | > 13.0 mmol/L | 200,255,255 | 15 s |
| 6 | Fast Rising | SingleUp / DoubleUp | 43,255,255 | 10 s |

These are user-configurable indication settings, not medical recommendations.
Default cooldown is 300 seconds per event. The same sensor timestamp does not
repeat a glucose alert. New measurements in a persistent condition can alert again
after cooldown. Stale/no-data events may repeat after cooldown without a new
sample. A more dangerous event uses its own cooldown and can interrupt a less
important alert. Only one alert runs at a time. Live alerts override tests.

Each alert reads all current colors, writes a recovery snapshot before changing
RGB and restores/read-verifies all 88 colors afterward. On failure the snapshot
is retained; recovery after restart/reconnect requires an explicit choice. Do not
replay an old snapshot if you intentionally changed your lighting meanwhile.
Snapshots match the exact device and USB path, so use the original USB port.

## Simulator and manual acceptance

**Simulator → Run All Tests** previews Fast Falling 5.2, Low 3.5, Urgent Low 2.8,
Fast Rising 9.5, High 14.2 mmol/L and No Data, five seconds each. Preview mode sends
no HID writes. To test the hardware, explicitly enable physical output first.
TEST readings do not enter the live dashboard or live alert evaluation.

Follow [the real-device checklist](docs/MANUAL_TEST.md) to validate colors,
restoration, unplug/reconnect, recovery and exit. Automated tests are not a
substitute for that acceptance.

## Data and limitations

Local files live in `%LOCALAPPDATA%\DiaHub RGB Alert` (override with `--data-dir`).
The project does not include a real server URL, token or patient readings. Event
history is memory-only and limited to 500 entries; it disappears on exit. Logs
contain operational messages without glucose, URLs, tokens or raw HTTP errors.
See [security and privacy](SECURITY.md).

The app cannot wake a sleeping PC or guarantee recovery on disconnected hardware.
Sequential single-LED writes limit animation smoothness and preemption speed.
Keep other RGB controllers closed. Windows startup is opt-in and opens the app
idle. The unsigned build may trigger Windows reputation prompts. There is no
automatic updater or installer.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Only the on-screen keyboard changes | Check **Send TEST alerts to the connected keyboard** in Simulator. |
| Connected, but the LEDs do not change | Enable Per-key RGB in Launcher, close Launcher, then reconnect in the app. Type 0 alone does not prove the mode is enabled. |
| No supported device found | Use USB mode, a data-capable cable and the exact supported model. Bluetooth is unsupported. |
| Failed to load Python DLL | Extract the whole release and keep `_internal` next to the EXE. Do not use the intermediate EXE in `build`. |
| App stays in the tray after closing its window | Choose **Exit** in the tray to shut down and restore RGB. |
| Another instance is already running | Open or exit the existing tray instance before launching another copy. |
| Recovery pending | Connect the same device and USB port; restore or explicitly discard the old snapshot in Keyboard settings. |
| 401 / 403 | Check your dedicated read-only token and subject permissions. |
| 429 / network error | Monitoring retries with exponential backoff; check connectivity and server availability. |
| Glucose is unavailable or trend is `?` | Check data age, timestamp, noise and uploader direction. Invalid data is not shown as current glucose. |

Report reproducible issues using the repository's
[issue forms](https://github.com/Serjik85/DiaHub-RGB-Alert/issues/new/choose).
Use TEST values and redact tokens, personal URLs and medical readings.

## Architecture and development

`src/diahub_rgb/core` contains models, alert selection, settings and network worker.
`devices` defines the RGBDevice interface and target-specific HID adapter.
`providers` contains the Nightscout client. `services` handles credentials,
recovery, autostart and the single HID worker. `ui` contains the Qt pages, preview,
theme and translation entry points. GUI updates use queued Qt signals; network
and HID work never runs on the GUI thread. Exit stops workers, attempts restoration
and closes the handle before ending the event loop.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check src tests scripts
.\.venv\Scripts\python.exe -m ruff format --check src tests scripts
```

Tests cover mocked discovery/packets/unsolicited HID/errors/timeouts, HSV and
recovery, preemption/disconnection, parsing and token redaction, thresholds,
cooldown/deduplication, credential storage, worker shutdown and UI preview isolation.
CI runs on Windows with Python 3.10 and 3.12. Tests never change physical LEDs.
`requirements-build.txt` pins the direct dependencies used for release validation.
See [CONTRIBUTING.md](CONTRIBUTING.md) for development and device-adapter guidance.

## Build Windows EXE

```powershell
.\build.ps1
.\dist\DiaHub-RGB-Alert\DiaHub-RGB-Alert.exe
```

If PowerShell's script execution policy blocks `build.ps1`, run it with a policy
override limited to that process:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\build.ps1
```

The script runs tests and lint before PyInstaller. Distribute the **entire**
`dist\DiaHub-RGB-Alert` folder, not just the EXE. Builds are unsigned. CI can also
produce a downloadable Windows artifact. Review third-party license requirements
before distributing binary bundles, including Qt/PySide6's LGPL/commercial terms;
the project's own source is MIT.
The bundle includes `START_HERE.txt`, the project license and third-party notices.
Create a distributable ZIP and checksum with:

```powershell
.\.venv\Scripts\python.exe scripts\smoke_test.py dist\DiaHub-RGB-Alert\DiaHub-RGB-Alert.exe
.\.venv\Scripts\python.exe scripts\package_release.py --output-dir artifacts
```

Tagged versions trigger [Windows release](.github/workflows/release.yml), which
tests, builds and smoke-tests the app before publishing a ZIP and checksum.
See [the release checklist](docs/RELEASING.md) for the maintainer workflow.

For a double-click launch from the project root, use `Start DiaHub RGB Alert.cmd`.
The EXE under `build\DiaHub-RGB-Alert` is an intermediate build artifact and cannot
run by itself: its runtime DLLs are assembled only in `dist\DiaHub-RGB-Alert`.
If you see "Failed to load Python DLL" with a path under `build`, launch the copy
under `dist` instead. Keep its `_internal` folder next to the EXE.

Before contributing or publishing, review tracked files and staged changes for
secrets and personal data. Local configs, recovery, logs, .venv and build outputs
are excluded from Git. Release binaries are attached to GitHub Releases.

## Sources

- [Keychron QMK firmware](https://github.com/Keychron/qmk_firmware)
- [RGB protocol reference](https://github.com/Tymon3310/keychron-vial/blob/main/docs/firmware/rgb-protocol.md)
- [QMK Raw HID](https://docs.qmk.fm/features/rawhid)
- [Nightscout source](https://github.com/nightscout/cgm-remote-monitor)
- [Nightscout documentation](https://nightscout.github.io/)
- [Qt for Python](https://doc.qt.io/qtforpython-6/)

See [protocol notes](docs/PROTOCOL.md) for the strict command allowlist and recovery
design. The supplied device experiments take precedence over generic references.
See [the local validation record](docs/VALIDATION.md) for what was actually tested.

## License

[MIT](LICENSE), © 2026 Serhii Tkachenko.
