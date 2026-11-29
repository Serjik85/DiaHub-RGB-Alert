# Contributing

Bug reports, documentation improvements and additional RGB device adapters are welcome.
Use English for code, comments, issues, pull requests and documentation.

## Development setup

```powershell
git clone https://github.com/Serjik85/DiaHub-RGB-Alert.git
cd DiaHub-RGB-Alert
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe -m pip install -e . --no-deps
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check src tests scripts
.\.venv\Scripts\python.exe -m ruff format --check src tests scripts
```

Keep changes focused and describe the resulting behavior. Add tests for meaningful
failure cases. Use synthetic readings and mock HID in automated tests. Physical
tests must remain separate and explicitly initiated by the person using the device.

## Hardware safety boundary

The existing adapter supports only Keychron K1 V6 ISO RGB via USB on stock V1.1.1.
Do not broaden its VID/PID filter without documented compatibility and separate
hardware validation. New devices should implement `RGBDevice` in their own adapter.
Do not add firmware flashing, DFU, bootloader changes, factory resets, keymap writes,
unknown commands or EEPROM writes to dynamic alerts. Every color-changing session
must preserve, restore and verify the original colors, including error paths.

## Privacy and releases

Never commit tokens, personal Nightscout URLs, real patient readings, local logs,
recovery snapshots or credential files. Use `.invalid` domains and explicit TEST
values in fixtures and screenshots. See [SECURITY.md](SECURITY.md).

Follow [the maintainer release checklist](docs/RELEASING.md). Version tags trigger
Windows verification, packaging and publication. Do not move published tags.
Contributions are distributed under the project's MIT license.
