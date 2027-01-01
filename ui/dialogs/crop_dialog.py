# -*- coding: utf-8 -*-
"""پنجره «برش نقشه» با پیش‌نمایش زنده."""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QSpinBox,
    QPushButton, QRadioButton, QButtonGroup, QGroupBox, QDoubleSpinBox
)
from PySide6.QtGui import QImage, QPixmap, QPainter, QPen, QColor
from PySide6.QtCore import Qt

import numpy as np

from core import crop_tools as CT


class CropDialog(QDialog):
    def __init__(self, model, selection_mask=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("برش نقشه")
        self.setLayoutDirection(Qt.RightToLeft)
        self.setMinimumWidth(560)

        self.model = model
        self.selection = selection_mask
        mat = getattr(model, "composite_matrix", None)
        if mat is None:
            mat = model.matrix
        if callable(mat):
            mat = mat()
        self.matrix = np.asarray(mat)
        self.h, self.w = self.matrix.shape

        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(
            f"ابعاد فعلی نقشه: <b>{self.w} × {self.h}</b> گره"))

        box = QGroupBox("روش برش")
        bl = QVBoxLayout(box)
        self.rb_sel = QRadioButton("برش به محدوده انتخاب‌شده")
        self.rb_auto = QRadioButton(
            "برش هوشمند — حذف خودکار حاشیه خالی (گره‌های بدون رنگ)")
        self.rb_uni = QRadioButton(
            "برش هوشمند — حذف حاشیه یک‌رنگ (بر اساس رنگ گوشه نقشه)")
        self.rb_man = QRadioButton("تعیین دستی")
        has_sel = self.selection is not None and np.any(self.selection)
        self.rb_sel.setEnabled(has_sel)
        if not has_sel:
            self.rb_sel.setToolTip("محدوده‌ای انتخاب نشده است.")
        (self.rb_sel if has_sel else self.rb_auto).setChecked(True)
        g = QButtonGroup(self)
        for rb in (self.rb_sel, self.rb_auto, self.rb_uni, self.rb_man):
            g.addButton(rb)
            bl.addWidget(rb)
            rb.toggled.connect(self._refresh)

        tol = QHBoxLayout()
        tol.addWidget(QLabel("چشم‌پوشی از گره‌های پرت:"))
        self.sp_tol = QDoubleSpinBox()
        self.sp_tol.setRange(0.0, 20.0)
        self.sp_tol.setSuffix(" ٪")
        self.sp_tol.setValue(0.0)
        self.sp_tol.setToolTip(
            "اگر نقشه چند گره پرت در حاشیه دارد، این عدد را کمی بالا ببرید.")
        self.sp_tol.valueChanged.connect(self._refresh)
        tol.addWidget(self.sp_tol)
        tol.addStretch()
        bl.addLayout(tol)
        lay.addWidget(box)

        gb = QGroupBox("محدوده برش (گره)")
        gg = QGridLayout(gb)
        self.sp = {}
        for i, (k, t) in enumerate((("x0", "از ستون"), ("y0", "از رج"),
                                    ("x1", "تا ستون"), ("y1", "تا رج"))):
            gg.addWidget(QLabel(t + ":"), i // 2, (i % 2) * 2)
            s = QSpinBox()
            s.setRange(0, max(self.w, self.h))
            s.valueChanged.connect(self._manual_changed)
            gg.addWidget(s, i // 2, (i % 2) * 2 + 1)
            self.sp[k] = s
        lay.addWidget(gb)

        self.lbl_prev = QLabel()
        self.lbl_prev.setAlignment(Qt.AlignCenter)
        self.lbl_prev.setMinimumSize(420, 260)
        self.lbl_prev.setStyleSheet("border:1px solid #555; background:#1e1e1e;")
        lay.addWidget(self.lbl_prev)

        self.lbl_stats = QLabel()
        self.lbl_stats.setWordWrap(True)
        self.lbl_stats.setTextFormat(Qt.RichText)
        lay.addWidget(self.lbl_stats)

        btns = QHBoxLayout()
        self.btn_ok = QPushButton("اعمال برش")
        self.btn_ok.setObjectName("PrimaryButton")
        self.btn_ok.clicked.connect(self.accept)
        no = QPushButton("انصراف")
        no.clicked.connect(self.reject)
        btns.addWidget(self.btn_ok)
        btns.addWidget(no)
        lay.addLayout(btns)

        self._updating = False
        self._refresh()

    # ------------------------------------------------------------------
    def _compute_box(self):
        tol = self.sp_tol.value() / 100.0
        if self.rb_sel.isChecked():
            b = CT.selection_bounds(self.selection)
            return b or (0, 0, self.w - 1, self.h - 1)
        if self.rb_auto.isChecked():
            return CT.auto_crop_bounds(self.matrix, 0, tol)
        if self.rb_uni.isChecked():
            return CT.uniform_border_bounds(self.matrix)
        return (self.sp["x0"].value(), self.sp["y0"].value(),
                self.sp["x1"].value(), self.sp["y1"].value())

    def _manual_changed(self):
        if self._updating:
            return
        if not self.rb_man.isChecked():
            self.rb_man.setChecked(True)
        self._refresh()

    # ------------------------------------------------------------------
    def _refresh(self):
        box = self._compute_box()
        x0, y0, x1, y1 = box
        x0 = max(0, min(x0, self.w - 1))
        y0 = max(0, min(y0, self.h - 1))
        x1 = max(x0, min(x1, self.w - 1))
        y1 = max(y0, min(y1, self.h - 1))
        self.box = (x0, y0, x1, y1)

        self._updating = True
        for k, v in zip(("x0", "y0", "x1", "y1"), self.box):
            self.sp[k].setValue(v)
        self._updating = False

        nw, nh = x1 - x0 + 1, y1 - y0 + 1
        lost = CT.knots_lost(self.matrix, self.box, 0)

        # پیش‌نمایش با کادر قرمز
        n = max((p["id"] for p in self.model.palette), default=0) + 1
        lut = np.zeros((max(n, 1), 3), dtype=np.uint8)
        for p in self.model.palette:
            lut[p["id"]] = p["rgb"]
        rgb = lut[np.clip(self.matrix, 0, len(lut) - 1)]
        arr = np.ascontiguousarray(rgb.astype(np.uint8))
        img = QImage(arr.data, self.w, self.h, self.w * 3,
                     QImage.Format_RGB888).copy()
        pm = QPixmap.fromImage(img).scaled(
            420, 260, Qt.KeepAspectRatio, Qt.FastTransformation)
        sx = pm.width() / float(self.w)
        sy = pm.height() / float(self.h)
        pt = QPainter(pm)
        pen = QPen(QColor(255, 60, 60))
        pen.setWidth(2)
        pt.setPen(pen)
        pt.drawRect(int(x0 * sx), int(y0 * sy),
                    max(1, int(nw * sx)) - 1, max(1, int(nh * sy)) - 1)
        pt.end()
        self.lbl_prev.setPixmap(pm)

        warn = ""
        if lost > 0:
            warn = (f"<br><span style='color:#d29922'>⚠ با این برش "
                    f"<b>{lost:,}</b> گره رنگی حذف می‌شود.</span>")
        if nw < 1 or nh < 1:
            warn += ("<br><span style='color:#f85149'>محدوده نامعتبر است."
                     "</span>")
        self.btn_ok.setEnabled(nw >= 1 and nh >= 1 and
                               (nw != self.w or nh != self.h))
        if nw == self.w and nh == self.h:
            warn += "<br>این برش هیچ تغییری ایجاد نمی‌کند."
        self.lbl_stats.setText(
            f"<div dir='rtl'>ابعاد بعد از برش: <b>{nw} × {nh}</b> گره "
            f"(از {self.w} × {self.h}){warn}</div>")

    def result_box(self):
        return self.box
