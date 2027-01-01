"""
دیالوگ‌های فاز ۸: ذخیره موتیف در کتابخانه و مرور/درج از کتابخانه
"""
import numpy as np
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
    QLineEdit, QPushButton, QGroupBox, QListWidget, QListWidgetItem,
    QCheckBox, QMessageBox, QInputDialog
)
from PySide6.QtGui import QColor, QImage, QPixmap, QIcon
from PySide6.QtCore import Qt

from core import motif_library


def rgb_to_icon(rgb: np.ndarray, size: int = 56) -> QIcon:
    h, w = rgb.shape[:2]
    img = QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888).copy()
    px = QPixmap.fromImage(img).scaled(size, size, Qt.KeepAspectRatio, Qt.FastTransformation)
    return QIcon(px)


class SaveMotifDialog(QDialog):
    """نام‌گذاری موتیف انتخاب‌شده برای ذخیره در کتابخانه."""

    def __init__(self, default_name: str, w: int, h: int, corner_rgb: tuple, parent=None):
        super().__init__(parent)
        self.setWindowTitle("ذخیره موتیف در کتابخانه")
        self.setMinimumWidth(380)
        self.setLayoutDirection(Qt.RightToLeft)
        self.init_ui(default_name, w, h, corner_rgb)

    def init_ui(self, default_name, w, h, corner_rgb):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        box = QGroupBox(f"اندازه موتیف: {w} × {h} گره")
        grid = QGridLayout(box)
        grid.setSpacing(10)
        grid.addWidget(QLabel("نام موتیف:"), 0, 0)
        self.name_edit = QLineEdit(default_name)
        grid.addWidget(self.name_edit, 0, 1)
        grid.addWidget(QLabel("زمینه شفاف:"), 1, 0)
        r, g, b = (int(v) for v in corner_rgb)
        sw = QLabel(f"■ RGB ({r}, {g}, {b})")
        sw.setStyleSheet(f"color: rgb({r},{g},{b}); font-weight: bold;")
        grid.addWidget(sw, 1, 1)
        layout.addWidget(box)

        hint = QLabel("رنگ گوشه بالا-چپ موتیف هنگام درج، شفاف فرض می‌شود (روی طرح نمی‌نشیند). نام تکراری خودکار شماره می‌گیرد.")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #aaa; font-size: 11px;")
        layout.addWidget(hint)

        btn_layout = QHBoxLayout()
        self.btn_ok = QPushButton("ذخیره در کتابخانه")
        self.btn_ok.setObjectName("PrimaryButton")
        self.btn_ok.clicked.connect(self.accept)
        self.btn_cancel = QPushButton("انصراف")
        self.btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(self.btn_ok)
        btn_layout.addWidget(self.btn_cancel)
        layout.addLayout(btn_layout)

    def get_name(self) -> str:
        return self.name_edit.text().strip() or "موتیف"


class MotifLibraryDialog(QDialog):
    """مرور کتابخانه، درج موتیف در طرح، تغییرنام و حذف."""

    def __init__(self, lib_path: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("کتابخانه موتیف‌ها")
        self.resize(460, 520)
        self.setLayoutDirection(Qt.RightToLeft)
        self.lib_path = lib_path
        self.init_ui()
        self.refresh_list()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        self.list = QListWidget()
        self.list.setIconSize(QPixmap(56, 56).size())
        self.list.itemDoubleClicked.connect(lambda *_: self.accept())
        layout.addWidget(self.list)

        self.chk_transparent = QCheckBox("زمینه موتیف شفاف باشد (پیشنهاد می‌شود)")
        self.chk_transparent.setChecked(True)
        layout.addWidget(self.chk_transparent)

        row = QHBoxLayout()
        self.btn_insert = QPushButton("📌 درج در طرح")
        self.btn_insert.setObjectName("PrimaryButton")
        self.btn_insert.clicked.connect(self.accept)
        self.btn_rename = QPushButton("✏️ تغییرنام")
        self.btn_rename.clicked.connect(self.rename_selected)
        self.btn_delete = QPushButton("🗑️ حذف")
        self.btn_delete.clicked.connect(self.delete_selected)
        row.addWidget(self.btn_insert)
        row.addWidget(self.btn_rename)
        row.addWidget(self.btn_delete)
        layout.addLayout(row)

        close_row = QHBoxLayout()
        close_row.addStretch()
        self.btn_close = QPushButton("بستن")
        self.btn_close.clicked.connect(self.reject)
        close_row.addWidget(self.btn_close)
        layout.addLayout(close_row)

    def refresh_list(self):
        self.list.clear()
        for entry in motif_library.list_motifs(self.lib_path):
            data = motif_library.get_motif(self.lib_path, entry["name"])
            item = QListWidgetItem(f"{entry['name']} ({entry['width']}×{entry['height']})")
            if data is not None:
                item.setIcon(rgb_to_icon(data[0]))
            item.setData(Qt.UserRole, entry["name"])
            self.list.addItem(item)
        if self.list.count() == 0:
            self.list.addItem("کتابخانه خالی است — اول با راست‌کلیک روی یک محدوده، موتیف ذخیره کنید.")

    def selected_name(self):
        item = self.list.currentItem()
        if not item:
            return None
        return item.data(Qt.UserRole)

    def use_transparent(self) -> bool:
        return self.chk_transparent.isChecked()

    def rename_selected(self):
        name = self.selected_name()
        if not name:
            QMessageBox.warning(self, "انتخاب موتیف", "اول یک موتیف را از فهرست انتخاب کنید.")
            return
        new_name, ok = QInputDialog.getText(self, "تغییرنام موتیف", "نام جدید:", text=name)
        if not ok:
            return
        try:
            motif_library.rename_motif(self.lib_path, name, new_name)
        except (KeyError, ValueError) as e:
            QMessageBox.warning(self, "خطا", str(e) or "تغییرنام ممکن نشد.")
            return
        self.refresh_list()

    def delete_selected(self):
        name = self.selected_name()
        if not name:
            QMessageBox.warning(self, "انتخاب موتیف", "اول یک موتیف را از فهرست انتخاب کنید.")
            return
        ask = QMessageBox.question(
            self, "حذف موتیف", f"«{name}» برای همیشه از کتابخانه حذف شود؟",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if ask != QMessageBox.Yes:
            return
        motif_library.delete_motif(self.lib_path, name)
        self.refresh_list()