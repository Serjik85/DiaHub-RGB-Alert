from diahub_rgb.core.config import Config
from diahub_rgb.core.models import Event
from diahub_rgb.ui.main_window import MainWindow


def test_application_screenshot_exits(tmp_path):
    import subprocess
    import sys

    # Launch a real event loop in a child process. Mock scan so no real HID is touched.
    source = """
import sys
from diahub_rgb.services.rgb import RGBService
original = RGBService._handle
def handle(self, action, data):
    if action != 'scan':
        return original(self, action, data)
RGBService._handle = handle
from diahub_rgb.app import main
raise SystemExit(main(['--data-dir', sys.argv[1], '--screenshot', sys.argv[2]]))
"""
    screenshot = tmp_path / "window.png"
    result = subprocess.run(
        [sys.executable, "-c", source, str(tmp_path), str(screenshot)],
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == 0, result.stderr
    assert screenshot.exists()
    assert not (tmp_path / "application.lock").exists()


def test_all_pages_preview_and_clean_shutdown(tmp_path, qapp, monkeypatch):
    # Never enumerate or open real HID during automated tests.
    monkeypatch.setattr("diahub_rgb.services.rgb.discover", lambda: [])
    monkeypatch.setattr(
        "diahub_rgb.services.rgb.RGBService._handle",
        lambda self, action, data: None if action == "scan" else None,
    )
    window = MainWindow(Config(), tmp_path)
    try:
        window.show()
        qapp.processEvents()
        assert window.pages.count() == 7
        for page in range(7):
            window.nav.setCurrentRow(page)
            qapp.processEvents()
            assert window.pages.currentIndex() == page
        window.simulate(Event.LOW)
        assert "TEST" in window.sim_label.text()
        assert window.reading is None
        assert window.history.rowCount() == 0
        assert window.rgb.original is None
        window.stop_simulation()
        window.save_alerts()
        assert (tmp_path / "config.local.json").exists()
        window._record("test", "Low", "TEST", test=True)
        assert window.history.rowCount() == 1
        window.history_checkbox.setChecked(False)
        assert window.history.rowCount() == 0
    finally:
        window.tick.stop()
        window.sim_timer.stop()
        window.rgb.shutdown()
        window.rgb.thread.join(3)
        window.tray.hide()
        window.hide()
        window.deleteLater()
