import argparse
import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from PySide6.QtCore import QLockFile, QTimer
from PySide6.QtWidgets import QApplication, QMessageBox

from diahub_rgb.core.config import Config, data_directory
from diahub_rgb.ui.main_window import MainWindow


def configure_logging(directory: Path, level: str) -> None:
    logger = logging.getLogger("diahub_rgb")
    logger.setLevel(level)
    handler = RotatingFileHandler(directory / "app.log", maxBytes=256_000, backupCount=2, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logger.addHandler(handler)
    # requests/urllib3 debug traces may contain query credentials. Never enable them.
    for name in ("requests", "urllib3"):
        logging.getLogger(name).disabled = True
        logging.getLogger(name).setLevel(logging.CRITICAL + 1)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="DiaHub RGB Alert")
    parser.add_argument("--minimized", action="store_true")
    parser.add_argument("--data-dir", type=Path, help="Override local settings directory")
    parser.add_argument(
        "--screenshot", type=Path, help="Capture the real GUI and exit without connecting HID"
    )
    args = parser.parse_args(argv)
    app = QApplication([sys.argv[0]])
    app.setApplicationName("DiaHub RGB Alert")
    app.setOrganizationName("DiaHub")
    app.setQuitOnLastWindowClosed(False)
    directory = args.data_dir or data_directory()
    directory.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(directory / "application.lock"))
    if not lock.tryLock(100):
        QMessageBox.information(None, "DiaHub RGB Alert", "Another instance is already running.")
        return 1
    try:
        try:
            config = Config.load(directory / "config.local.json")
        except (ValueError, TypeError, KeyError, OSError):
            config = Config()
            QMessageBox.warning(
                None, "DiaHub RGB Alert", "Settings could not be loaded. Defaults will be used."
            )
        configure_logging(directory, config.logging_level)
        window = MainWindow(config, directory)
        if args.screenshot:
            window.show()

            def capture():
                args.screenshot.parent.mkdir(parents=True, exist_ok=True)
                window.grab().save(str(args.screenshot))
                window.request_exit()

            QTimer.singleShot(800, capture)
        elif args.minimized or config.start_minimized:
            if not window.tray.isVisible():
                window.showMinimized()
        else:
            window.show()
        return app.exec()
    finally:
        lock.unlock()
