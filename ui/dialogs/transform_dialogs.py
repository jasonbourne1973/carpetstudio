# -*- coding: utf-8 -*-
"""
پنجره‌های چرخش آزاد و انتخاب رنگ مشابه — فاز ۶
=================================================
"""
import numpy as np

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QPushButton,
    QDoubleSpinBox, QSpinBox, QCheckBox, QComboBox, QSlider, QGroupBox,
    QMessageBox, QListWidget, QListWidgetItem
)
from PySide6.QtGui import QColor, QPixmap, QImage
from PySide6.QtCore import Qt, QTimer

from core.transform_tools import (
    rotate_free, rotate_free_preview_size,
    similar_color_ids, describe_similarity
)


# ===========================================================================
class FreeRotateDialog(QDialog):
    """چرخش کل نقشه با زاویه دلخواه."""

    def __init__(self, model, parent=None):
        super().__init__(parent)
        self.setWindowTitle("چرخش آزاد نقشه")
        self.setLayoutDirection(Qt.RightToLeft)
        self.resize(560, 520)
        self.model = model
        self.result_matrix = None

        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(220)
        self._debounce.timeout.connect(self.refresh)

        self._build()
        self.refresh()

    def _build(self):
        v = QVBoxLayout(self)

        warn = QLabel(
            "⚠ چرخش با زاویه غیر از ۹۰ درجه، لبه‌های طرح را کمی پله‌پله می‌کند.\n"
            "این طبیعی است: نقشه فرش شبکه گره است و نمی‌توان گره را نصف کرد.\n"
            "به همین دلیل هیچ رنگ جدیدی هم به کارت رنگ اضافه نمی‌شود."
        )
        warn.setWordWrap(True)
        warn.setStyleSheet(
            "background:#3d2b12; color:#e3b341; padding:8px; border-radius:6px;")
        v.addWidget(warn)

        box = QGroupBox("زاویه چرخش")
        g = QGridLayout(box)

        g.addWidget(QLabel("زاویه:"), 0, 0)
        self.spin_angle = QDoubleSpinBox()
        self.spin_angle.setRange(-360.0, 360.0)
        self.spin_angle.setDecimals(1)
        self.spin_angle.setSingleStep(0.5)
        self.spin_angle.setValue(15.0)
        self.spin_angle.setSuffix(" درجه")
        self.spin_angle.valueChanged.connect(self._touch)
        g.addWidget(self.spin_angle, 0, 1)

        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(-3600, 3600)
        self.slider.setValue(150)
        self.slider.valueChanged.connect(
            lambda v_: self.spin_angle.setValue(v_ / 10.0))
        self.spin_angle.valueChanged.connect(
            lambda v_: self.slider.setValue(int(round(v_ * 10))))
        g.addWidget(self.slider, 1, 0, 1, 2)

        row = QHBoxLayout()
        for a in (-90, -45, -15, 15, 45, 90):
            b = QPushButton(f"{a:+d}°")
            b.clicked.connect(lambda _c=False, ang=a: self.spin_angle.setValue(ang))
            row.addWidget(b)
        g.addLayout(row, 2, 0, 1, 2)

        self.chk_expand = QCheckBox("بزرگ کردن بوم تا هیچ گوشه‌ای بریده نشود")
        self.chk_expand.setChecked(True)
        self.chk_expand.toggled.connect(self._touch)
        g.addWidget(self.chk_expand, 3, 0, 1, 2)

        g.addWidget(QLabel("رنگ پر کردن گوشه‌ها:"), 4, 0)
        self.cmb_fill = QComboBox()
        for p in self.model.palette:
            self.cmb_fill.addItem(f"{p['id']} — {p['name']}", int(p["id"]))
        g.addWidget(self.cmb_fill, 4, 1)
        v.addWidget(box)

        self.lbl_info = QLabel("")
        self.lbl_info.setWordWrap(True)
        self.lbl_info.setStyleSheet(
            "background:#161b22; color:#c9d1d9; padding:8px; border-radius:6px;")
        v.addWidget(self.lbl_info)

        self.lbl_prev = QLabel("پیش‌نمایش...")
        self.lbl_prev.setAlignment(Qt.AlignCenter)
        self.lbl_prev.setMinimumHeight(230)
        self.lbl_prev.setStyleSheet(
            "background:#0d1117; border-radius:8px; color:#8b949e;")
        v.addWidget(self.lbl_prev, 1)

        row2 = QHBoxLayout()
        b_ok = QPushButton("✔ اعمال چرخش")
        b_ok.setObjectName("PrimaryButton")
        b_ok.clicked.connect(self.apply_now)
        row2.addWidget(b_ok)
        b_c = QPushButton("انصراف")
        b_c.clicked.connect(self.reject)
        row2.addWidget(b_c)
        v.addLayout(row2)

    def _touch(self, *_):
        self._debounce.start()

    # -----------------------------------------------------------------
    def refresh(self):
        ang = self.spin_angle.value()
        expand = self.chk_expand.isChecked()
        w, h = int(self.model.width), int(self.model.height)
        if expand:
            nw, nh = rotate_free_preview_size(w, h, ang)
        else:
            nw, nh = w, h

        self.lbl_info.setText(
            f"<div dir='rtl'><b>ابعاد فعلی:</b> {w} × {h} گره<br>"
            f"<b>ابعاد بعد از چرخش:</b> {nw} × {nh} گره<br>"
            f"<b>تعداد گره:</b> {w * h:,} ← {nw * nh:,}</div>")

        # پیش‌نمایش روی نسخه کوچک‌شده برای سرعت
        try:
            mat = self.model.composite_matrix
            step = max(1, int(max(mat.shape) / 260))
            small = mat[::step, ::step]
            rot = rotate_free(small, ang,
                              fill_id=self.cmb_fill.currentData() or 0,
                              expand=expand)
            lut = np.zeros((256, 3), dtype=np.uint8)
            lut[:] = 255
            for p in self.model.palette:
                lut[int(p["id"])] = p["rgb"]
            rgb = np.ascontiguousarray(lut[rot])
            hh, ww, _ = rgb.shape
            img = QImage(rgb.data, ww, hh, 3 * ww, QImage.Format_RGB888).copy()
            self.lbl_prev.setText("")
            self.lbl_prev.setPixmap(QPixmap.fromImage(img).scaled(
                self.lbl_prev.width() - 10, self.lbl_prev.height() - 10,
                Qt.KeepAspectRatio, Qt.FastTransformation))
        except Exception as e:
            self.lbl_prev.setPixmap(QPixmap())
            self.lbl_prev.setText(f"خطا در پیش‌نمایش:\n{e}")

    def apply_now(self):
        ang = self.spin_angle.value()
        if abs(ang % 360.0) < 1e-9:
            QMessageBox.information(self, "چرخش", "زاویه صفر است؛ کاری لازم نیست.")
            return
        nw, nh = rotate_free_preview_size(
            int(self.model.width), int(self.model.height), ang) \
            if self.chk_expand.isChecked() else (self.model.width, self.model.height)
        if nw * nh > 40_000_000:
            QMessageBox.warning(
                self, "خیلی بزرگ",
                f"نقشه بعد از چرخش {nw}×{nh} گره می‌شود که خیلی بزرگ است.\n"
                "زاویه را کم کنید یا گزینه بزرگ کردن بوم را خاموش کنید.")
            return
        self.angle = ang
        self.expand = self.chk_expand.isChecked()
        self.fill_id = int(self.cmb_fill.currentData() or 0)
        self.accept()


# ===========================================================================
class SimilarColorDialog(QDialog):
    """انتخاب رنگ‌های مشابه بر اساس فاصله ΔE در فضای LAB."""

    def __init__(self, model, start_color_id=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("انتخاب رنگ‌های مشابه (ΔE)")
        self.setLayoutDirection(Qt.RightToLeft)
        self.resize(520, 560)
        self.model = model
        self.selected_ids = []
        self._build(start_color_id)
        self.refresh()

    def _build(self, start_id):
        v = QVBoxLayout(self)

        info = QLabel(
            "این ابزار رنگ‌های هم‌خانواده را بر اساس فاصله علمی رنگ (ΔE)\n"
            "پیدا می‌کند — دقیق‌تر از مقایسه ساده کدهای RGB."
        )
        info.setWordWrap(True)
        info.setStyleSheet("color:#8b949e; padding:4px;")
        v.addWidget(info)

        g = QGridLayout()
        g.addWidget(QLabel("رنگ مبنا:"), 0, 0)
        self.cmb_base = QComboBox()
        for p in self.model.palette:
            self.cmb_base.addItem(f"{p['id']} — {p['name']}", int(p["id"]))
        if start_id is not None:
            i = self.cmb_base.findData(int(start_id))
            if i >= 0:
                self.cmb_base.setCurrentIndex(i)
        self.cmb_base.currentIndexChanged.connect(self.refresh)
        g.addWidget(self.cmb_base, 0, 1)

        g.addWidget(QLabel("حد شباهت (ΔE):"), 1, 0)
        self.spin_th = QSpinBox()
        self.spin_th.setRange(1, 100)
        self.spin_th.setValue(15)
        self.spin_th.valueChanged.connect(self.refresh)
        g.addWidget(self.spin_th, 1, 1)
        v.addLayout(g)

        guide = QLabel(
            "راهنما:  زیر ۲ = تفاوت نامحسوس · ۲ تا ۱۰ = خیلی نزدیک · "
            "۱۰ تا ۲۵ = هم‌خانواده · بالای ۵۰ = کاملاً متفاوت")
        guide.setWordWrap(True)
        guide.setStyleSheet("color:#6e7681; font-size:11px; padding:2px;")
        v.addWidget(guide)

        self.list = QListWidget()
        v.addWidget(self.list, 1)

        self.lbl_sum = QLabel("")
        self.lbl_sum.setWordWrap(True)
        self.lbl_sum.setStyleSheet(
            "background:#161b22; color:#c9d1d9; padding:8px; border-radius:6px;")
        v.addWidget(self.lbl_sum)

        row = QHBoxLayout()
        b_sel = QPushButton("🪄 انتخاب این گره‌ها روی نقشه")
        b_sel.setObjectName("PrimaryButton")
        b_sel.clicked.connect(self._accept_select)
        row.addWidget(b_sel)
        b_c = QPushButton("بستن")
        b_c.clicked.connect(self.reject)
        row.addWidget(b_c)
        v.addLayout(row)

    # -----------------------------------------------------------------
    def refresh(self):
        cid = self.cmb_base.currentData()
        base = self.model.get_color_by_id(int(cid)) if cid is not None else None
        if base is None:
            return
        th = float(self.spin_th.value())
        found = similar_color_ids(self.model.palette, base["rgb"], th)
        self.selected_ids = [c for c, _d in found]

        self.list.clear()
        counts = self.model.get_color_knot_counts()
        total_k = 0
        by_id = {int(p["id"]): p for p in self.model.palette}
        for c, d in found:
            p = by_id.get(c, {})
            k = int(counts.get(c, 0))
            total_k += k
            it = QListWidgetItem(
                f"  {p.get('name', c)}   —   ΔE = {d:.1f}   —   {k:,} گره")
            it.setBackground(QColor(*[int(x) for x in p.get("rgb", (255, 255, 255))]))
            rgb = p.get("rgb", (255, 255, 255))
            lum = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]
            it.setForeground(QColor("#000000" if lum > 140 else "#FFFFFF"))
            self.list.addItem(it)

        self.lbl_sum.setText(
            f"<div dir='rtl'><b>{len(found)}</b> رنگ در محدوده ΔE ≤ {th:.0f} "
            f"پیدا شد که روی هم <b>{total_k:,}</b> گره "
            f"({total_k / max(1, self.model.total_knots) * 100:.1f}٪ نقشه) را می‌گیرند.</div>")

    def _accept_select(self):
        if not self.selected_ids:
            QMessageBox.information(self, "انتخاب", "هیچ رنگی پیدا نشد.")
            return
        self.accept()
