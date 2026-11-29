import logging
import time
import uuid
from copy import deepcopy
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QAction, QColor, QDesktopServices, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QSystemTrayIcon,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from diahub_rgb import __author__, __email__, __version__
from diahub_rgb.core.alerts import AlertEngine
from diahub_rgb.core.config import Config
from diahub_rgb.core.models import PRIORITY, Event, Reading
from diahub_rgb.core.monitor import Monitor
from diahub_rgb.providers.nightscout import normalize_url
from diahub_rgb.services import autostart
from diahub_rgb.services.credentials import Credentials
from diahub_rgb.services.rgb import RGBJob, RGBService
from diahub_rgb.ui.i18n import tr
from diahub_rgb.ui.preview import KeyboardPreview
from diahub_rgb.ui.theme import stylesheet

DISCLAIMER = (
    "Supplementary visual indicator only. Not a medical device or a replacement for Dexcom, Libre or "
    "other official alarms. Do not use for insulin dosing or control of medical devices. "
    "Sleep, USB disconnection, delayed data or software errors can prevent alerts. "
    "Keep your official medical alarms enabled."
)
SCENARIOS = [
    (Event.FALLING, 5.2, "SingleDown"),
    (Event.LOW, 3.5, "Flat"),
    (Event.URGENT, 2.8, "DoubleDown"),
    (Event.RISING, 9.5, "SingleUp"),
    (Event.HIGH, 14.2, "Flat"),
    (Event.STALE, None, "Unknown"),
]


def label(text: str, name: str = "") -> QLabel:
    widget = QLabel(tr(text))
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setWordWrap(True)
    widget.setObjectName(name)
    return widget


def button(text, callback, primary=False):
    widget = QPushButton(tr(text))
    widget.setObjectName("Primary" if primary else "")
    widget.clicked.connect(callback)
    return widget


def spin(value, low=0, high=999, decimals=0):
    widget = QDoubleSpinBox() if decimals else QSpinBox()
    if decimals:
        widget.setDecimals(decimals)
    widget.setRange(low, high)
    widget.setValue(value)
    return widget


def combo(values, current):
    widget = QComboBox()
    widget.addItems(values)
    widget.setCurrentText(current)
    return widget


def check(text, checked):
    widget = QCheckBox(tr(text))
    widget.setChecked(checked)
    return widget


def card(title):
    frame = QFrame()
    frame.setObjectName("Card")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(20, 18, 20, 18)
    layout.addWidget(label(title, "Muted"))
    return frame, layout


def app_icon() -> QIcon:
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor("#158471"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(0, 0, 64, 64, 16, 16)
    painter.setPen(QColor("white"))
    font = painter.font()
    font.setPixelSize(34)
    font.setBold(True)
    painter.setFont(font)
    painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "D")
    painter.end()
    return QIcon(pixmap)


class MainWindow(QMainWindow):
    def __init__(self, config: Config, directory: Path):
        super().__init__()
        self.config, self.directory = config, directory
        self.engine = AlertEngine(config.rules)
        self.rgb = RGBService(directory)
        self.credentials = Credentials()
        self.monitor: Monitor | None = None
        self.connection_test: Monitor | None = None
        self.reading: Reading | None = None
        self.has_response = False
        self.last_timestamp = 0
        self.connected = False
        self.recovery_pending = False
        self.paused = False
        self.closing = False
        self.shutdown_complete = False
        self.pending: dict[str, tuple[Event, Reading | None]] = {}
        self.history_rows: dict[str, int] = {}
        self.sim_queue: list = []
        self.sim_running = False
        self.sim_id: str | None = None
        self._build()
        self._tray()
        self.rgb.signals.devices.connect(self._devices)
        self.rgb.signals.connected.connect(self._connected)
        self.rgb.signals.status.connect(self._rgb_status)
        self.rgb.signals.recovery.connect(self._offer_recovery)
        self.rgb.signals.event.connect(self._rgb_event)
        self.rgb.signals.preview.connect(self.live_preview.set_color)
        self.tick = QTimer(self)
        self.tick.timeout.connect(self._tick)
        self.tick.start(1000)
        self.sim_timer = QTimer(self)
        self.sim_timer.setSingleShot(True)
        self.sim_timer.timeout.connect(self._next_simulation)
        self.shutdown_timer = QTimer(self)
        self.shutdown_timer.timeout.connect(self._check_shutdown)
        self._load_token()
        self.rgb.send("scan")

    def _build(self):
        self.setWindowTitle("DiaHub RGB Alert")
        self.setWindowIcon(app_icon())
        self.resize(1150, 820)
        self.setMinimumSize(960, 680)
        self.setStyleSheet(stylesheet(self.config.theme))
        root = QWidget()
        outer = QHBoxLayout(root)
        outer.setContentsMargins(12, 12, 16, 12)
        side = QVBoxLayout()
        side.addWidget(label("DiaHub\nRGB Alert", "Brand"))
        self.nav = QListWidget()
        self.nav.setFixedWidth(195)
        self.nav.addItems(
            [
                tr(s)
                for s in [
                    "Dashboard",
                    "Alerts",
                    "Nightscout",
                    "Keyboard",
                    "Simulator",
                    "Event History",
                    "General & About",
                ]
            ]
        )
        side.addWidget(self.nav, 1)
        side.addWidget(label("USB • Stock firmware\nv" + __version__, "Muted"))
        side.addWidget(label(f"Created by\n{__author__}", "Muted"))
        outer.addLayout(side)
        self.pages = QStackedWidget()
        for title, build in [
            ("Your glucose, at a glance", self._dashboard),
            ("Alert preferences", self._alerts),
            ("Connect Nightscout", self._nightscout),
            ("Your keyboard", self._keyboard),
            ("Try an alert", self._simulator),
            ("Event history", self._history),
            ("Make it yours", self._general),
        ]:
            content = QWidget()
            layout = QVBoxLayout(content)
            layout.setContentsMargins(16, 8, 8, 16)
            layout.setSpacing(16)
            layout.addWidget(label(title, "Heading"))
            build(layout)
            layout.addStretch()
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(content)
            scroll.setFrameShape(QFrame.Shape.NoFrame)
            self.pages.addWidget(scroll)
        self.nav.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.nav.setCurrentRow(0)
        outer.addWidget(self.pages, 1)
        self.setCentralWidget(root)
        self.statusBar().showMessage(tr("Ready • Configure Nightscout and connect a USB keyboard"))

    def _dashboard(self, layout):
        layout.addWidget(label("Temporary alerts. Your own lighting returns when each alert ends.", "Muted"))
        frame, box = card("LIVE NIGHTSCOUT • mmol/L")
        self.glucose = label("—", "Glucose")
        box.addWidget(self.glucose)
        self.measurement = label("Waiting for a reading", "Muted")
        box.addWidget(self.measurement)
        self.validity = label("Monitoring stopped")
        box.addWidget(self.validity)
        layout.addWidget(frame)
        grid = QGridLayout()
        frame, box = card("NIGHTSCOUT")
        self.ns_status = label("Not connected")
        box.addWidget(self.ns_status)
        grid.addWidget(frame, 0, 0)
        frame, box = card("KEYBOARD • USB")
        self.kb_status = label("Not connected")
        self.protocol = label("Keychron K1 V6 ISO RGB • 88 LEDs", "Muted")
        box.addWidget(self.kb_status)
        box.addWidget(self.protocol)
        grid.addWidget(frame, 0, 1)
        layout.addLayout(grid)
        controls = QHBoxLayout()
        self.start_button = button("Start Monitoring", self.start_monitoring, True)
        self.stop_button = button("Stop Monitoring", self.stop_monitoring)
        self.stop_button.setEnabled(False)
        self.pause_button = button("Pause alerts", self.toggle_pause)
        controls.addWidget(self.start_button)
        controls.addWidget(self.stop_button)
        controls.addWidget(self.pause_button)
        layout.addLayout(controls)
        self.last_alert = label("Last alert • None", "Muted")
        layout.addWidget(self.last_alert)
        self.live_preview = KeyboardPreview()
        layout.addWidget(self.live_preview)
        layout.addWidget(label("LED matrix preview • 88 LEDs • Esc, F1 and F2 positions verified", "Muted"))

    def _alerts(self, layout):
        layout.addWidget(
            label(
                "Thresholds configure supplementary indication. Values are compared before rounding.", "Muted"
            )
        )
        self.rule_widgets = {}
        for event, rule in self.config.rules.items():
            group = QGroupBox(tr(event.value))
            grid = QGridLayout(group)
            enabled = check("Enabled", rule.enabled)
            threshold = spin(rule.threshold, 1 if event == Event.STALE else 0, 60, 1)
            threshold.setEnabled(event in (Event.URGENT, Event.LOW, Event.HIGH, Event.STALE))
            brightness = spin(rule.hsv[2], 0, 255)
            duration = spin(rule.duration, 1, 120)
            cooldown = spin(rule.cooldown, 0, 86400)
            effect = combo(["Solid", "Pulse"], rule.effect)
            color = button("Choose color", lambda checked=False, e=event: self._choose_color(e))
            color.setProperty("hsv", rule.hsv)
            self._color_button(color, rule.hsv)
            widgets = {
                "enabled": enabled,
                "threshold": threshold,
                "brightness": brightness,
                "duration": duration,
                "cooldown": cooldown,
                "effect": effect,
                "color": color,
            }
            self.rule_widgets[event] = widgets
            grid.addWidget(enabled, 0, 0)
            for col, (caption, widget) in enumerate(
                [
                    ("Maximum age (min)" if event == Event.STALE else "Threshold (mmol/L)", threshold),
                    ("Brightness", brightness),
                    ("Duration (s)", duration),
                    ("Cooldown (s)", cooldown),
                ]
            ):
                grid.addWidget(label(caption, "Muted"), 1, col)
                grid.addWidget(widget, 2, col)
            grid.addWidget(color, 3, 0)
            grid.addWidget(effect, 3, 1)
            grid.addWidget(
                button("Preview / Test", lambda checked=False, e=event: self._alert_preview(e)), 3, 2, 1, 2
            )
            layout.addWidget(group)
        layout.addWidget(button("Save alert preferences", self.save_alerts, True))

    def _choose_color(self, event):
        widget = self.rule_widgets[event]["color"]
        hsv = widget.property("hsv")
        color = QColorDialog.getColor(QColor.fromHsv(round(hsv[0] * 359 / 255), hsv[1], hsv[2]), self)
        if color.isValid():
            h, s, v, _ = color.getHsv()
            hsv = (round(max(0, h) * 255 / 359), s, v)
            widget.setProperty("hsv", hsv)
            self.rule_widgets[event]["brightness"].setValue(v)
            self._color_button(widget, hsv)

    def _color_button(self, widget, hsv):
        color = QColor.fromHsv(round(hsv[0] * 359 / 255), hsv[1], max(90, hsv[2])).name()
        widget.setStyleSheet(f"border: 2px solid {color};")

    def _collect_rules(self):
        rules = deepcopy(self.config.rules)
        for event, widgets in self.rule_widgets.items():
            rule = rules[event]
            rule.enabled = widgets["enabled"].isChecked()
            rule.threshold = widgets["threshold"].value()
            h, s, _ = widgets["color"].property("hsv")
            rule.hsv = (h, s, widgets["brightness"].value())
            rule.duration = widgets["duration"].value()
            rule.cooldown = widgets["cooldown"].value()
            rule.effect = widgets["effect"].currentText()
            rule.validate()
        return rules

    def save_alerts(self):
        try:
            candidate = deepcopy(self.config)
            candidate.rules = self._collect_rules()
            candidate.max_age = candidate.rules[Event.STALE].threshold
            candidate.save(self.directory / "config.local.json")
            self.config = candidate
            self.engine.rules = candidate.rules
            self.max_age.setValue(candidate.max_age)
            self.statusBar().showMessage(tr("Alert preferences saved"))
        except (ValueError, OSError):
            self._message("Could not save alerts. Check thresholds and local folder permissions.")

    def _nightscout(self, layout):
        layout.addWidget(
            label(
                "Use a dedicated read-only Nightscout subject. The token stays in Windows Credential Manager.",
                "Muted",
            )
        )
        group = QGroupBox(tr("Server & credentials"))
        form = QFormLayout(group)
        self.url = QLineEdit(self.config.server_url)
        self.url.setPlaceholderText("https://your-nightscout.example")
        self.token = QLineEdit()
        self.token.setEchoMode(QLineEdit.EchoMode.Password)
        self.token.setPlaceholderText(tr("Read-only access token"))
        self.token_show = check("Show token", False)
        self.token_show.toggled.connect(
            lambda on: self.token.setEchoMode(
                QLineEdit.EchoMode.Normal if on else QLineEdit.EchoMode.Password
            )
        )
        self.url.editingFinished.connect(self._load_token)
        self.poll = spin(self.config.poll_interval, 10, 3600)
        self.max_age = spin(self.config.max_age, 1, 60, 1)
        form.addRow(tr("HTTPS server URL"), self.url)
        form.addRow(tr("Access token"), self.token)
        form.addRow("", self.token_show)
        form.addRow(tr("Poll interval (seconds)"), self.poll)
        form.addRow(tr("Maximum data age (minutes)"), self.max_age)
        layout.addWidget(group)
        row = QHBoxLayout()
        self.test_connection_button = button("Test Connection", self.test_connection)
        row.addWidget(self.test_connection_button)
        row.addWidget(button("Save credentials & settings", self.save_nightscout, True))
        row.addWidget(button("Remove stored token", self.remove_credentials))
        layout.addLayout(row)
        self.connection_result = label("No connection test yet", "Muted")
        layout.addWidget(self.connection_result)
        layout.addWidget(
            label(
                "Saved changes apply the next time monitoring starts. Redirects are rejected. "
                "Tokens are never written to the project or included in error details.",
                "Muted",
            )
        )

    def _load_token(self):
        self.token.clear()
        if self.url.text().strip():
            try:
                self.token.setText(self.credentials.get(self.url.text()))
            except Exception:
                self.connection_result.setText(tr("Stored token unavailable. Enter one for this session."))

    def save_nightscout(self):
        try:
            candidate = deepcopy(self.config)
            candidate.server_url = normalize_url(self.url.text())
            candidate.poll_interval = self.poll.value()
            candidate.max_age = self.max_age.value()
            candidate.rules[Event.STALE].threshold = candidate.max_age
            candidate.validate()
            self.credentials.save(candidate.server_url, self.token.text())
            candidate.save(self.directory / "config.local.json")
            self.config = candidate
            self.engine.rules = candidate.rules
            self.rule_widgets[Event.STALE]["threshold"].setValue(candidate.max_age)
            self.connection_result.setText(tr("Settings saved • token stored in Windows Credential Manager"))
        except Exception:
            self._message("Could not save. Check the HTTPS URL, token and Windows Credential Manager access.")

    def remove_credentials(self):
        try:
            self.credentials.remove(self.url.text())
            self.token.clear()
            self.connection_result.setText(
                tr("Stored token removed. Stop monitoring to end the active session.")
            )
        except Exception:
            self._message("Could not remove stored credentials. Check the server URL and Credential Manager.")

    def test_connection(self):
        if self.connection_test:
            return
        try:
            self.connection_test = Monitor(self.url.text(), self.token.text(), self.poll.value(), once=True)
            self.connection_test.signals.status.connect(self.connection_result.setText)
            self.connection_test.signals.finished.connect(self._test_finished)
            self.test_connection_button.setEnabled(False)
            self.connection_result.setText(tr("Testing HTTPS connection…"))
            self.connection_test.start()
        except ValueError:
            self.connection_test = None
            self._message("Enter a valid HTTPS server URL.")

    def _test_finished(self):
        # The worker emits just before returning. Keep it referenced until it has actually exited.
        if self.connection_test and self.connection_test.thread.is_alive():
            QTimer.singleShot(50, self._test_finished)
            return
        self.connection_test = None
        self.test_connection_button.setEnabled(True)

    def _keyboard(self, layout):
        layout.addWidget(
            label("Keychron K1 Version 6 • K1X ISO RGB • Stock firmware V1.1.1 • USB only", "Muted")
        )
        group = QGroupBox(tr("USB Raw HID interface"))
        form = QFormLayout(group)
        self.device_list = QComboBox()
        form.addRow(tr("Device"), self.device_list)
        form.addRow(tr("VID / PID"), label("3434 / 0D11"))
        form.addRow(tr("Usage page / usage"), label("FF60 / 61 • Interface 1"))
        self.keyboard_details = label("Scan, then select Connect. Detection does not change RGB.")
        form.addRow(tr("Status"), self.keyboard_details)
        layout.addWidget(group)
        row = QHBoxLayout()
        row.addWidget(button("Detect devices", lambda: self.rgb.send("scan")))
        row.addWidget(button("Connect selected", self.connect_keyboard, True))
        layout.addLayout(row)
        instruction, box = card("PER-KEY RGB SETUP")
        box.addWidget(
            label(
                "1. Connect the keyboard by USB.\n2. Open Keychron Launcher in a supported browser.\n"
                "3. Enable Per-key RGB manually.\n4. Close Launcher before connecting here.\n\n"
                "A type value of 0 does not prove that Per-key RGB is active. "
                "This app never changes the RGB mode or saves colors to EEPROM."
            )
        )
        box.addWidget(
            button(
                "Open Keychron Launcher",
                lambda: QDesktopServices.openUrl(QUrl("https://launcher.keychron.com/")),
            )
        )
        layout.addWidget(instruction)
        row = QHBoxLayout()
        row.addWidget(button("Test RGB…", self.physical_test))
        row.addWidget(button("Backup current RGB", lambda: self.rgb.send("backup")))
        row.addWidget(button("Restore active alert", lambda: self.rgb.send("restore")))
        layout.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(button("Restore manual backup", lambda: self.rgb.send("restore_backup")))
        row.addWidget(button("Restore recovery snapshot", lambda: self.rgb.send("recover")))
        row.addWidget(button("Discard old recovery…", self.discard_recovery))
        layout.addLayout(row)
        layout.addWidget(
            label(
                "Snapshots are tied to the exact device and USB path. A failed restore is retained "
                "for manual recovery. Moving USB ports can require returning to the original port.",
                "Muted",
            )
        )

    def _devices(self, devices):
        self.device_list.clear()
        for number, info in enumerate(devices):
            self.device_list.addItem(f"Keychron K1 V6 ISO RGB • USB {number + 1}", info)
        if not devices:
            self.keyboard_details.setText(tr("No supported USB device found. Check cable and USB mode."))

    def connect_keyboard(self):
        info = self.device_list.currentData()
        if info:
            self.rgb.send("connect", info)
        else:
            self._message("No supported keyboard selected. Connect it by USB and detect devices.")

    def _connected(self, info):
        self.connected = info is not None
        self.recovery_pending = bool(info and self.rgb.recovery.path.exists())
        if info:
            self.protocol.setText(f"88 LEDs • RGB protocol {info['protocol']} • VIA {info['via']}")
        else:
            self.kb_status.setText(tr("Disconnected • waiting for USB reconnect"))

    def _rgb_status(self, message):
        self.kb_status.setText(tr(message))
        self.keyboard_details.setText(tr(message))
        self.statusBar().showMessage(tr(message))
        self.recovery_pending = self.rgb.recovery.path.exists() and self.rgb.original is None

    def _offer_recovery(self):
        self.recovery_pending = True
        answer = QMessageBox.question(
            self,
            tr("Unfinished RGB session"),
            tr(
                "An earlier session did not finish restoring RGB. Restore its snapshot to this exact device? "
                "If you changed your lighting since then, choose No and discard the snapshot in Keyboard settings."
            ),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.rgb.send("recover")

    def discard_recovery(self):
        if (
            QMessageBox.question(
                self,
                tr("Discard recovery"),
                tr("Discard the old recovery snapshot? Current keyboard colors will be kept."),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            == QMessageBox.StandardButton.Yes
        ):
            self.rgb.send("discard")

    def _simulator(self, layout):
        layout.addWidget(
            label(
                "TEST mode • Simulated readings never enter the live Dashboard or Nightscout history.", "Test"
            )
        )
        self.sim_label = label("Choose a scenario", "Test")
        layout.addWidget(self.sim_label)
        self.sim_preview = KeyboardPreview()
        layout.addWidget(self.sim_preview)
        self.physical = check("Send TEST alerts to the connected keyboard", False)
        layout.addWidget(self.physical)
        layout.addWidget(
            label(
                "Preview is local until you enable physical output. Each test lasts 5 seconds. "
                "Live monitoring alerts take priority over tests.",
                "Muted",
            )
        )
        grid = QGridLayout()
        for index, (event, value, _) in enumerate(SCENARIOS):
            text = "NO DATA" if value is None else f"{event.value.upper()} • {value:.1f} mmol/L"
            grid.addWidget(
                button(text, lambda checked=False, e=event: self.simulate(e)), index // 2, index % 2
            )
        layout.addLayout(grid)
        row = QHBoxLayout()
        self.run_all_button = button("Run All Tests", self.run_all, True)
        row.addWidget(self.run_all_button)
        row.addWidget(button("Stop tests & restore", self.stop_simulation))
        layout.addLayout(row)

    def _alert_preview(self, event):
        self.nav.setCurrentRow(4)
        self.simulate(event)

    def physical_test(self):
        self.nav.setCurrentRow(4)
        self.physical.setChecked(True)
        self.sim_label.setText(tr("Physical output selected. Choose a TEST scenario to send colors."))

    def simulate(self, event):
        if self.sim_running:
            return
        self.sim_queue = [event]
        self.sim_running = True
        self._next_simulation()

    def run_all(self):
        if self.sim_running:
            return
        self.sim_queue = [e for e, _, _ in SCENARIOS]
        self.sim_running = True
        self.run_all_button.setEnabled(False)
        self._next_simulation()

    def _next_simulation(self):
        if not self.sim_running:
            return
        if not self.sim_queue:
            self.sim_running = False
            self.sim_id = None
            self.sim_preview.set_color(None)
            self.sim_label.setText(tr("TEST • Sequence complete"))
            self.run_all_button.setEnabled(True)
            return
        event = self.sim_queue.pop(0)
        _, value, direction = next(s for s in SCENARIOS if s[0] == event)
        try:
            rule = self._collect_rules()[event]
        except ValueError:
            self.stop_simulation()
            return
        rule.duration = 5
        self.sim_label.setText(
            "TEST • "
            + ("NO DATA" if value is None else f"{event.value.upper()} • {value:.1f} mmol/L • {direction}")
        )
        self.sim_preview.set_color(rule.hsv)
        if self.physical.isChecked():
            if not self.connected or self.recovery_pending:
                self.sim_label.setText(tr("TEST • Connect keyboard and resolve pending recovery first"))
                self.sim_queue.clear()
                self.sim_timer.start(1000)
                return
            self.sim_id = "test-" + uuid.uuid4().hex
            self.rgb.send("play", RGBJob(event, rule, self.sim_id, test=True))
        else:
            self.sim_timer.start(5000)

    def stop_simulation(self):
        self.sim_timer.stop()
        self.sim_queue.clear()
        self.sim_running = False
        if self.sim_id:
            self.rgb.send("stop")
        self.sim_id = None
        self.sim_preview.set_color(None)
        self.sim_label.setText(tr("TEST • Stopped"))
        self.run_all_button.setEnabled(True)

    def _history(self, layout):
        self.history_checkbox = check(
            "Keep event history in memory for this session", self.config.history_enabled
        )
        self.history_checkbox.toggled.connect(self._history_toggle)
        layout.addWidget(self.history_checkbox)
        layout.addWidget(
            label("No glucose history is written to disk. At most 500 events are kept until exit.", "Muted")
        )
        self.history = QTableWidget(0, 6)
        self.history.setHorizontalHeaderLabels(
            [tr(s) for s in ["Time", "mmol/L", "Trend", "Alert", "Result", "Source"]]
        )
        self.history.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.history.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.history.setMinimumHeight(420)
        layout.addWidget(self.history)
        layout.addWidget(button("Clear history", self.clear_history))

    def _history_toggle(self, enabled):
        self.config.history_enabled = enabled
        if not enabled:
            self.clear_history()

    def clear_history(self):
        self.history.setRowCount(0)
        self.history_rows.clear()

    def _record(self, request_id, event, result, reading=None, test=False):
        if not self.config.history_enabled:
            return
        row = self.history_rows.get(request_id)
        if row is None:
            if self.history.rowCount() >= 500:
                self.history.removeRow(0)
                self.history_rows = {k: v - 1 for k, v in self.history_rows.items() if v > 0}
            row = self.history.rowCount()
            self.history.insertRow(row)
            self.history_rows[request_id] = row
            values = [
                datetime.now().astimezone().strftime("%H:%M:%S"),
                f"{reading.mmol:.1f}" if reading else "—",
                reading.direction if reading else "—",
                event,
                result,
                "TEST" if test else "Nightscout",
            ]
            for col, value in enumerate(values):
                self.history.setItem(row, col, QTableWidgetItem(value))
        self.history.setItem(row, 4, QTableWidgetItem(result))
        self.history.scrollToBottom()

    def _general(self, layout):
        group = QGroupBox(tr("Preferences"))
        form = QFormLayout(group)
        self.theme = combo(["Dark", "Light"], self.config.theme)
        self.language = combo(["English"], "English")
        self.log_level = combo(["DEBUG", "INFO", "WARNING", "ERROR"], self.config.logging_level)
        self.auto_start = check("Start with Windows", self.config.start_with_windows)
        self.minimized = check("Start minimized", self.config.start_minimized)
        self.to_tray = check("Minimize to system tray", self.config.minimize_to_tray)
        self.notifications = check("Notify about connection errors", self.config.notifications)
        form.addRow(tr("Theme"), self.theme)
        form.addRow(tr("Language"), self.language)
        form.addRow(tr("Logging level"), self.log_level)
        for widget in [self.auto_start, self.minimized, self.to_tray, self.notifications]:
            form.addRow(widget)
        layout.addWidget(group)
        layout.addWidget(
            label(
                "Translation architecture is ready for Russian, Ukrainian and Danish catalogs. "
                "English is currently the available language.",
                "Muted",
            )
        )
        layout.addWidget(button("Save general preferences", self.save_general, True))
        about, box = card("ABOUT DIAHUB RGB ALERT")
        box.addWidget(label(f"Created by {__author__}"))
        contact = button(__email__, lambda: QDesktopServices.openUrl(QUrl(f"mailto:{__email__}")))
        contact.setToolTip(tr("Contact the developer by email"))
        box.addWidget(contact)
        box.addWidget(
            label(
                f"Version {__version__} • MIT license • Windows 11\n"
                "Supported device: Keychron K1 V6 ISO RGB, stock V1.1.1, USB.\n"
                "github.com/Serjik85/DiaHub-RGB-Alert"
            )
        )
        box.addWidget(
            button(
                "View project on GitHub",
                lambda: QDesktopServices.openUrl(QUrl("https://github.com/Serjik85/DiaHub-RGB-Alert")),
            )
        )
        box.addWidget(label(DISCLAIMER, "Muted"))
        layout.addWidget(about)

    def save_general(self):
        try:
            candidate = deepcopy(self.config)
            candidate.theme = self.theme.currentText()
            candidate.logging_level = self.log_level.currentText()
            candidate.start_with_windows = self.auto_start.isChecked()
            candidate.start_minimized = self.minimized.isChecked()
            candidate.minimize_to_tray = self.to_tray.isChecked()
            candidate.notifications = self.notifications.isChecked()
            if candidate.start_with_windows != self.config.start_with_windows:
                autostart.set_enabled(candidate.start_with_windows)
            candidate.save(self.directory / "config.local.json")
            self.config = candidate
            logging.getLogger("diahub_rgb").setLevel(candidate.logging_level)
            self.setStyleSheet(stylesheet(candidate.theme))
            self.statusBar().showMessage(tr("General preferences saved"))
        except Exception:
            self._message("Could not save preferences or change Windows startup settings.")

    def _tray(self):
        self.tray = QSystemTrayIcon(app_icon(), self)
        menu = QMenu(self)
        actions = [
            ("Open DiaHub RGB Alert", self.showNormal),
            ("Current glucose: —", None),
            ("Start/Stop Monitoring", self._tray_monitor),
            ("Pause alerts", lambda: self.set_paused(True)),
            ("Resume alerts", lambda: self.set_paused(False)),
            ("Test RGB…", self.physical_test),
            ("Restore original RGB", lambda: self.rgb.send("restore")),
            ("Exit", self.request_exit),
        ]
        for text, callback in actions:
            action = QAction(tr(text), menu)
            if callback:
                action.triggered.connect(callback)
            else:
                self.tray_glucose = action
                action.setEnabled(False)
            menu.addAction(action)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._tray_activated)
        self.tray.setToolTip("DiaHub RGB Alert • Monitoring stopped")
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()

    def _tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.showNormal()
            self.activateWindow()

    def _tray_monitor(self):
        if self.monitor:
            self.stop_monitoring()
        else:
            self.start_monitoring()

    def start_monitoring(self):
        if self.monitor or self.closing:
            return
        try:
            self.monitor = Monitor(self.url.text(), self.token.text(), self.poll.value())
            self.monitor_max_age = self.max_age.value()
            self.reading = None
            self.last_timestamp = 0
            self.has_response = False
            self.monitor.signals.sample.connect(self._sample)
            self.monitor.signals.status.connect(self._network_status)
            self.monitor.signals.finished.connect(self._monitor_finished)
            self.monitor.start()
            self.start_button.setEnabled(False)
            self.stop_button.setEnabled(True)
            self.validity.setText(tr("Monitoring • waiting for Nightscout"))
        except ValueError:
            self.monitor = None
            self._message("Configure a valid HTTPS Nightscout URL first.")

    def stop_monitoring(self):
        if self.monitor:
            self.monitor.stop()
            self.stop_button.setEnabled(False)
            self.validity.setText(tr("Stopping monitoring…"))
        self.rgb.send("stop")

    def _monitor_finished(self):
        if self.monitor and self.monitor.thread.is_alive():
            QTimer.singleShot(50, self._monitor_finished)
            return
        self.monitor = None
        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        self.validity.setText(tr("Monitoring stopped"))

    def _sample(self, reading):
        if not self.monitor or self.monitor.stop_event.is_set():
            return
        if reading is not None and reading.test:
            return
        # A sensor timestamp going backwards must not revive an old sample.
        if reading and reading.timestamp_ms < self.last_timestamp:
            self.ns_status.setText(tr("Out-of-order reading ignored"))
            return
        self.has_response = True
        self.reading = reading
        if reading and reading.timestamp_ms <= (time.time() + 120) * 1000:
            self.last_timestamp = reading.timestamp_ms
        self._tick()

    def _network_status(self, message):
        if not self.monitor or self.monitor.stop_event.is_set():
            return
        self.ns_status.setText(tr(message))
        if "retry" in message:
            self.has_response = True
            if self.config.notifications and self.tray.isVisible():
                self.tray.showMessage("DiaHub RGB Alert", tr(message), QSystemTrayIcon.MessageIcon.Warning)

    def toggle_pause(self):
        self.set_paused(not self.paused)

    def set_paused(self, paused):
        self.paused = paused
        self.pause_button.setText(tr("Resume alerts" if paused else "Pause alerts"))
        if paused:
            self.rgb.send("stop")

    def _tick(self):
        if self.closing:
            return
        now = time.time()
        reading = self.reading
        if reading:
            reliable = reading.reliable(now, getattr(self, "monitor_max_age", self.config.max_age))
            self.glucose.setText(f"{reading.mmol:.1f} {reading.arrow}" if reliable else "—")
            try:
                stamp = datetime.fromtimestamp(reading.timestamp_ms / 1000).astimezone().strftime("%H:%M:%S")
            except (OSError, OverflowError, ValueError):
                stamp = "Invalid timestamp"
            self.measurement.setText(
                f"Last measurement {stamp} • Age {reading.age(now):.1f} min • {reading.direction}"
            )
            self.tray_glucose.setText(
                f"Current glucose: {reading.mmol:.1f} mmol/L"
                if reliable
                else tr("Current glucose: unavailable")
            )
        else:
            self.glucose.setText("—")
            self.measurement.setText(tr("No live measurement available"))
            self.tray_glucose.setText(tr("Current glucose: unavailable"))
        if not self.monitor or self.monitor.stop_event.is_set():
            return
        self.validity.setText(
            tr("Monitoring • Alerts paused" if self.paused else "Monitoring • Alerts enabled")
        )
        if not self.has_response or self.paused:
            return
        event = self.engine.select(reading, now, self.monitor_max_age)
        if not reading or not reading.reliable(now, self.monitor_max_age):
            self.validity.setText(tr("Monitoring • Data missing, stale or unreliable"))
        if event and self.connected and not self.recovery_pending:
            if any(PRIORITY[e] <= PRIORITY[event] for e, _ in self.pending.values()):
                return
            if self.engine.eligible(event, reading, time.monotonic()):
                request_id = uuid.uuid4().hex
                self.pending[request_id] = (event, reading)
                self.rgb.send("play", RGBJob(event, deepcopy(self.config.rules[event]), request_id))

    def _rgb_event(self, request_id, event, result):
        test = request_id.startswith("test-")
        pending = self.pending.get(request_id)
        reading = pending[1] if pending else None
        if pending and result == "Started":
            self.engine.mark(pending[0], reading, time.monotonic())
        self._record(request_id, event, result, reading, test)
        self.last_alert.setText(("TEST • " if test else "Last alert • ") + event + " • " + tr(result))
        if result not in ("Started", "TEST • Started"):
            self.pending.pop(request_id, None)
            if self.sim_running and request_id == self.sim_id:
                self.sim_id = None
                self.sim_timer.start(250)

    def _message(self, message):
        QMessageBox.warning(self, "DiaHub RGB Alert", tr(message))

    def changeEvent(self, event):
        if (
            event.type() == event.Type.WindowStateChange
            and self.isMinimized()
            and self.config.minimize_to_tray
            and self.tray.isVisible()
        ):
            QTimer.singleShot(0, self.hide)
        super().changeEvent(event)

    def closeEvent(self, event):
        if self.shutdown_complete:
            event.accept()
        elif self.closing:
            event.ignore()
        elif self.config.minimize_to_tray and self.tray.isVisible():
            self.hide()
            event.ignore()
        else:
            event.ignore()
            self.request_exit()

    def request_exit(self):
        if self.closing:
            return
        self.closing = True
        self.tick.stop()
        self.sim_timer.stop()
        for monitor in (self.monitor, self.connection_test):
            if monitor:
                monitor.stop()
        self.rgb.shutdown()
        self.setEnabled(False)
        self.statusBar().showMessage(tr("Stopping workers and restoring RGB…"))
        self.shutdown_timer.start(100)

    def _check_shutdown(self):
        workers = [m.thread for m in (self.monitor, self.connection_test) if m]
        if not self.rgb.thread.is_alive() and all(not t.is_alive() for t in workers):
            self.shutdown_timer.stop()
            self.tray.hide()
            self.shutdown_complete = True
            QApplication.instance().quit()
