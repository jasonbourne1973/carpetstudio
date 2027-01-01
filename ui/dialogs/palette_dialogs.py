"""
دیالوگ‌های فاز ۹: ذخیره پالت در کتابخانه و اعمال از کتابخانه
"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
    QLineEdit, QPushButton, QGroupBox, QListWidget, QListWidgetItem,
    QRadioButton, QMessageBox, QInputDialog, QButtonGroup
)
from PySide6.QtCore import Qt

from core import palette_library


class SavePaletteDialog(QDialog):
    """نام‌گذاری پالت فعلی برای ذخیره در کتابخانه."""

    def __init__(self, default_name: str, count: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle("ذخیره پالت در کتابخانه")
        self.setMinimumWidth(380)
        self.setLayoutDirection(Qt.RightToLeft)
        self.init_ui(default_name, count)

    def init_ui(self, default_name, count):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        box = QGroupBox(f"پالت فعلی: {count} رنگ")
        grid = QGridLayout(box)
        grid.setSpacing(10)
        grid.addWidget(QLabel("نام پالت:"), 0, 0)
        self.name_edit = QLineEdit(default_name)
        grid.addWidget(self.name_edit, 0, 1)
        layout.addWidget(box)

        hint = QLabel("نام تکراری خودکار شماره می‌گیرد. نقشه فعلی هیچ تغییری نمی‌کند.")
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
        return self.name_edit.text().strip() or "پالت"


class PaletteLibraryDialog(QDialog):
    """مرور کتابخانه پالت‌ها، اعمال روی طرح، تغییرنام و حذف."""

    MODE_MERGE = "merge"
    MODE_REPLACE = "replace"

    def __init__(self, lib_path: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("کتابخانه پالت‌ها")
        self.resize(460, 520)
        self.setLayoutDirection(Qt.RightToLeft)
        self.lib_path = lib_path
        self.init_ui()
        self.refresh_list()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(lambda *_: self.accept())
        layout.addWidget(self.list)

        mode_box = QGroupBox("نحوه اعمال روی طرح فعلی")
        mode_layout = QVBoxLayout(mode_box)
        self.radio_merge = QRadioButton("افزودن رنگ‌های تازه (نقشه عوض نمی‌شود)")
        self.radio_replace = QRadioButton("جایگزینی کامل پالت (رنگ کل نقشه عوض می‌شود)")
        self.radio_merge.setChecked(True)
        self.mode_group = QButtonGroup(self)
        self.mode_group.addButton(self.radio_merge)
        self.mode_group.addButton(self.radio_replace)
        mode_layout.addWidget(self.radio_merge)
        mode_layout.addWidget(self.radio_replace)
        layout.addWidget(mode_box)

        row = QHBoxLayout()
        self.btn_apply = QPushButton("🎨 اعمال روی طرح")
        self.btn_apply.setObjectName("PrimaryButton")
        self.btn_apply.clicked.connect(self.accept)
        self.btn_rename = QPushButton("✏️ تغییرنام")
        self.btn_rename.clicked.connect(self.rename_selected)
        self.btn_delete = QPushButton("🗑️ حذف")
        self.btn_delete.clicked.connect(self.delete_selected)
        row.addWidget(self.btn_apply)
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
        for entry in palette_library.list_palettes(self.lib_path):
            self.list.addItem(QListWidgetItem(f"{entry['name']} ({entry['count']} رنگ)"))
        if self.list.count() == 0:
            self.list.addItem("کتابخانه خالی است — اول پالت فعلی را ذخیره کنید.")

    def selected_name(self):
        item = self.list.currentItem()
        if not item:
            return None
        text = item.text()
        if " (" in text and text.endswith(" رنگ)"):
            return text.rsplit(" (", 1)[0]
        return None

    def selected_mode(self) -> str:
        return self.MODE_REPLACE if self.radio_replace.isChecked() else self.MODE_MERGE

    def rename_selected(self):
        name = self.selected_name()
        if not name:
            QMessageBox.warning(self, "انتخاب پالت", "اول یک پالت را از فهرست انتخاب کنید.")
            return
        new_name, ok = QInputDialog.getText(self, "تغییرنام پالت", "نام جدید:", text=name)
        if not ok:
            return
        try:
            palette_library.rename_palette(self.lib_path, name, new_name)
        except (KeyError, ValueError) as e:
            QMessageBox.warning(self, "خطا", str(e) or "تغییرنام ممکن نشد.")
            return
        self.refresh_list()

    def delete_selected(self):
        name = self.selected_name()
        if not name:
            QMessageBox.warning(self, "انتخاب پالت", "اول یک پالت را از فهرست انتخاب کنید.")
            return
        ask = QMessageBox.question(
            self, "حذف پالت", f"«{name}» برای همیشه از کتابخانه حذف شود؟",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if ask != QMessageBox.Yes:
            return
        palette_library.delete_palette(self.lib_path, name)
        self.refresh_list()