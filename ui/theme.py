"""
تم تیره و مدرن نرم‌افزار طراحی فرش (Windows 11 Fluent Dark Theme)
"""
DARK_THEME_QSS = """
QMainWindow {
    background-color: #1e1e24;
    color: #f0f0f5;
}

QWidget {
    background-color: #1e1e24;
    color: #e2e2e9;
    font-family: "Segoe UI", "Tahoma", sans-serif;
    font-size: 13px;
}

QMenuBar {
    background-color: #18181c;
    color: #f0f0f5;
    border-bottom: 1px solid #2d2d38;
    padding: 2px;
}

QMenuBar::item {
    background: transparent;
    padding: 6px 12px;
    border-radius: 4px;
}

QMenuBar::item:selected {
    background-color: #2b2b36;
}

QMenu {
    background-color: #22222a;
    color: #f0f0f5;
    border: 1px solid #383846;
    border-radius: 6px;
    padding: 4px;
}

QMenu::item {
    padding: 6px 24px 6px 12px;
    border-radius: 4px;
}

QMenu::item:selected {
    background-color: #3d3d52;
}

QToolBar {
    background-color: #18181c;
    border-bottom: 1px solid #2d2d38;
    spacing: 6px;
    padding: 4px 8px;
}

QToolButton {
    background-color: transparent;
    color: #f0f0f5;
    border: 1px solid transparent;
    border-radius: 5px;
    padding: 6px;
    font-weight: 500;
}

QToolButton:hover {
    background-color: #2b2b38;
    border: 1px solid #3d3d50;
}

QDockWidget {
    color: #f0f0f5;
    font-weight: bold;
}

QDockWidget::title {
    background-color: #18181c;
    padding: 8px;
    border-bottom: 1px solid #2d2d38;
}

QStatusBar {
    background-color: #141418;
    color: #9e9eb4;
    border-top: 1px solid #282834;
    font-size: 12px;
}

QPushButton {
    background-color: #2c2c3a;
    color: #f0f0f5;
    border: 1px solid #424254;
    border-radius: 5px;
    padding: 6px 14px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #3a3a4c;
    border-color: #585870;
}

QPushButton#PrimaryButton {
    background-color: #0d6efd;
    color: #ffffff;
    border: 1px solid #2b7fff;
    font-weight: bold;
}

QPushButton#PrimaryButton:hover {
    background-color: #1877f2;
}

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background-color: #15151a;
    color: #ffffff;
    border: 1px solid #383848;
    border-radius: 5px;
    padding: 5px 8px;
}

QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {
    border: 1px solid #0d6efd;
    background-color: #1b1b22;
}
"""