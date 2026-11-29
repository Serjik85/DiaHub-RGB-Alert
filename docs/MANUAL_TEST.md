# Manual acceptance on the real keyboard

Automated tests use fake devices and must never change actual LEDs. These steps
are for an explicit user-initiated physical test, after reviewing the app.

1. Connect the exact Keychron K1 V6 ISO RGB by USB. Keep stock V1.1.1 firmware.
2. In Launcher enable Per-key RGB and choose a recognizable multicolor layout.
   Close Launcher. Do not flash, reset, change keymaps or save alerts to EEPROM.
3. Run the app; detect and connect the supported raw HID device. Confirm VIA 12,
   RGB protocol 1 and 88 LEDs. Take a manual backup from Keyboard settings.
4. In Simulator leave physical output unchecked. Run all scenarios; only the
   on-screen matrix should change, with explicit TEST labels. Dashboard must not
   show any simulated glucose.
5. Enable physical output explicitly. Run one scenario, then Run All Tests. Each
   scenario lasts five seconds after painting. Check red low/urgent low, orange
   falling, yellow rising, purple high, blue stale/no-data. Verify original colors
   return after each test. Urgent Low should pulse moderately; also test Solid
   and reduced brightness. Sequential USB writes may make pulse less smooth.
6. During a test press Stop tests & restore, then test Exit. Check restoration.
7. During an active test unplug USB. The UI must remain responsive and report a
   retained recovery snapshot. Reconnect to the same port. Recovery must require
   an explicit choice. Restore and verify. If lighting was intentionally changed,
   decline and discard the old snapshot instead of replaying it.
8. Optional controlled crash test: terminate the app during an active TEST.
   Restart, connect, and verify it offers recovery before allowing new alerts.
9. Enter your own HTTPS URL and read-only token. Save credentials. Test Connection,
   then Start Monitoring. Confirm mmol/L, trend, timestamp, age and status against
   Nightscout. No credentials or medical data should appear in `app.log`.
10. Test wrong token, unreachable server, stale/noisy/future data with a controlled
    fixture server or mocks. Check errors/backoff, no stale glucose interpreted as
    current, and unknown trends shown as `?`. Do not change real glucose to test.
11. Test pause/resume, stop, tray commands, both themes, start minimized and opt-in
    Windows autostart. Autostart opens the app but does not begin monitoring or HID
    control automatically. Do not leave test autostart enabled unintentionally.

Record date, exact device/firmware, steps, observed results and any failure.
The maintainer has confirmed working physical TEST output; the full recovery,
failure and repeated-session checklist still needs broader acceptance. Passing
mock tests does not certify device compatibility or medical reliability. Do not
disable official CGM alarms.
