"""
دیالوگ ایجاد طرح جدید فرش (New Carpet Project Dialog)
"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
    QLineEdit, QSpinBox, QPushButton, QGroupBox
)
from PySide6.QtCore import Qt, Signal
from core.carpet_model import CarpetModel

class NewCarpetDialog(QDialog):
    project_created = Signal(CarpetModel)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("ایجاد پرونده جدید فرش")
        self.setMinimumWidth(440)
        self.setLayoutDirection(Qt.RightToLeft)
        
        self.init_ui()
        self.update_calculations()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(14)

        info_group = QGroupBox("مشخصات کلی طرح")
        info_layout = QGridLayout(info_group)
        info_layout.setSpacing(10)

        info_layout.addWidget(QLabel("نام طرح فرش:"), 0, 0)
        self.name_edit = QLineEdit("طرح اسلیمی ترنج")
        info_layout.addWidget(self.name_edit, 0, 1)

        layout.addWidget(info_group)

        dim_group = QGroupBox("ابعاد به گره و رجشمار")
        dim_layout = QGridLayout(dim_group)
        dim_layout.setSpacing(10)

        dim_layout.addWidget(QLabel("تعداد گره عرضی (ستون):"), 0, 0)
        self.width_spin = QSpinBox()
        self.width_spin.setRange(10, 20000)
        self.width_spin.setValue(350)
        self.width_spin.setSuffix(" گره")
        self.width_spin.valueChanged.connect(self.update_calculations)
        dim_layout.addWidget(self.width_spin, 0, 1)

        dim_layout.addWidget(QLabel("تعداد رج طولی (ارتفاع):"), 1, 0)
        self.height_spin = QSpinBox()
        self.height_spin.setRange(10, 30000)
        self.height_spin.setValue(500)
        self.height_spin.setSuffix(" رج")
        self.height_spin.valueChanged.connect(self.update_calculations)
        dim_layout.addWidget(self.height_spin, 1, 1)

        dim_layout.addWidget(QLabel("رجشمار (تراکم در ۷ سانتی‌متر):"), 2, 0)
        self.rajshmar_spin = QSpinBox()
        self.rajshmar_spin.setRange(10, 150)
        self.rajshmar_spin.setValue(50)
        self.rajshmar_spin.valueChanged.connect(self.update_calculations)
        dim_layout.addWidget(self.rajshmar_spin, 2, 1)

        layout.addWidget(dim_group)

        calc_group = QGroupBox("محاسبات هوشمند ابعاد و مقاط")
        calc_layout = QGridLayout(calc_group)
        calc_layout.setSpacing(8)

        calc_layout.addWidget(QLabel("ابعاد تقریبی فرش:"), 0, 0)
        self.lbl_dim_cm = QLabel("—")
        self.lbl_dim_cm.setStyleSheet("font-weight: bold; color: #58a6ff;")
        calc_layout.addWidget(self.lbl_dim_cm, 0, 1)

        calc_layout.addWidget(QLabel("کل تعداد گره‌ها:"), 1, 0)
        self.lbl_total_knots = QLabel("—")
        self.lbl_total_knots.setStyleSheet("font-weight: bold; color: #3fb950;")
        calc_layout.addWidget(self.lbl_total_knots, 1, 1)

        calc_layout.addWidget(QLabel("تعداد مقاط (هر ۱۲۰۰۰ گره):"), 2, 0)
        self.lbl_maghat = QLabel("—")
        self.lbl_maghat.setStyleSheet("font-weight: bold; color: #d29922;")
        calc_layout.addWidget(self.lbl_maghat, 2, 1)

        layout.addWidget(calc_group)

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)

        self.btn_create = QPushButton("ایجاد طرح جدید")
        self.btn_create.setObjectName("PrimaryButton")
        self.btn_create.clicked.connect(self.accept_dialog)

        self.btn_cancel = QPushButton("انصراف")
        self.btn_cancel.clicked.connect(self.reject)

        btn_layout.addWidget(self.btn_create)
        btn_layout.addWidget(self.btn_cancel)
        layout.addLayout(btn_layout)

    def update_calculations(self):
        w = self.width_spin.value()
        h = self.height_spin.value()
        raj = self.rajshmar_spin.value()

        w_cm = round((w / raj) * 7.0, 1)
        h_cm = round((h / raj) * 7.0, 1)
        self.lbl_dim_cm.setText(f"{w_cm} × {h_cm} سانتی‌متر")

        total = w * h
        self.lbl_total_knots.setText(f"{total:,} گره")

        maghat = round(total / 12000.0, 2)
        self.lbl_maghat.setText(f"{maghat:,} مقاط")

    def accept_dialog(self):
        model = CarpetModel(
            width=self.width_spin.value(),
            height=self.height_spin.value(),
            rajshmar=self.rajshmar_spin.value()
        )
        model.name = self.name_edit.text().strip() or "طرح جدید"
        self.project_created.emit(model)
        self.accept()