from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from diahub_rgb.devices.keychron import MATRIX


class KeyboardPreview(QWidget):
    """Electrical matrix preview; not an invented physical key mapping."""

    def __init__(self):
        super().__init__()
        self.color = None
        self.setMinimumHeight(185)
        self.setToolTip(
            "88 LEDs in the verified electrical matrix. Only Esc/F1/F2 key positions are confirmed."
        )

    def set_color(self, hsv) -> None:
        self.color = hsv
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        unit = min((self.width() - 20) / 17, (self.height() - 10) / 6)
        offset = (self.width() - unit * 17) / 2
        color = (
            QColor.fromHsv(round(self.color[0] * 359 / 255), self.color[1], self.color[2])
            if self.color
            else QColor("#33465d")
        )
        for row, indices in enumerate(MATRIX):
            for col, led in enumerate(indices):
                if led == 255:
                    continue
                rect = QRectF(offset + col * unit, 5 + row * unit, unit - 5, unit - 5)
                painter.setBrush(color)
                painter.setPen(QPen(QColor("#668198"), 0.5))
                painter.drawRoundedRect(rect, 4, 4)
                painter.setPen(QColor("#ffffff") if color.lightness() < 140 else QColor("#10202c"))
                painter.drawText(
                    rect, Qt.AlignmentFlag.AlignCenter, {0: "Esc", 1: "F1", 2: "F2"}.get(led, str(led))
                )
