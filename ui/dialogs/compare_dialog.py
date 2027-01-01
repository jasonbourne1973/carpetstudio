# -*- coding: utf-8 -*-
"""
مقایسه چند نقشه و چند کارت رنگ کنار هم — فاز ۶
=================================================
دو خواسته مدیر پروژه:
    * «امکان کار با چند تصویر»
    * «مقایسه پالت‌ها»

این پنجره چند فایل .cstudio (و عکس) را باز می‌کند، آن‌ها را کنار هم
نشان می‌دهد و کارت رنگشان را با هم مقایسه می‌کند:
    - کدام رنگ‌ها مشترک‌اند
    - کدام رنگ فقط در یکی هست
    - نزدیک‌ترین معادل هر رنگ در نقشه دیگر (بر اساس ΔE)
"""
import os

import numpy as np

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFileDialog,
    QListWidget, QListWidgetItem, QTabWidget, QWidget, QTableWidget,
    QTableWidgetItem, QHeaderView, QMessageBox, QComboBox, QSpinBox,
    QCheckBox,
    QGridLayout, QGroupBox, QScrollArea
)
from PySide6.QtGui import QPixmap, QImage, QColor
from PySide6.QtCore import Qt

from core.color_utils import delta_e


# ===========================================================================
def _model_thumbnail(model, max_px: int = 260) -> QPixmap:
    """تصویر کوچک از یک نقشه."""
    try:
        mat = model.composite_matrix
    except Exception:
        mat = model.matrix
    lut = np.zeros((256, 3), dtype=np.uint8)
    lut[:] = 255
    for p in model.palette:
        lut[int(p["id"])] = p["rgb"]
    step = max(1, int(max(mat.shape) / max_px))
    rgb = np.ascontiguousarray(lut[mat[::step, ::step]])
    h, w, _ = rgb.shape
    img = QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888).copy()
    return QPixmap.fromImage(img)


def compare_palettes(pal_a, pal_b, threshold: float = 5.0,
                     one_to_one: bool = True) -> dict:
    """مقایسه دو کارت رنگ.

    خروجی:
        common   : لیست (رنگ A، رنگ B، ΔE) برای رنگ‌های عملاً یکسان
        only_a   : رنگ‌هایی که فقط در A هستند + نزدیک‌ترین معادل در B
        only_b   : همین برای B

    درباره one_to_one (بند ۲۳ گزارش مدیر پروژه):
        در حالت ساده، هر رنگ A نزدیک‌ترین رنگ B را برمی‌دارد. اشکالش این
        است که ممکن است دو رنگ متفاوت A هر دو به یک رنگ B نگاشت شوند.
        برای «مقایسه» مشکلی ندارد، ولی اگر بخواهیم از نتیجه برای
        «جایگزینی پالت» استفاده کنیم غلط است، چون دو رنگ فرش به یک
        رنگ تبدیل می‌شوند و طرح خراب می‌شود.

        با one_to_one=True هر رنگ B فقط به یک رنگ A تخصیص می‌یابد.
        زوج‌ها به ترتیب کمترین ΔE انتخاب می‌شوند (حریصانه پایدار)، پس
        نزدیک‌ترین زوج‌ها اولویت دارند.
    """
    common, only_a, only_b = [], [], []

    # ماتریس فاصله همه زوج‌ها
    pairs = []
    for ia, a in enumerate(pal_a):
        rgb_a = tuple(int(v) for v in a["rgb"])
        for ib, b in enumerate(pal_b):
            d = delta_e(rgb_a, tuple(int(v) for v in b["rgb"]))
            pairs.append((d, ia, ib))
    pairs.sort(key=lambda t: t[0])

    nearest_a = {}      # نزدیک‌ترین B برای هر A (بدون قید یکتایی)
    nearest_b = {}
    for d, ia, ib in pairs:
        if ia not in nearest_a:
            nearest_a[ia] = (ib, d)
        if ib not in nearest_b:
            nearest_b[ib] = (ia, d)

    used_a, used_b = set(), set()
    match = {}
    for d, ia, ib in pairs:
        if d > threshold:
            break
        if one_to_one and (ia in used_a or ib in used_b):
            continue
        if not one_to_one and ia in used_a:
            continue
        match[ia] = (ib, d)
        used_a.add(ia)
        used_b.add(ib)

    for ia, a in enumerate(pal_a):
        if ia in match:
            ib, d = match[ia]
            common.append((a, pal_b[ib], d))
        else:
            nb = nearest_a.get(ia)
            best = pal_b[nb[0]] if nb else None
            only_a.append((a, best, nb[1] if nb else 1e9))

    for ib, b in enumerate(pal_b):
        if ib in used_b:
            continue
        na = nearest_b.get(ib)
        best = pal_a[na[0]] if na else None
        only_b.append((b, best, na[1] if na else 1e9))

    return {"common": common, "only_a": only_a, "only_b": only_b}


# ===========================================================================
class CompareDialog(QDialog):

    def __init__(self, current_model=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("مقایسه چند نقشه و کارت رنگ")
        self.setLayoutDirection(Qt.RightToLeft)
        self.resize(1000, 700)
        self.entries = []      # [{"name":..., "model":..., "path":...}]
        self._build()
        if current_model is not None:
            self.add_model(current_model, "نقشه باز فعلی")

    def _build(self):
        v = QVBoxLayout(self)

        row = QHBoxLayout()
        b_add = QPushButton("➕ افزودن فایل نقشه (.cstudio)")
        b_add.setObjectName("PrimaryButton")
        b_add.clicked.connect(self.pick_files)
        row.addWidget(b_add)
        b_del = QPushButton("🗑 حذف انتخاب‌شده")
        b_del.clicked.connect(self.remove_selected)
        row.addWidget(b_del)
        row.addStretch(1)
        v.addLayout(row)

        self.tabs = QTabWidget()
        v.addWidget(self.tabs, 1)

        # --- تب ۱: نمای کنار هم ---
        self.page_grid = QWidget()
        outer = QVBoxLayout(self.page_grid)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        self.scroll.setWidget(self.grid_host)
        outer.addWidget(self.scroll)
        self.tabs.addTab(self.page_grid, "نمای کنار هم")

        # --- تب ۲: مقایسه کارت رنگ ---
        self.page_pal = QWidget()
        pv = QVBoxLayout(self.page_pal)
        sel = QHBoxLayout()
        sel.addWidget(QLabel("نقشه اول:"))
        self.cmb_a = QComboBox()
        self.cmb_a.currentIndexChanged.connect(self.refresh_palette)
        sel.addWidget(self.cmb_a, 1)
        sel.addWidget(QLabel("نقشه دوم:"))
        self.cmb_b = QComboBox()
        self.cmb_b.currentIndexChanged.connect(self.refresh_palette)
        sel.addWidget(self.cmb_b, 1)
        sel.addWidget(QLabel("حد یکسانی ΔE:"))
        self.spin_th = QSpinBox()
        self.spin_th.setRange(0, 50)
        self.spin_th.setValue(5)
        self.spin_th.valueChanged.connect(self.refresh_palette)
        sel.addWidget(self.spin_th)

        self.chk_one = QCheckBox("تطبیق یک‌به‌یک")
        self.chk_one.setChecked(True)
        self.chk_one.setToolTip(
            "وقتی روشن است، هر رنگ نقشه دوم فقط به یک رنگ نقشه اول\n"
            "نسبت داده می‌شود. اگر می‌خواهید از این جدول برای جایگزینی\n"
            "کارت رنگ استفاده کنید، حتماً روشن بگذارید؛ وگرنه ممکن است\n"
            "دو رنگ متفاوت فرش به یک رنگ تبدیل شوند و طرح خراب شود.")
        self.chk_one.toggled.connect(self.refresh_palette)
        sel.addWidget(self.chk_one)
        pv.addLayout(sel)

        self.lbl_pal_sum = QLabel("")
        self.lbl_pal_sum.setWordWrap(True)
        self.lbl_pal_sum.setStyleSheet(
            "background:#161b22; color:#c9d1d9; padding:8px; border-radius:6px;")
        pv.addWidget(self.lbl_pal_sum)

        self.tbl = QTableWidget(0, 6)
        self.tbl.setHorizontalHeaderLabels(
            ["وضعیت", "رنگ", "نام در نقشه اول", "رنگ", "نزدیک‌ترین در نقشه دوم", "ΔE"])
        self.tbl.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        pv.addWidget(self.tbl, 1)
        self.tabs.addTab(self.page_pal, "مقایسه کارت رنگ")

        # --- تب ۳: جدول آماری ---
        self.page_stat = QWidget()
        sv = QVBoxLayout(self.page_stat)
        self.tbl_stat = QTableWidget(0, 7)
        self.tbl_stat.setHorizontalHeaderLabels(
            ["نام", "عرض", "ارتفاع", "کل گره", "رج‌شمار", "تعداد رنگ", "ابعاد (cm)"])
        self.tbl_stat.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        sv.addWidget(self.tbl_stat)
        self.tabs.addTab(self.page_stat, "آمار نقشه‌ها")

        b_close = QPushButton("بستن")
        b_close.clicked.connect(self.accept)
        v.addWidget(b_close)

    # =================================================================
    def pick_files(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "انتخاب فایل نقشه", "", "پروژه فرش (*.cstudio)")
        if not paths:
            return
        from core.project import project_io
        for p in paths:
            try:
                model = project_io.load_project(p)
                if isinstance(model, tuple):
                    model = model[0]
                self.add_model(model, os.path.basename(p), p)
            except Exception as e:
                QMessageBox.warning(self, "خطا",
                                    f"فایل «{os.path.basename(p)}» باز نشد:\n{e}")
        self.refresh_all()

    def add_model(self, model, name, path=None):
        self.entries.append({"name": name, "model": model, "path": path})
        self.refresh_all()

    def remove_selected(self):
        i = self.cmb_a.currentIndex()
        if 0 <= i < len(self.entries):
            self.entries.pop(i)
            self.refresh_all()

    # =================================================================
    def refresh_all(self):
        # پاک کردن شبکه
        while self.grid.count():
            it = self.grid.takeAt(0)
            w = it.widget()
            if w:
                w.deleteLater()

        cols = 3
        for i, e in enumerate(self.entries):
            box = QGroupBox(e["name"])
            bv = QVBoxLayout(box)
            lab = QLabel()
            lab.setAlignment(Qt.AlignCenter)
            try:
                lab.setPixmap(_model_thumbnail(e["model"]))
            except Exception as ex:
                lab.setText(str(ex))
            bv.addWidget(lab)
            m = e["model"]
            bv.addWidget(QLabel(
                f"{m.width}×{m.height} گره · {len(m.palette)} رنگ · "
                f"رج {m.rajshmar}"))
            self.grid.addWidget(box, i // cols, i % cols)

        names = [e["name"] for e in self.entries]
        for cmb, default in ((self.cmb_a, 0), (self.cmb_b, 1)):
            cur = cmb.currentIndex()
            cmb.blockSignals(True)
            cmb.clear()
            cmb.addItems(names)
            cmb.setCurrentIndex(cur if 0 <= cur < len(names)
                                else min(default, max(0, len(names) - 1)))
            cmb.blockSignals(False)

        # اگر هر دو انتخاب روی یک نقشه افتاد و بیش از یک نقشه داریم،
        # خودکار دومی را روی نقشه بعدی ببر تا جدول مقایسه خالی نماند.
        if len(names) >= 2 and self.cmb_a.currentIndex() == self.cmb_b.currentIndex():
            self.cmb_b.blockSignals(True)
            self.cmb_b.setCurrentIndex(
                1 if self.cmb_a.currentIndex() == 0 else 0)
            self.cmb_b.blockSignals(False)

        self.tbl_stat.setRowCount(len(self.entries))
        for r, e in enumerate(self.entries):
            m = e["model"]
            vals = [e["name"], str(m.width), str(m.height),
                    f"{m.total_knots:,}", str(m.rajshmar), str(len(m.palette)),
                    f"{m.width_cm:.0f} × {m.height_cm:.0f}"]
            for c, val in enumerate(vals):
                self.tbl_stat.setItem(r, c, QTableWidgetItem(val))

        self.refresh_palette()

    # =================================================================
    def refresh_palette(self):
        ia, ib = self.cmb_a.currentIndex(), self.cmb_b.currentIndex()
        if not (0 <= ia < len(self.entries)) or not (0 <= ib < len(self.entries)):
            self.tbl.setRowCount(0)
            self.lbl_pal_sum.setText("برای مقایسه، حداقل دو نقشه اضافه کنید.")
            return
        if ia == ib:
            self.tbl.setRowCount(0)
            self.lbl_pal_sum.setText("دو نقشه متفاوت انتخاب کنید.")
            return

        A, B = self.entries[ia]["model"], self.entries[ib]["model"]
        res = compare_palettes(A.palette, B.palette,
                               float(self.spin_th.value()),
                               one_to_one=self.chk_one.isChecked())

        rows = ([("مشترک", a, b, d) for a, b, d in res["common"]] +
                [("فقط در اولی", a, b, d) for a, b, d in res["only_a"]] +
                [("فقط در دومی", a, b, d) for a, b, d in res["only_b"]])
        self.tbl.setRowCount(len(rows))
        for r, (status, a, b, d) in enumerate(rows):
            it0 = QTableWidgetItem(status)
            if status == "مشترک":
                it0.setForeground(QColor("#7ee787"))
            elif status == "فقط در اولی":
                it0.setForeground(QColor("#e3b341"))
            else:
                it0.setForeground(QColor("#79c0ff"))
            self.tbl.setItem(r, 0, it0)

            sw_a = QTableWidgetItem("")
            sw_a.setBackground(QColor(*[int(x) for x in a["rgb"]]))
            self.tbl.setItem(r, 1, sw_a)
            self.tbl.setItem(r, 2, QTableWidgetItem(str(a.get("name", ""))))

            if b is not None:
                sw_b = QTableWidgetItem("")
                sw_b.setBackground(QColor(*[int(x) for x in b["rgb"]]))
                self.tbl.setItem(r, 3, sw_b)
                self.tbl.setItem(r, 4, QTableWidgetItem(str(b.get("name", ""))))
                self.tbl.setItem(r, 5, QTableWidgetItem(f"{d:.1f}"))
            else:
                self.tbl.setItem(r, 4, QTableWidgetItem("—"))

        self.lbl_pal_sum.setText(
            f"<div dir='rtl'>"
            f"<b>{self.entries[ia]['name']}</b> ({len(A.palette)} رنگ) در برابر "
            f"<b>{self.entries[ib]['name']}</b> ({len(B.palette)} رنگ)<br>"
            f"🟢 <b>{len(res['common'])}</b> رنگ عملاً یکسان &nbsp;|&nbsp; "
            f"🟡 <b>{len(res['only_a'])}</b> رنگ فقط در اولی &nbsp;|&nbsp; "
            f"🔵 <b>{len(res['only_b'])}</b> رنگ فقط در دومی</div>")
