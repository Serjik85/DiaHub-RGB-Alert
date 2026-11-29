# Local validation — 2026-11-29

Executed in the Windows workspace with Python 3.10.0, PySide6 6.12.0,
hidapi 0.15.0, requests 2.34.2, keyring 25.7.0, pytest 8.4.2,
Ruff 0.17.6 and PyInstaller 6.22.3.

| Check | Observed result |
| --- | --- |
| `python -m pytest -q` | 66 passed |
| `python -m ruff check src tests` | Passed |
| `python -m ruff format --check src tests` | 29 files already formatted |
| `python -m pip check` | No broken requirements found |
| Source GUI start → screenshot → graceful exit | Exit code 0 |
| Dark dashboard, light dashboard, TEST simulator | Captured from Qt widgets and visually inspected |
| Windows PyInstaller directory build | Completed successfully |
| Frozen EXE start → screenshot → graceful exit | Exit code 0; screenshot produced |
| Frozen HID / Windows credential backend modules | Present in bundle/archive |
| Public source/assets scan for the supplied personal server address | No matches |
| Token/password/URL source review | Only runtime fields, public documentation URLs and synthetic test credentials |

The GUI subprocess test specifically verifies graceful exit and removal of the
instance lock. This caught and fixed an initial close-event veto during shutdown.
The pre-existing pytest 9.2.0 failed internally before test execution; development
dependencies now use pytest >=8,<9, validated with 8.4.2.

The automatic suite uses fake HID devices and mocked HTTP/credential backends.
The source and frozen-app screenshot checks enumerate supported USB interfaces
read-only; they never connect a handle, issue RGB commands or contact Nightscout.
Screenshots contain no patient data; the simulator screenshot contains explicit
TEST values only.

## Maintainer-reported physical check

The maintainer confirmed that physical TEST output works on the target keyboard
after enabling the Simulator's physical-output checkbox. This is a user-reported
hardware result, separate from the automated mock suite.

## Still requires broader acceptance

- Exact pulse characteristics, priority interruption and verified restoration
  after actual USB loss/crash across repeated sessions.
- Live HTTPS authentication and readings from the user's Nightscout server;
  no actual token was provided or requested outside the GUI.
- Windows Credential Manager persistence with the user's token, Windows autostart,
  tray interactions, notifications and sleep/resume behavior on the user's session.
- Clean-machine execution of the unsigned binary. CI results are available in
  the repository's Actions tab and attached to the release commit.

The firmware/protocol experiments in the original brief are prior evidence from
the requester. They are not new hardware results from this implementation.
Follow [MANUAL_TEST.md](MANUAL_TEST.md) before relying on supplementary RGB output.
No medical alarms were changed. Current publication and CI status are recorded on
GitHub; this document distinguishes local tests from separately reported hardware
behavior. The release bundle also retains the maintainer's attribution in About
and Windows executable properties.
