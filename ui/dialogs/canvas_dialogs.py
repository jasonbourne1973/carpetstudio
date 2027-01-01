"""
دیالوگ فاز ۱۰: تغییر ابعاد بوم (افزودن/بریدن از هر چهار طرف)
"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
    QSpinBox, QPushButton, QGroupBox
)
from PySide6.QtCore import Qt


class CanvasResizeDialog(QDialog):
    """تغییر ابعاد نقشه موجود؛ عدد مثبت یعنی افزودن گره، منفی یعنی بریدن."""

    def __init__(self, cur_w: int, cur_h: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle("تغییر ابعاد بوم")
        self.setMinimumWidth(380)
        self.setLayoutDirection(Qt.RightToLeft)
        self.cur_w = cur_w
        self.cur_h = cur_h
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        box = QGroupBox(f"ابعاد فعلی: {self.cur_w} × {self.cur_h} گره")
        grid = QGridLayout(box)
        grid.setSpacing(10)

        self.spins = {}
        for row, (key, label) in enumerate([
            ("left", "سمت چپ (ستون):"),
            ("right", "سمت راست (ستون):"),
            ("top", "سمت بالا (رج):"),
            ("bottom", "سمت پایین (رج):"),
        ]):
            grid.addWidget(QLabel(label), row, 0)
            sp = QSpinBox()
            sp.setRange(-max(self.cur_w, self.cur_h), 500)
            sp.setValue(0)
            sp.setSuffix(" گره")
            grid.addWidget(sp, row, 1)
            self.spins[key] = sp
            sp.valueChanged.connect(self.update_dims_label)

        layout.addWidget(box)

        self.lbl_new = QLabel()
        self.lbl_new.setStyleSheet("color: #58a6ff; font-weight: bold;")
        layout.addWidget(self.lbl_new)
        self.update_dims_label()

        hint = QLabel("عدد مثبت گره خالی اضافه می‌کند و عدد منفی می‌بُرد. اگر برش به طرح بخورد، اول تأیید گرفته می‌شود.")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #aaa; font-size: 11px;")
        layout.addWidget(hint)

        btn_layout = QHBoxLayout()
        self.btn_ok = QPushButton("اعمال تغییر ابعاد")
        self.btn_ok.setObjectName("PrimaryButton")
        self.btn_ok.clicked.connect(self.accept)
        self.btn_cancel = QPushButton("انصراف")
        self.btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(self.btn_ok)
        btn_layout.addWidget(self.btn_cancel)
        layout.addLayout(btn_layout)

    def get_deltas(self):
        return (
            self.spins["left"].value(),
            self.spins["top"].value(),
            self.spins["right"].value(),
            self.spins["bottom"].value(),
        )

    def new_dims(self):
        dl, dt, dr, db = self.get_deltas()
        return (self.cur_w + dl + dr, self.cur_h + dt + db)

    def update_dims_label(self):
        nw, nh = self.new_dims()
        ok = nw >= 1 and nh >= 1
        self.lbl_new.setText(f"ابعاد جدید: {nw} × {nh} گره" + ("" if ok else " ⚠️ نامعتبر (حداقل ۱)"))
        self.lbl_new.setStyleSheet(
            "color: #58a6ff; font-weight: bold;" if ok else "color: #f85149; font-weight: bold;")