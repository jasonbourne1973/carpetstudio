# -*- coding: utf-8 -*-
"""پنجره «لایه جدید» — پرسیدن نام و محدوده کاری لایه.

نکته فنی مهم:
همه لایه‌ها در این برنامه باید هم‌اندازه بوم باشند، وگرنه ترکیب
لایه‌ها (composite) و ذخیره پروژه به هم می‌ریزد. پس «چند در چند
بودن لایه» به این معنا نیست که ماتریس لایه کوچک‌تر شود.

در عوض، «محدوده کاری» تعیین می‌شود: لایه هم‌اندازه بوم ساخته می‌شود
ولی فقط داخل مستطیلی که شما تعیین می‌کنید قابل نقاشی است. بیرون آن
قفل می‌ماند. این همان چیزی است که کاربر عملاً می‌خواهد و ضمناً
ساختار برنامه را هم نمی‌شکند.
"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QLineEdit,
    QSpinBox, QPushButton, QRadioButton, QButtonGroup, QGroupBox
)
from PySide6.QtCore import Qt


class NewLayerDialog(QDialog):
    def __init__(self, canvas_w: int, canvas_h: int, suggested_name: str,
                 has_selection: bool = False, parent=None):
        super().__init__(parent)
        self.setWindowTitle("لایه جدید")
        self.setLayoutDirection(Qt.RightToLeft)
        self.setMinimumWidth(430)

        self.canvas_w = int(canvas_w)
        self.canvas_h = int(canvas_h)
        self.has_selection = bool(has_selection)

        lay = QVBoxLayout(self)

        row = QHBoxLayout()
        row.addWidget(QLabel("نام لایه:"))
        self.ed_name = QLineEdit(suggested_name)
        row.addWidget(self.ed_name)
        lay.addLayout(row)

        box = QGroupBox("محدوده کاری لایه")
        bl = QVBoxLayout(box)

        self.rb_full = QRadioButton(
            f"کل نقشه ({self.canvas_w} × {self.canvas_h} گره)")
        self.rb_sel = QRadioButton("به‌اندازه محدوده انتخاب‌شده")
        self.rb_custom = QRadioButton("اندازه دلخواه:")
        self.rb_full.setChecked(True)
        grp = QButtonGroup(self)
        for rb in (self.rb_full, self.rb_sel, self.rb_custom):
            grp.addButton(rb)
        if not self.has_selection:
            self.rb_sel.setEnabled(False)
            self.rb_sel.setToolTip("در حال حاضر محدوده‌ای انتخاب نشده است.")
        bl.addWidget(self.rb_full)
        bl.addWidget(self.rb_sel)
        bl.addWidget(self.rb_custom)

        g = QGridLayout()
        g.addWidget(QLabel("عرض (گره):"), 0, 0)
        self.sp_w = QSpinBox()
        self.sp_w.setRange(1, self.canvas_w)
        self.sp_w.setValue(self.canvas_w)
        g.addWidget(self.sp_w, 0, 1)
        g.addWidget(QLabel("ارتفاع (رج):"), 0, 2)
        self.sp_h = QSpinBox()
        self.sp_h.setRange(1, self.canvas_h)
        self.sp_h.setValue(self.canvas_h)
        g.addWidget(self.sp_h, 0, 3)
        g.addWidget(QLabel("فاصله از چپ:"), 1, 0)
        self.sp_x = QSpinBox()
        self.sp_x.setRange(0, max(0, self.canvas_w - 1))
        g.addWidget(self.sp_x, 1, 1)
        g.addWidget(QLabel("فاصله از بالا:"), 1, 2)
        self.sp_y = QSpinBox()
        self.sp_y.setRange(0, max(0, self.canvas_h - 1))
        g.addWidget(self.sp_y, 1, 3)
        bl.addLayout(g)
        lay.addWidget(box)

        self.lbl_note = QLabel()
        self.lbl_note.setWordWrap(True)
        self.lbl_note.setStyleSheet("color:#9aa0a6;")
        lay.addWidget(self.lbl_note)

        self.rb_custom.toggled.connect(self._sync)
        self.rb_full.toggled.connect(self._sync)
        for s in (self.sp_w, self.sp_h, self.sp_x, self.sp_y):
            s.valueChanged.connect(self._sync)

        btns = QHBoxLayout()
        ok = QPushButton("ساخت لایه")
        ok.setObjectName("PrimaryButton")
        ok.clicked.connect(self.accept)
        no = QPushButton("انصراف")
        no.clicked.connect(self.reject)
        btns.addWidget(ok)
        btns.addWidget(no)
        lay.addLayout(btns)

        self._sync()

    # ------------------------------------------------------------------
    def _sync(self):
        custom = self.rb_custom.isChecked()
        for s in (self.sp_w, self.sp_h, self.sp_x, self.sp_y):
            s.setEnabled(custom)
        # جلوگیری از بیرون زدن محدوده از بوم
        if custom:
            self.sp_x.setMaximum(max(0, self.canvas_w - self.sp_w.value()))
            self.sp_y.setMaximum(max(0, self.canvas_h - self.sp_h.value()))
        if self.rb_full.isChecked():
            self.lbl_note.setText(
                "لایه روی کل نقشه قابل نقاشی است.")
        elif self.rb_sel.isChecked():
            self.lbl_note.setText(
                "لایه هم‌اندازه بوم ساخته می‌شود ولی فقط داخل محدوده "
                "انتخاب‌شده قابل نقاشی است.")
        else:
            self.lbl_note.setText(
                f"لایه هم‌اندازه بوم ({self.canvas_w}×{self.canvas_h}) ساخته "
                f"می‌شود، ولی فقط مستطیل "
                f"{self.sp_w.value()}×{self.sp_h.value()} از نقطه "
                f"({self.sp_x.value()}, {self.sp_y.value()}) قابل نقاشی است. "
                "بقیه لایه قفل می‌ماند.")

    # ------------------------------------------------------------------
    def result_data(self) -> dict:
        name = self.ed_name.text().strip() or "لایه"
        if self.rb_full.isChecked():
            return {"name": name, "mode": "full", "box": None}
        if self.rb_sel.isChecked():
            return {"name": name, "mode": "selection", "box": None}
        return {
            "name": name,
            "mode": "custom",
            "box": (self.sp_x.value(), self.sp_y.value(),
                    self.sp_x.value() + self.sp_w.value() - 1,
                    self.sp_y.value() + self.sp_h.value() - 1),
        }
