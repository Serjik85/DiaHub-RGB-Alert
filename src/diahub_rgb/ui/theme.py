def stylesheet(theme: str) -> str:
    dark = theme == "Dark"
    bg, panel, text, muted, border = (
        ("#10151f", "#192231", "#edf3fa", "#9eafc5", "#2c3b50")
        if dark
        else ("#f1f5f9", "#ffffff", "#142337", "#5b6d83", "#d2dce7")
    )
    return f"""
    QWidget {{ background: {bg}; color: {text}; font-family: 'Segoe UI'; font-size: 13px; }}
    QMainWindow, QStackedWidget, QScrollArea {{ background: {bg}; }}
    QFrame#Card, QGroupBox {{ background: {panel}; border: 1px solid {border}; border-radius: 12px; }}
    QGroupBox {{ margin-top: 18px; padding: 20px 12px 12px; font-weight: 600; }}
    QGroupBox::title {{ subcontrol-origin: margin; left: 16px; }}
    QLabel {{ background: transparent; }}
    QLabel#Heading {{ font-size: 28px; font-weight: 650; }}
    QLabel#Glucose {{ font-size: 64px; font-weight: 700; color: #49d9bc; }}
    QLabel#Muted {{ color: {muted}; }}
    QLabel#Brand {{ font-size: 21px; font-weight: 700; color: #49d9bc; padding: 12px; }}
    QLabel#Test {{ color: #f6bd60; font-size: 18px; font-weight: 600; }}
    QPushButton {{ background: {panel}; border: 1px solid {border}; border-radius: 7px; padding: 9px 14px; }}
    QPushButton:hover {{ border-color: #49b9a9; }}
    QPushButton:disabled {{ color: {muted}; }}
    QPushButton#Primary {{ background: #158471; color: white; border: 0; font-weight: 600; }}
    QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{ background: {panel}; border: 1px solid {border};
        border-radius: 6px; padding: 7px; min-height: 19px; selection-background-color: #158471; }}
    QListWidget {{ background: {bg}; border: 0; outline: 0; }}
    QListWidget::item {{ padding: 13px 16px; border-radius: 7px; margin: 3px; }}
    QListWidget::item:selected {{ background: {panel}; color: #49d9bc; }}
    QTableWidget {{ background: {panel}; border: 1px solid {border}; gridline-color: {border}; }}
    QHeaderView::section {{ background: {panel}; padding: 9px; border: 0; color: {muted}; }}
    QCheckBox {{ spacing: 8px; background: transparent; }}
    QCheckBox::indicator {{ width: 16px; height: 16px; }}
    QScrollBar:vertical {{ background: {bg}; width: 9px; }}
    QScrollBar::handle:vertical {{ background: {border}; border-radius: 4px; min-height: 25px; }}
    QToolTip {{ background: {panel}; color: {text}; border: 1px solid {border}; }}
    """
