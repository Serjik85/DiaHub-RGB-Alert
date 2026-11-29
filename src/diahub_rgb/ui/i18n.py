"""All visible strings can be routed through Qt translation catalogs later."""

from PySide6.QtCore import QCoreApplication, QTranslator

SUPPORTED_LOCALES = {"en": "English"}
PLANNED_LOCALES = {"ru": "Russian", "uk": "Ukrainian", "da": "Danish"}


def tr(text: str) -> str:
    return QCoreApplication.translate("DiaHub", text)


def load_catalog(app, path: str) -> QTranslator | None:
    translator = QTranslator(app)
    if translator.load(path):
        app.installTranslator(translator)
        return translator
    return None
