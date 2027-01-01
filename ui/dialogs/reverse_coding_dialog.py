"""
دیالوگ ورود نقشه کدبندی در برنامه / معکوس کدبندی (Reverse Coding Input Dialog)
"""
import os

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QTextEdit, QPushButton, QGroupBox, QMessageBox, QFileDialog
)
from PySide6.QtCore import Qt, Signal
import numpy as np
from core.export_engine import ExportEngine


class ReverseCodingDialog(QDialog):
    matrix_parsed = Signal(np.ndarray)

    def __init__(self, model_width: int = None, model_height: int = None,
                 current_width: int = None, current_height: int = None,
                 parent=None):
        """ابعاد نقشه را می‌پذیرد.

        هر دو نام پارامتر (model_* و current_*) پشتیبانی می‌شود تا
        فراخوان‌های قدیمی هم بدون خطا کار کنند.
        """
        super().__init__(parent)
        self.setWindowTitle("ورود نقشه کدبندی در برنامه (معکوس کدبندی)")
        self.resize(640, 540)
        self.setLayoutDirection(Qt.RightToLeft)

        w = model_width if model_width is not None else current_width
        h = model_height if model_height is not None else current_height
        if w is None or h is None:
            raise ValueError("ابعاد نقشه برای دیالوگ کدبندی معکوس مشخص نشده است.")

        self.carpet_w = int(w)
        self.carpet_h = int(h)

        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        help_box = QGroupBox("راهنمای ساختار متن کدبندی")
        h_layout = QVBoxLayout(help_box)
        lbl_help = QLabel(
            "<b>هر دو ساختار زیر پشتیبانی می‌شود:</b><br><br>"
            "<b>۱) ساختار ستاره و اسلش:</b><br>"
            "• <code>*</code> شماره رج &nbsp;|&nbsp; <code>/</code> کد رنگ &nbsp;|&nbsp; "
            "<code>-</code> بازه گره<br>"
            "<code>* 1 / 1 1-20 35 / 2 21-34</code><br><br>"
            "<b>۲) ساختار پرانتزی (خروجی خود برنامه):</b><br>"
            "<code>رج 1: (1: 1-20, 35) (2: 21-34)</code><br><br>"
            f"<b>ابعاد نقشه فعلی:</b> {self.carpet_w} گره × {self.carpet_h} رج"
        )
        lbl_help.setWordWrap(True)
        lbl_help.setStyleSheet("color: #4da6ff; font-family: Tahoma; font-size: 12px;")
        h_layout.addWidget(lbl_help)
        layout.addWidget(help_box)

        row = QHBoxLayout()
        row.addWidget(QLabel("متن نقشه کدبندی را وارد کنید:"))
        row.addStretch()
        self.btn_load_txt = QPushButton("📂 بارگذاری از فایل متنی...")
        self.btn_load_txt.clicked.connect(self.load_from_file)
        row.addWidget(self.btn_load_txt)
        layout.addLayout(row)

        self.txt_coding = QTextEdit()
        self.txt_coding.setPlaceholderText(
            "* 1 / 1 1-50 / 2 51-100\n* 2 / 1 1-30 / 2 31-100"
        )
        self.txt_coding.setStyleSheet("font-family: Consolas, monospace; font-size: 13px;")
        layout.addWidget(self.txt_coding)

        self.lbl_status = QLabel("")
        self.lbl_status.setWordWrap(True)
        self.lbl_status.setStyleSheet("color: #f0883e; font-size: 11px;")
        layout.addWidget(self.lbl_status)

        btn_layout = QHBoxLayout()
        self.btn_apply = QPushButton("⚡ تبدیل به نقشه فرش و بازسازی تصویر")
        self.btn_apply.setObjectName("PrimaryButton")
        self.btn_apply.clicked.connect(self.parse_and_apply)

        self.btn_cancel = QPushButton("انصراف")
        self.btn_cancel.clicked.connect(self.reject)

        btn_layout.addWidget(self.btn_apply)
        btn_layout.addWidget(self.btn_cancel)
        layout.addLayout(btn_layout)

    def load_from_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "انتخاب فایل متن کدبندی", "", "فایل متنی (*.txt);;همه فایل‌ها (*.*)"
        )
        if not path:
            return
        for enc in ("utf-8", "utf-8-sig", "cp1256"):
            try:
                with open(path, encoding=enc) as f:
                    self.txt_coding.setPlainText(f.read())
                self.lbl_status.setText(f"فایل خوانده شد: {os.path.basename(path)}")
                return
            except (UnicodeDecodeError, OSError):
                continue
        QMessageBox.critical(self, "خطا", "امکان خواندن این فایل متنی وجود ندارد.")

    def parse_and_apply(self):
        raw_text = self.txt_coding.toPlainText().strip()
        if not raw_text:
            QMessageBox.warning(self, "خطا", "متن کدبندی نمی‌تواند خالی باشد.")
            return

        try:
            parsed_mat = ExportEngine.parse_reverse_coding(
                raw_text, self.carpet_w, self.carpet_h
            )
        except ValueError as e:
            QMessageBox.critical(self, "خطا در پردازش", str(e))
            return
        except Exception as e:
            QMessageBox.critical(self, "خطا در پردازش",
                                 f"خطای غیرمنتظره در خواندن فرمت کدبندی:\n{e}")
            return

        self.matrix_parsed.emit(parsed_mat)
        self.accept()
