# -*- coding: utf-8 -*-
"""پنجره «تبدیل به پالت مرجع ۲۵۶ رنگ» — با پیش‌نمایش زنده.

کاربر می‌تواند:
  * نقشه فعلی یا یک عکس را به رنگ‌های پالت مرجع تبدیل کند
  * تعداد رنگ نهایی را کم یا زیاد کند (مثلاً ۲۵۶ -> ۶۰ -> ۵۰)
  * قبل از اعمال، نتیجه و کیفیت تبدیل را ببیند
"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QSpinBox,
    QSlider, QGroupBox, QRadioButton, QButtonGroup, QFileDialog,
    QMessageBox, QCheckBox, QProgressDialog
)
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtCore import Qt

import numpy as np

from core import master_palette as MP


class MasterPaletteDialog(QDialog):
    def __init__(self, model, parent=None):
        super().__init__(parent)
        self.setWindowTitle("تبدیل به پالت مرجع ۲۵۶ رنگ")
        self.setLayoutDirection(Qt.RightToLeft)
        self.setMinimumWidth(700)

        self.model = model
        self.master = MP.load_master_palette()
        self.source_rgb = None       # تصویر منبع به شکل RGB
        self.base_idx = None         # اندیس رنگ‌های پالت مرجع
        self.result_idx = None
        self.result_codes = None

        self._build()
        self._load_from_model()

    # ------------------------------------------------------------------
    def _build(self):
        lay = QVBoxLayout(self)

        lay.addWidget(QLabel(
            "<b>پالت مرجع ۲۵۶ رنگ</b> شامل ۳۲ رنگ رنگرزی سنتی ایرانی، "
            "۱۶ خاکستری استاندارد و ۲۰۸ رنگ پوششی است.<br>"
            "تبدیل در فضای رنگی CIELAB انجام می‌شود؛ یعنی هر رنگ به "
            "نزدیک‌ترین رنگ <i>از دید چشم انسان</i> نگاشت می‌شود."))

        # منبع
        box_src = QGroupBox("منبع")
        sl = QHBoxLayout(box_src)
        self.rb_map = QRadioButton("نقشه فعلی")
        self.rb_img = QRadioButton("یک عکس از روی کامپیوتر")
        self.rb_map.setChecked(True)
        g = QButtonGroup(self)
        g.addButton(self.rb_map)
        g.addButton(self.rb_img)
        self.btn_pick = QPushButton("انتخاب عکس...")
        self.btn_pick.clicked.connect(self._pick_image)
        self.rb_map.toggled.connect(self._source_changed)
        sl.addWidget(self.rb_map)
        sl.addWidget(self.rb_img)
        sl.addWidget(self.btn_pick)
        sl.addStretch()
        lay.addWidget(box_src)

        # تعداد رنگ
        box_n = QGroupBox("تعداد رنگ نهایی")
        nl = QHBoxLayout(box_n)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(4, 256)
        self.slider.setValue(60)
        self.spin = QSpinBox()
        self.spin.setRange(4, 256)
        self.spin.setValue(60)
        self.slider.valueChanged.connect(self.spin.setValue)
        self.spin.valueChanged.connect(self.slider.setValue)
        self.spin.valueChanged.connect(self._refresh)
        nl.addWidget(QLabel("تعداد:"))
        nl.addWidget(self.spin)
        nl.addWidget(self.slider)
        lay.addWidget(box_n)

        self.chk_keep = QCheckBox(
            "رنگ‌های سنتی رنگرزی (۳۲ رنگ اول) در صورت استفاده حذف نشوند")
        self.chk_keep.setChecked(True)
        self.chk_keep.toggled.connect(self._refresh)
        lay.addWidget(self.chk_keep)

        # پیش‌نمایش
        box_p = QGroupBox("پیش‌نمایش")
        pl = QVBoxLayout(box_p)
        row = QHBoxLayout()
        self.lbl_before = QLabel()
        self.lbl_after = QLabel()
        for lb, cap in ((self.lbl_before, "قبل"), (self.lbl_after, "بعد")):
            col = QVBoxLayout()
            c = QLabel(cap)
            c.setAlignment(Qt.AlignCenter)
            lb.setAlignment(Qt.AlignCenter)
            lb.setMinimumSize(300, 200)
            lb.setStyleSheet("border:1px solid #555; background:#1e1e1e;")
            col.addWidget(c)
            col.addWidget(lb)
            row.addLayout(col)
        pl.addLayout(row)
        self.lbl_stats = QLabel()
        self.lbl_stats.setWordWrap(True)
        self.lbl_stats.setTextFormat(Qt.RichText)
        pl.addWidget(self.lbl_stats)
        lay.addWidget(box_p)

        btns = QHBoxLayout()
        self.btn_ok = QPushButton("اعمال روی نقشه")
        self.btn_ok.setObjectName("PrimaryButton")
        self.btn_ok.clicked.connect(self.accept)
        self.btn_no = QPushButton("انصراف")
        self.btn_no.clicked.connect(self.reject)
        btns.addWidget(self.btn_ok)
        btns.addWidget(self.btn_no)
        lay.addLayout(btns)

    # ------------------------------------------------------------------
    def _source_changed(self):
        self.btn_pick.setEnabled(not self.rb_map.isChecked())
        if self.rb_map.isChecked():
            self._load_from_model()

    def _load_from_model(self):
        if self.model is None:
            return
        mat = getattr(self.model, "composite_matrix", None)
        if mat is None:
            mat = self.model.matrix
        if callable(mat):
            mat = mat()
        n = max((p["id"] for p in self.model.palette), default=0) + 1
        lut = np.zeros((max(n, 1), 3), dtype=np.uint8)
        for p in self.model.palette:
            lut[p["id"]] = p["rgb"]
        self.source_rgb = lut[np.clip(mat, 0, len(lut) - 1)]
        self._convert_base()

    def _pick_image(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "انتخاب عکس", "", "تصاویر (*.png *.jpg *.jpeg *.bmp *.webp)")
        if not path:
            return
        try:
            import cv2
            bgr = cv2.imread(path)
            if bgr is None:
                raise ValueError("فایل خوانده نشد")
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            h, w = self.model.matrix.shape
            rgb = cv2.resize(rgb, (w, h), interpolation=cv2.INTER_AREA)
            self.source_rgb = rgb
            self.rb_img.setChecked(True)
            self._convert_base()
        except Exception as e:
            QMessageBox.warning(self, "خطا", f"عکس باز نشد:\n{e}")

    def _convert_base(self):
        if self.source_rgb is None:
            return
        _, idx, _ = MP.convert_image_to_master(self.source_rgb, self.master)
        self.base_idx = idx
        self._refresh()

    # ------------------------------------------------------------------
    def _thumb(self, rgb, box=300):
        h, w = rgb.shape[:2]
        arr = np.ascontiguousarray(rgb.astype(np.uint8))
        img = QImage(arr.data, w, h, w * 3, QImage.Format_RGB888).copy()
        return QPixmap.fromImage(img).scaled(
            box, 200, Qt.KeepAspectRatio, Qt.FastTransformation)

    def _refresh(self):
        if self.base_idx is None:
            return
        try:
            protect = set()
            if self.chk_keep.isChecked():
                protect = {c["code"] for c in self.master[:32]}
                protect &= set(int(v) for v in np.unique(self.base_idx))

            out, keep, _ = MP.reduce_palette(
                self.base_idx, self.master, self.spin.value(), protect)
            self.result_idx = out
            self.result_codes = keep

            lut = np.array([c["rgb"] for c in self.master], dtype=np.uint8)
            after = lut[out]
            self.lbl_before.setPixmap(self._thumb(self.source_rgb))
            self.lbl_after.setPixmap(self._thumb(after))

            rep = MP.conversion_report(self.source_rgb, after)
            uniq = len(np.unique(self.source_rgb.reshape(-1, 3), axis=0))
            self.lbl_stats.setText(
                f"<div dir='rtl'>رنگ‌های منبع: <b>{uniq:,}</b> → "
                f"رنگ نهایی: <b>{len(keep)}</b><br>"
                f"اختلاف دیداری میانگین (ΔE): <b>{rep['mean_delta_e']:.1f}</b> "
                f"— هرچه کمتر، وفادارتر."
                f"<br>{rep['good_pct']:.0f}٪ پیکسل‌ها اختلاف کمتر از ۵ دارند "
                f"(یعنی تفاوت برای چشم تقریباً نامحسوس).</div>")
        except Exception as e:
            self.lbl_stats.setText(f"خطا در پیش‌نمایش: {e}")

    # ------------------------------------------------------------------
    def result_palette(self):
        """پالت نهایی به شکل قابل استفاده در CarpetModel."""
        codes = sorted(set(int(v) for v in np.unique(self.result_idx)))
        return [self.master[c] for c in codes], codes
