# Keychron USB protocol and safety boundary

Target: K1 Version 6, K1X ISO RGB, ISO Nordic, stock V1.1.1; 88 LEDs.
VID/PID `3434:0D11`, usage page/usage `FF60:61`, interface 1. USB only.
The supplied physical experiments are the authority for this target. They are
prior evidence from the requester, not hardware validation performed by the tests.

Every output report is 33 bytes: report ID 0 followed by a zero-padded 32-byte
payload. Input reports are 32 bytes. One worker owns the handle and serializes
all operations. Requests skip malformed/unsolicited reports, including `A3 02 FF`,
and wait up to 3 seconds for the matching command echo. RGB byte 2 must be zero.
VIA response parsing is separate: `01 00 0C` means VIA 12, not an RGB status.

| Payload | Purpose | Response |
| --- | --- | --- |
| `01` | VIA version, connection only | bytes 1–2, big endian |
| `A8 01` | RGB protocol | byte 3, expected 1 |
| `A8 05` | LED count | byte 3, expected 88 |
| `A8 07` | Per-key type | byte 3; 0 does not prove mode is enabled |
| `A8 06 row FF FF FF 00` | Matrix, rows 0–5 | from byte 3; FF = absent |
| `A8 09 index 01` | Read one LED | HSV bytes 3–5 |
| `A8 0A index 01 H S V` | Volatile single LED write | status byte 2 |

HSV components are bytes 0–255. Every write affects exactly one LED. Bulk write
optimizations are deliberately absent. The public request method is an allowlist
and rejects every other command, especially `A8 02` (EEPROM), mode changes,
firmware/DFU, keymaps, bootloader and reset commands.

An alert captures all 88 current colors and atomically writes a device-bound
snapshot to disk before changing anything. Preemption reuses the same original
snapshot. On completion, stop, error and exit the worker attempts restoration and
reads back every LED. A failed restore retains the snapshot. On reconnection or
restart, the app asks before replaying an old snapshot and blocks new alerts until
it is restored or explicitly discarded. Snapshot identity includes VID, PID, raw
HID usage, interface, serial (if available), LED count and SHA-256 of USB path.
Changing USB ports may prevent matching; use the original port. Devices without
unique serials cannot be distinguished perfectly if substituted on the same path.

Recovery cannot be guaranteed after power loss, device loss or disk failure.
The snapshot is not a permanent default. The next alert reads current colors again.
Manual backups are separate and restored only by an explicit action.

Pulse uses a four-second brightness cycle with updates no faster than every 0.6s,
without changing firmware RGB modes. It can be disabled per rule with Solid.
Rendering 88 keys sequentially limits smoothness and preemption latency. Do not
run Launcher or another RGB controller concurrently.

## References consulted

- [Keychron QMK source](https://github.com/Keychron/qmk_firmware)
- [RGB protocol reference](https://github.com/Tymon3310/keychron-vial/blob/main/docs/firmware/rgb-protocol.md)
- [QMK Raw HID](https://docs.qmk.fm/features/rawhid)
- [Keychron Launcher](https://launcher.keychron.com/)

The third-party reference describes EEPROM saving and other commands; those are
outside this app's allowlist. No firmware installation is required or performed.
