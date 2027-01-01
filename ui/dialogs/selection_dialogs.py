"""
دیالوگ‌های محدوده انتخابی: تغییر اندازه محدوده و گزارش محدوده (فاز ۳)
"""
import numpy as np
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
    QSpinBox, QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QGroupBox
)
from PySide6.QtGui import QColor, QBrush
from PySide6.QtCore import Qt


class SelectionResizeDialog(QDialog):
    """تعیین ابعاد جدید برای محتوای محدوده انتخابی (مقیاس نزدیک‌ترین همسایه)."""

    def __init__(self, cur_w: int, cur_h: int, max_w: int, max_h: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle("تغییر اندازه محدوده انتخابی")
        self.setMinimumWidth(360)
        self.setLayoutDirection(Qt.RightToLeft)
        self.cur_w = max(1, cur_w)
        self.cur_h = max(1, cur_h)
        self.init_ui(max_w, max_h)

    def init_ui(self, max_w: int, max_h: int):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        box = QGroupBox(f"ابعاد فعلی: {self.cur_w} × {self.cur_h} گره")
        grid = QGridLayout(box)
        grid.setSpacing(10)

        grid.addWidget(QLabel("عرض جدید (ستون):"), 0, 0)
        self.spin_w = QSpinBox()
        self.spin_w.setRange(1, max(1, max_w))
        self.spin_w.setValue(self.cur_w)
        self.spin_w.setSuffix(" گره")
        grid.addWidget(self.spin_w, 0, 1)

        grid.addWidget(QLabel("ارتفاع جدید (رج):"), 1, 0)
        self.spin_h = QSpinBox()
        self.spin_h.setRange(1, max(1, max_h))
        self.spin_h.setValue(self.cur_h)
        self.spin_h.setSuffix(" رج")
        grid.addWidget(self.spin_h, 1, 1)

        layout.addWidget(box)

        hint = QLabel("محتوا با روش نزدیک‌ترین همسایه مقیاس می‌شود (بدون قاطی‌شدن رنگ‌ها) و روی مرکز محدوده فعلی قرار می‌گیرد.")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #aaa; font-size: 11px;")
        layout.addWidget(hint)

        btn_layout = QHBoxLayout()
        self.btn_ok = QPushButton("اعمال تغییر اندازه")
        self.btn_ok.setObjectName("PrimaryButton")
        self.btn_ok.clicked.connect(self.accept)
        self.btn_cancel = QPushButton("انصراف")
        self.btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(self.btn_ok)
        btn_layout.addWidget(self.btn_cancel)
        layout.addLayout(btn_layout)

    def get_size(self):
        return (self.spin_w.value(), self.spin_h.value())


class SelectionReportDialog(QDialog):
    """گزارش محدوده انتخابی: مختصات، ابعاد و تفکیک مصرف رنگ‌ها."""

    def __init__(self, model, rect, parent=None):
        super().__init__(parent)
        self.setWindowTitle("گزارش محدوده انتخابی")
        self.resize(520, 480)
        self.setLayoutDirection(Qt.RightToLeft)
        self.model = model
        self.rect = rect
        self.init_ui()

    def init_ui(self):
        sx, sy, ex, ey = self.rect
        w = ex - sx + 1
        h = ey - sy + 1
        sub = self.model.matrix[sy:ey + 1, sx:ex + 1]

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        info_box = QGroupBox("مشخصات محدوده")
        grid = QGridLayout(info_box)
        grid.setSpacing(8)
        grid.addWidget(QLabel("گوشه شروع (ستون، رج):"), 0, 0)
        grid.addWidget(QLabel(f"<b>{sx + 1} ، {sy + 1}</b>"), 0, 1)
        grid.addWidget(QLabel("گوشه پایان (ستون، رج):"), 1, 0)
        grid.addWidget(QLabel(f"<b>{ex + 1} ، {ey + 1}</b>"), 1, 1)
        grid.addWidget(QLabel("ابعاد محدوده:"), 2, 0)
        grid.addWidget(QLabel(f"<b>{w} × {h} گره ({w * h:,} گره)</b>"), 2, 1)
        layout.addWidget(info_box)

        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["کد", "رنگ", "نام رنگ", "تعداد گره", "درصد محدوده"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        layout.addWidget(self.table)

        unique, counts = np.unique(sub, return_counts=True)
        total = max(1, sub.size)
        row = 0
        for cid, cnt in sorted(zip(unique.tolist(), counts.tolist()), key=lambda t: -t[1]):
            p = self.model.get_color_by_id(int(cid))
            name = p["name"] if p else f"کد {cid}"
            rgb = p["rgb"] if p else (0, 0, 0)
            pct = (cnt / total) * 100.0
            self.table.insertRow(row)
            id_item = QTableWidgetItem(str(cid))
            id_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 0, id_item)
            swatch = QTableWidgetItem()
            swatch.setBackground(QBrush(QColor(*rgb)))
            self.table.setItem(row, 1, swatch)
            self.table.setItem(row, 2, QTableWidgetItem(name))
            cnt_item = QTableWidgetItem(f"{cnt:,}")
            cnt_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 3, cnt_item)
            pct_item = QTableWidgetItem(f"{pct:.1f}%")
            pct_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 4, pct_item)
            row += 1

        self.lbl_summary = QLabel(f"🧵 {len(unique)} رنگ در این محدوده به کار رفته است.")
        self.lbl_summary.setStyleSheet("font-weight: bold; color: #3fb950;")
        layout.addWidget(self.lbl_summary)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        self.btn_close = QPushButton("بستن")
        self.btn_close.clicked.connect(self.accept)
        btn_layout.addWidget(self.btn_close)
        layout.addLayout(btn_layout)