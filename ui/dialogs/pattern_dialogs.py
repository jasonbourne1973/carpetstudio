"""
دیالوگ‌های فاز ۶: تکرار موتیف و قاب حاشیه
"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
    QSpinBox, QPushButton, QGroupBox, QCheckBox
)
from PySide6.QtCore import Qt


class RepeatMotifDialog(QDialog):
    """تکرار موتیف حافظه (کلیپ‌برد) در سطرها و ستون‌ها با فاصله دلخواه."""

    def __init__(self, buf_w: int, buf_h: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle("تکرار موتیف")
        self.setMinimumWidth(360)
        self.setLayoutDirection(Qt.RightToLeft)
        self.init_ui(buf_w, buf_h)

    def init_ui(self, buf_w, buf_h):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        box = QGroupBox(f"اندازه موتیف: {buf_w} × {buf_h} گره")
        grid = QGridLayout(box)
        grid.setSpacing(10)

        grid.addWidget(QLabel("تعداد ستون‌ها:"), 0, 0)
        self.spin_cols = QSpinBox()
        self.spin_cols.setRange(1, 50)
        self.spin_cols.setValue(2)
        self.spin_cols.setSuffix(" عدد")
        grid.addWidget(self.spin_cols, 0, 1)

        grid.addWidget(QLabel("تعداد سطرها:"), 1, 0)
        self.spin_rows = QSpinBox()
        self.spin_rows.setRange(1, 50)
        self.spin_rows.setValue(2)
        self.spin_rows.setSuffix(" عدد")
        grid.addWidget(self.spin_rows, 1, 1)

        grid.addWidget(QLabel("فاصله بین موتیف‌ها:"), 2, 0)
        self.spin_gap = QSpinBox()
        self.spin_gap.setRange(0, 50)
        self.spin_gap.setValue(0)
        self.spin_gap.setSuffix(" گره")
        grid.addWidget(self.spin_gap, 2, 1)

        layout.addWidget(box)

        hint = QLabel("کاشی‌کاری از گوشه محدوده انتخابی شروع می‌شود (اگر انتخابی نباشد: وسط بوم) و لبه‌های بیرون‌زده برش می‌خورند.")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #aaa; font-size: 11px;")
        layout.addWidget(hint)

        btn_layout = QHBoxLayout()
        self.btn_ok = QPushButton("اعمال تکرار")
        self.btn_ok.setObjectName("PrimaryButton")
        self.btn_ok.clicked.connect(self.accept)
        self.btn_cancel = QPushButton("انصراف")
        self.btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(self.btn_ok)
        btn_layout.addWidget(self.btn_cancel)
        layout.addLayout(btn_layout)

    def get_values(self):
        return (self.spin_rows.value(), self.spin_cols.value(), self.spin_gap.value())


class BorderFrameDialog(QDialog):
    """کشیدن قاب حاشیه با ضخامت و اضلاع دلخواه، با رنگ فعال قلم."""

    def __init__(self, max_thick: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle("قاب حاشیه")
        self.setMinimumWidth(340)
        self.setLayoutDirection(Qt.RightToLeft)
        self.init_ui(max_thick)

    def init_ui(self, max_thick):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        box = QGroupBox("مشخصات قاب")
        grid = QGridLayout(box)
        grid.setSpacing(10)

        grid.addWidget(QLabel("ضخامت نوار:"), 0, 0)
        self.spin_thick = QSpinBox()
        self.spin_thick.setRange(1, max(1, max_thick))
        self.spin_thick.setValue(min(5, max(1, max_thick)))
        self.spin_thick.setSuffix(" گره")
        grid.addWidget(self.spin_thick, 0, 1)

        layout.addWidget(box)

        sides_box = QGroupBox("اضلاع")
        sides_layout = QVBoxLayout(sides_box)
        self.chk_top = QCheckBox("نوار بالا")
        self.chk_bottom = QCheckBox("نوار پایین")
        self.chk_left = QCheckBox("نوار چپ")
        self.chk_right = QCheckBox("نوار راست")
        for chk in (self.chk_top, self.chk_bottom, self.chk_left, self.chk_right):
            chk.setChecked(True)
            sides_layout.addWidget(chk)
        layout.addWidget(sides_box)

        btn_layout = QHBoxLayout()
        self.btn_ok = QPushButton("کشیدن قاب")
        self.btn_ok.setObjectName("PrimaryButton")
        self.btn_ok.clicked.connect(self.accept)
        self.btn_cancel = QPushButton("انصراف")
        self.btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(self.btn_ok)
        btn_layout.addWidget(self.btn_cancel)
        layout.addLayout(btn_layout)

    def get_values(self):
        return (
            self.spin_thick.value(),
            self.chk_top.isChecked(),
            self.chk_bottom.isChecked(),
            self.chk_left.isChecked(),
            self.chk_right.isChecked(),
        )