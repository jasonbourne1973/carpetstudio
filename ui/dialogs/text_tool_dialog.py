"""
دیالوگ و موتور درج متن و کتیبه روی فرش (Text Tool Dialog & Rasterizer)
"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
    QLineEdit, QFontComboBox, QSpinBox, QCheckBox, QPushButton
)
from PySide6.QtGui import QFont, QPainter, QImage, QColor
from PySide6.QtCore import Qt, Signal
import numpy as np

class TextToolDialog(QDialog):
    text_rendered = Signal(np.ndarray, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("درج متن و کتیبه روی فرش")
        self.setMinimumWidth(400)
        self.setLayoutDirection(Qt.RightToLeft)

        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        grid = QGridLayout()
        grid.setSpacing(10)

        grid.addWidget(QLabel("متن یا کتیبه:"), 0, 0)
        self.edit_text = QLineEdit("فرش تبریز - ۱۴۰۵")
        grid.addWidget(self.edit_text, 0, 1)

        grid.addWidget(QLabel("نوع قلم (فونت):"), 1, 0)
        self.font_combo = QFontComboBox()
        grid.addWidget(self.font_combo, 1, 1)

        grid.addWidget(QLabel("ارتفاع متن (گره):"), 2, 0)
        self.spin_size = QSpinBox()
        self.spin_size.setRange(8, 200)
        self.spin_size.setValue(24)
        self.spin_size.setSuffix(" گره")
        grid.addWidget(self.spin_size, 2, 1)

        self.chk_bold = QCheckBox("قلم ضخیم (Bold)")
        self.chk_bold.setChecked(True)
        grid.addWidget(self.chk_bold, 3, 1)

        layout.addLayout(grid)

        btn_layout = QHBoxLayout()
        self.btn_insert = QPushButton("درج روی نقشه فرش")
        self.btn_insert.setObjectName("PrimaryButton")
        self.btn_insert.clicked.connect(self.rasterize_text)

        self.btn_cancel = QPushButton("انصراف")
        self.btn_cancel.clicked.connect(self.reject)

        btn_layout.addWidget(self.btn_insert)
        btn_layout.addWidget(self.btn_cancel)
        layout.addLayout(btn_layout)

    def rasterize_text(self):
        text = self.edit_text.text().strip()
        if not text:
            return

        font_size = self.spin_size.value()
        font = self.font_combo.currentFont()
        font.setPixelSize(font_size)
        font.setBold(self.chk_bold.isChecked())

        img_temp = QImage(1, 1, QImage.Format_ARGB32)
        p_temp = QPainter(img_temp)
        p_temp.setFont(font)
        metrics = p_temp.fontMetrics()
        text_rect = metrics.boundingRect(text)
        p_temp.end()

        w = max(10, text_rect.width() + 10)
        h = max(10, text_rect.height() + 10)

        img = QImage(w, h, QImage.Format_ARGB32)
        img.fill(Qt.transparent)

        painter = QPainter(img)
        painter.setFont(font)
        painter.setPen(QColor(0, 0, 0))
        painter.drawText(img.rect(), Qt.AlignCenter, text)
        painter.end()

        # در نسخه‌های جدید PySide6، img.bits() یک memoryview برمی‌گرداند
        # که متد setsize ندارد. کد قبلی همین‌جا خطا می‌داد و به همین دلیل
        # متن هرگز درج نمی‌شد.
        ptr = img.bits()
        try:
            ptr.setsize(img.sizeInBytes())       # نسخه‌های قدیمی
        except AttributeError:
            pass                                  # نسخه‌های جدید لازم ندارند
        # bytesPerLine ممکن است بزرگ‌تر از w*4 باشد (padding)
        bpl = img.bytesPerLine()
        arr = np.frombuffer(ptr, np.uint8).reshape((h, bpl))[:, :w * 4]
        arr = arr.reshape((h, w, 4))
        alpha_mask = arr[:, :, 3] > 120

        self.text_rendered.emit(alpha_mask, text)
        self.accept()