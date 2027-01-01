"""
دیالوگ رفع جزایر رنگی و لکه‌گیری تک‌گره‌ها (Speckle & Color Island Removal Dialog)
"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QSpinBox, QPushButton, QGroupBox
)
from PySide6.QtCore import Qt, Signal

class SpeckleDialog(QDialog):
    apply_speckle_removal = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("رفع جزایر رنگی و لکه‌گیری نقشه فرش")
        self.setMinimumWidth(380)
        self.setLayoutDirection(Qt.RightToLeft)

        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(14)

        box = QGroupBox("تنظیم فیلتر پاکسازی لکه‌های سرگردان")
        b_layout = QVBoxLayout(box)
        b_layout.setSpacing(10)

        lbl_desc = QLabel(
            "این ابزار گره‌های منفرد و تک‌افتاده که بافت آن‌ها دشوار است را شناسایی کرده "
            "و با رنگ غالب بافت اطراف جایگزین می‌کند."
        )
        lbl_desc.setWordWrap(True)
        lbl_desc.setStyleSheet("color: #bbb; line-height: 1.4;")
        b_layout.addWidget(lbl_desc)

        row = QHBoxLayout()
        row.addWidget(QLabel("حداکثر اندازه جزیره رنگی:"))
        self.spin_size = QSpinBox()
        self.spin_size.setRange(1, 10)
        self.spin_size.setValue(2)
        self.spin_size.setSuffix(" گره")
        row.addWidget(self.spin_size)
        b_layout.addLayout(row)

        layout.addWidget(box)

        btn_layout = QHBoxLayout()
        self.btn_apply = QPushButton("🧹 پاکسازی و اصلاح نقشه")
        self.btn_apply.setObjectName("PrimaryButton")
        self.btn_apply.clicked.connect(self.on_apply)

        self.btn_cancel = QPushButton("انصراف")
        self.btn_cancel.clicked.connect(self.reject)

        btn_layout.addWidget(self.btn_apply)
        btn_layout.addWidget(self.btn_cancel)
        layout.addLayout(btn_layout)

    def on_apply(self):
        self.apply_speckle_removal.emit(self.spin_size.value())
        self.accept()