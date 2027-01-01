# -*- coding: utf-8 -*-
"""
استودیوی چاپ (Print Studio Dialog) — فاز ۴
=============================================
پنجره کامل تنظیمات چاپ نقشه شطرنجی با:

    * پیش‌نمایش واقعی صفحه (همان PDF که چاپ می‌شود، نه یک تقریب)
    * تب‌بندی تنظیمات: کاغذ، خانه‌بندی، سربرگ و پابرگ
    * محاسبه زنده تعداد صفحات و مقیاس چاپ
    * حفظ تنظیمات برای دفعه بعد با QSettings
    * تولید PDF در نخ جداگانه با نوار پیشرفت
"""
import os
import tempfile

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QPushButton,
    QComboBox, QSpinBox, QDoubleSpinBox, QCheckBox, QLineEdit, QGroupBox,
    QTabWidget, QWidget, QFileDialog, QMessageBox, QProgressBar, QSplitter,
    QColorDialog
)
from PySide6.QtGui import QPixmap, QImage, QColor
from PySide6.QtCore import Qt, QSettings, QTimer, QThread, QObject, Signal

from core.print_layout import PrintSettings, PrintLayoutEngine, PAPER_SIZES


# ===========================================================================
# کارگر پس‌زمینه برای تولید PDF نهایی
# ===========================================================================
class ExportWorker(QObject):
    progress = Signal(int, int)
    finished = Signal(str)
    failed = Signal(str)

    def __init__(self, model, settings, path):
        super().__init__()
        self.model = model
        self.settings = settings
        self.path = path

    def run(self):
        try:
            engine = PrintLayoutEngine(self.model, self.settings)
            engine.export(self.path,
                          progress_cb=lambda a, b: self.progress.emit(a, b))
        except Exception as e:
            self.failed.emit(str(e))
            return
        self.finished.emit(self.path)


# ===========================================================================
# پنجره اصلی
# ===========================================================================
class PrintStudioDialog(QDialog):

    def __init__(self, model, parent=None):
        super().__init__(parent)
        self.setWindowTitle("استودیوی چاپ نقشه")
        self.resize(1040, 700)
        self.setLayoutDirection(Qt.RightToLeft)

        self.model = model
        self.s = PrintSettings()
        self._settings = QSettings("CarpetStudioTeam", "CarpetStudio")
        self._preview_page = 0
        self._tmp_pdf = None
        self._thread = None
        self._worker = None

        # تأخیر پیش‌نمایش تا با هر کلیک، PDF از نو ساخته نشود
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(260)
        self._debounce.timeout.connect(self.refresh_preview)

        self.init_ui()
        self.load_saved()
        self.refresh_preview()

    # =================================================================
    def init_ui(self):
        root = QHBoxLayout(self)
        splitter = QSplitter(Qt.Horizontal)

        # ------------------ ستون راست: تنظیمات ------------------
        panel = QWidget()
        pl = QVBoxLayout(panel)
        pl.setContentsMargins(0, 0, 0, 0)

        tabs = QTabWidget()
        tabs.addTab(self._tab_paper(), "کاغذ و مقیاس")
        tabs.addTab(self._tab_grid(), "خانه‌بندی و شماره")
        tabs.addTab(self._tab_header(), "سربرگ و پابرگ")
        pl.addWidget(tabs)

        # خلاصه زنده
        self.lbl_summary = QLabel("")
        self.lbl_summary.setWordWrap(True)
        self.lbl_summary.setStyleSheet(
            "background:#161b22; color:#c9d1d9; padding:9px; "
            "border-radius:6px; font-size:12px;"
        )
        pl.addWidget(self.lbl_summary)

        self.progress = QProgressBar()
        self.progress.setVisible(False)
        pl.addWidget(self.progress)

        btns = QHBoxLayout()
        self.btn_export = QPushButton("📄 تولید فایل PDF...")
        self.btn_export.setObjectName("PrimaryButton")
        self.btn_export.clicked.connect(self.export_pdf)
        btns.addWidget(self.btn_export)

        self.btn_print = QPushButton("🖨 پیش‌نمایش چاپ سیستمی")
        self.btn_print.clicked.connect(self.system_print_preview)
        btns.addWidget(self.btn_print)

        self.btn_close = QPushButton("بستن")
        self.btn_close.clicked.connect(self.reject)
        btns.addWidget(self.btn_close)
        pl.addLayout(btns)

        splitter.addWidget(panel)

        # ------------------ ستون چپ: پیش‌نمایش ------------------
        prev_box = QWidget()
        pv = QVBoxLayout(prev_box)
        pv.setContentsMargins(0, 0, 0, 0)

        nav = QHBoxLayout()
        self.btn_prev = QPushButton("◀ صفحه قبل")
        self.btn_prev.clicked.connect(lambda: self.change_page(-1))
        nav.addWidget(self.btn_prev)

        self.lbl_page = QLabel("صفحه ۱ از ۱")
        self.lbl_page.setAlignment(Qt.AlignCenter)
        nav.addWidget(self.lbl_page, 1)

        self.btn_next = QPushButton("صفحه بعد ▶")
        self.btn_next.clicked.connect(lambda: self.change_page(1))
        nav.addWidget(self.btn_next)
        pv.addLayout(nav)

        self.lbl_preview = QLabel("در حال ساخت پیش‌نمایش...")
        self.lbl_preview.setAlignment(Qt.AlignCenter)
        self.lbl_preview.setMinimumSize(430, 560)
        self.lbl_preview.setStyleSheet(
            "background:#0d1117; border-radius:8px; color:#8b949e;"
        )
        pv.addWidget(self.lbl_preview, 1)

        splitter.addWidget(prev_box)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        root.addWidget(splitter)

    # -----------------------------------------------------------------
    def _tab_paper(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)

        box = QGroupBox("کاغذ")
        g = QGridLayout(box)

        g.addWidget(QLabel("اندازه کاغذ:"), 0, 0)
        self.cmb_paper = QComboBox()
        for key, (title, _sz) in PAPER_SIZES.items():
            self.cmb_paper.addItem(title, key)
        self.cmb_paper.setCurrentIndex(1)            # A4
        self.cmb_paper.currentIndexChanged.connect(self.on_paper_changed)
        g.addWidget(self.cmb_paper, 0, 1, 1, 3)

        g.addWidget(QLabel("عرض سفارشی:"), 1, 0)
        self.spin_cw = QDoubleSpinBox()
        self.spin_cw.setRange(50, 2000); self.spin_cw.setValue(210)
        self.spin_cw.setSuffix(" mm"); self.spin_cw.setEnabled(False)
        self.spin_cw.valueChanged.connect(self.touch)
        g.addWidget(self.spin_cw, 1, 1)

        g.addWidget(QLabel("ارتفاع سفارشی:"), 1, 2)
        self.spin_ch = QDoubleSpinBox()
        self.spin_ch.setRange(50, 2000); self.spin_ch.setValue(297)
        self.spin_ch.setSuffix(" mm"); self.spin_ch.setEnabled(False)
        self.spin_ch.valueChanged.connect(self.touch)
        g.addWidget(self.spin_ch, 1, 3)

        self.chk_landscape = QCheckBox("کاغذ خوابیده (Landscape)")
        self.chk_landscape.toggled.connect(self.touch)
        g.addWidget(self.chk_landscape, 2, 0, 1, 4)
        v.addWidget(box)

        # --- حاشیه ---
        mbox = QGroupBox("حاشیه‌ها (میلی‌متر)")
        mg = QGridLayout(mbox)
        self.spin_mt = self._mk_margin(15); mg.addWidget(QLabel("بالا:"), 0, 0); mg.addWidget(self.spin_mt, 0, 1)
        self.spin_mb = self._mk_margin(15); mg.addWidget(QLabel("پایین:"), 0, 2); mg.addWidget(self.spin_mb, 0, 3)
        self.spin_ml = self._mk_margin(12); mg.addWidget(QLabel("راست:"), 1, 0); mg.addWidget(self.spin_ml, 1, 1)
        self.spin_mr = self._mk_margin(12); mg.addWidget(QLabel("چپ:"), 1, 2); mg.addWidget(self.spin_mr, 1, 3)
        v.addWidget(mbox)

        # --- مقیاس ---
        sbox = QGroupBox("مقیاس و تقسیم صفحات")
        sg = QGridLayout(sbox)

        self.chk_fit = QCheckBox("جا دادن تعداد گره مشخص در هر صفحه")
        self.chk_fit.setChecked(True)
        self.chk_fit.setToolTip(
            "روشن: شما تعداد گره را می‌گویید و اندازه خانه خودکار حساب می‌شود.\n"
            "خاموش: شما اندازه خانه را به میلی‌متر می‌گویید (چاپ اندازه واقعی)."
        )
        self.chk_fit.toggled.connect(self.on_fit_changed)
        sg.addWidget(self.chk_fit, 0, 0, 1, 4)

        sg.addWidget(QLabel("گره در هر صفحه (افقی):"), 1, 0)
        self.spin_kx = QSpinBox(); self.spin_kx.setRange(5, 400); self.spin_kx.setValue(50)
        self.spin_kx.valueChanged.connect(self.touch); sg.addWidget(self.spin_kx, 1, 1)

        sg.addWidget(QLabel("رج در هر صفحه (عمودی):"), 1, 2)
        self.spin_ky = QSpinBox(); self.spin_ky.setRange(5, 400); self.spin_ky.setValue(70)
        self.spin_ky.valueChanged.connect(self.touch); sg.addWidget(self.spin_ky, 1, 3)

        sg.addWidget(QLabel("اندازه هر گره:"), 2, 0)
        self.spin_cell = QDoubleSpinBox()
        self.spin_cell.setRange(0.5, 30); self.spin_cell.setValue(4.0)
        self.spin_cell.setSuffix(" mm"); self.spin_cell.setEnabled(False)
        self.spin_cell.valueChanged.connect(self.touch)
        sg.addWidget(self.spin_cell, 2, 1)

        sg.addWidget(QLabel("همپوشانی صفحات:"), 2, 2)
        self.spin_overlap = QSpinBox(); self.spin_overlap.setRange(0, 30)
        self.spin_overlap.setSuffix(" گره")
        self.spin_overlap.setToolTip(
            "چند گره از لبه هر صفحه در صفحه بعد تکرار شود.\n"
            "برای چسباندن صفحات نقشه‌های بزرگ مفید است."
        )
        self.spin_overlap.valueChanged.connect(self.touch)
        sg.addWidget(self.spin_overlap, 2, 3)

        sg.addWidget(QLabel("از رج:"), 3, 0)
        self.spin_r0 = QSpinBox(); self.spin_r0.setRange(1, max(1, self.model.height))
        self.spin_r0.setValue(1); self.spin_r0.valueChanged.connect(self.touch)
        sg.addWidget(self.spin_r0, 3, 1)

        sg.addWidget(QLabel("تا رج:"), 3, 2)
        self.spin_r1 = QSpinBox(); self.spin_r1.setRange(1, max(1, self.model.height))
        self.spin_r1.setValue(self.model.height); self.spin_r1.valueChanged.connect(self.touch)
        sg.addWidget(self.spin_r1, 3, 3)

        self.chk_crop = QCheckBox("چاپ علامت‌های برش (Crop Marks)")
        self.chk_crop.toggled.connect(self.touch)
        sg.addWidget(self.chk_crop, 4, 0, 1, 4)
        v.addWidget(sbox)

        v.addStretch()
        return w

    def _mk_margin(self, val):
        sp = QDoubleSpinBox()
        sp.setRange(0, 80); sp.setValue(val); sp.setSuffix(" mm")
        sp.valueChanged.connect(self.touch)
        return sp

    # -----------------------------------------------------------------
    def _tab_grid(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)

        box = QGroupBox("خطوط خانه‌بندی")
        g = QGridLayout(box)

        self.chk_g1 = QCheckBox("خطوط تک‌گره")
        self.chk_g1.setChecked(True); self.chk_g1.toggled.connect(self.touch)
        g.addWidget(self.chk_g1, 0, 0)
        self.spin_w1 = self._mk_width(0.25); g.addWidget(self.spin_w1, 0, 1)
        self.btn_c1 = self._mk_color("#A8A8A8"); g.addWidget(self.btn_c1, 0, 2)

        self.chk_g5 = QCheckBox("خطوط ۵تایی")
        self.chk_g5.setChecked(True); self.chk_g5.toggled.connect(self.touch)
        g.addWidget(self.chk_g5, 1, 0)
        self.spin_w5 = self._mk_width(0.8); g.addWidget(self.spin_w5, 1, 1)
        self.btn_c5 = self._mk_color("#404040"); g.addWidget(self.btn_c5, 1, 2)

        self.chk_g10 = QCheckBox("خطوط ۱۰تایی")
        self.chk_g10.setChecked(True); self.chk_g10.toggled.connect(self.touch)
        g.addWidget(self.chk_g10, 2, 0)
        self.spin_w10 = self._mk_width(1.5); g.addWidget(self.spin_w10, 2, 1)
        self.btn_c10 = self._mk_color("#000000"); g.addWidget(self.btn_c10, 2, 2)
        v.addWidget(box)

        nbox = QGroupBox("شماره‌گذاری")
        ng = QGridLayout(nbox)

        self.chk_numbers = QCheckBox("نمایش شماره رج و گره")
        self.chk_numbers.setChecked(True); self.chk_numbers.toggled.connect(self.touch)
        ng.addWidget(self.chk_numbers, 0, 0, 1, 4)

        ng.addWidget(QLabel("فاصله شماره گره:"), 1, 0)
        self.spin_nk = QSpinBox(); self.spin_nk.setRange(1, 50); self.spin_nk.setValue(10)
        self.spin_nk.valueChanged.connect(self.touch); ng.addWidget(self.spin_nk, 1, 1)

        ng.addWidget(QLabel("فاصله شماره رج:"), 1, 2)
        self.spin_nr = QSpinBox(); self.spin_nr.setRange(1, 50); self.spin_nr.setValue(5)
        self.spin_nr.valueChanged.connect(self.touch); ng.addWidget(self.spin_nr, 1, 3)

        self.chk_both = QCheckBox("شماره در هر چهار طرف نقشه")
        self.chk_both.setChecked(True); self.chk_both.toggled.connect(self.touch)
        ng.addWidget(self.chk_both, 2, 0, 1, 4)
        v.addWidget(nbox)

        v.addStretch()
        return w

    def _mk_width(self, val):
        sp = QDoubleSpinBox()
        sp.setRange(0.1, 5.0); sp.setSingleStep(0.05); sp.setValue(val)
        sp.setSuffix(" pt"); sp.valueChanged.connect(self.touch)
        return sp

    def _mk_color(self, hexval):
        btn = QPushButton(hexval)
        btn._hex = hexval
        btn.setStyleSheet(f"background:{hexval}; color:#fff; padding:4px;")
        btn.clicked.connect(lambda: self._pick_color(btn))
        return btn

    def _pick_color(self, btn):
        col = QColorDialog.getColor(QColor(btn._hex), self, "انتخاب رنگ خط")
        if col.isValid():
            btn._hex = col.name().upper()
            btn.setText(btn._hex)
            btn.setStyleSheet(f"background:{btn._hex}; color:#fff; padding:4px;")
            self.touch()

    # -----------------------------------------------------------------
    def _tab_header(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)

        hbox = QGroupBox("سربرگ")
        hg = QGridLayout(hbox)

        self.chk_header = QCheckBox("نمایش سربرگ")
        self.chk_header.setChecked(True); self.chk_header.toggled.connect(self.touch)
        hg.addWidget(self.chk_header, 0, 0, 1, 3)

        hg.addWidget(QLabel("عنوان:"), 1, 0)
        self.edit_title = QLineEdit()
        self.edit_title.setPlaceholderText("خالی = نام طرح")
        self.edit_title.textChanged.connect(self.touch)
        hg.addWidget(self.edit_title, 1, 1, 1, 2)

        self.chk_specs = QCheckBox("نمایش مشخصات فنی (ابعاد، رجشمار، مقاط)")
        self.chk_specs.setChecked(True); self.chk_specs.toggled.connect(self.touch)
        hg.addWidget(self.chk_specs, 2, 0, 1, 3)

        hg.addWidget(QLabel("لوگو:"), 3, 0)
        self.edit_logo = QLineEdit()
        self.edit_logo.setPlaceholderText("مسیر فایل تصویر لوگو (اختیاری)")
        self.edit_logo.textChanged.connect(self.touch)
        hg.addWidget(self.edit_logo, 3, 1)
        btn_logo = QPushButton("انتخاب...")
        btn_logo.clicked.connect(self.pick_logo)
        hg.addWidget(btn_logo, 3, 2)
        v.addWidget(hbox)

        fbox = QGroupBox("پابرگ")
        fg = QGridLayout(fbox)

        self.chk_footer = QCheckBox("نمایش پابرگ")
        self.chk_footer.setChecked(True); self.chk_footer.toggled.connect(self.touch)
        fg.addWidget(self.chk_footer, 0, 0, 1, 2)

        fg.addWidget(QLabel("متن پابرگ:"), 1, 0)
        self.edit_footer = QLineEdit()
        self.edit_footer.setPlaceholderText("مثال: نقشه اختصاصی — کپی ممنوع")
        self.edit_footer.textChanged.connect(self.touch)
        fg.addWidget(self.edit_footer, 1, 1)

        fg.addWidget(QLabel("متن تبلیغاتی:"), 2, 0)
        self.edit_ad = QLineEdit()
        self.edit_ad.setPlaceholderText("مثال: کارگاه فرش دستباف ... — ۰۹۱۲...")
        self.edit_ad.textChanged.connect(self.touch)
        fg.addWidget(self.edit_ad, 2, 1)

        self.chk_pageno = QCheckBox("شماره صفحه")
        self.chk_pageno.setChecked(True); self.chk_pageno.toggled.connect(self.touch)
        fg.addWidget(self.chk_pageno, 3, 0, 1, 2)
        v.addWidget(fbox)

        self.chk_remember = QCheckBox("این تنظیمات را برای دفعه بعد به خاطر بسپار")
        self.chk_remember.setChecked(True)
        v.addWidget(self.chk_remember)

        v.addStretch()
        return w

    def pick_logo(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "انتخاب لوگو", "", "تصاویر (*.png *.jpg *.jpeg *.bmp)")
        if path:
            self.edit_logo.setText(path)

    # =================================================================
    def on_paper_changed(self):
        custom = (self.cmb_paper.currentData() == "CUSTOM")
        self.spin_cw.setEnabled(custom)
        self.spin_ch.setEnabled(custom)
        self.touch()

    def on_fit_changed(self, checked):
        self.spin_kx.setEnabled(checked)
        self.spin_ky.setEnabled(checked)
        self.spin_cell.setEnabled(not checked)
        self.touch()

    def touch(self, *_):
        self._debounce.start()

    # -----------------------------------------------------------------
    def collect(self) -> PrintSettings:
        s = PrintSettings()
        s.paper = self.cmb_paper.currentData()
        s.landscape_mode = self.chk_landscape.isChecked()
        s.custom_w_mm = self.spin_cw.value()
        s.custom_h_mm = self.spin_ch.value()

        s.margin_top = self.spin_mt.value()
        s.margin_bottom = self.spin_mb.value()
        s.margin_left = self.spin_ml.value()
        s.margin_right = self.spin_mr.value()

        s.fit_to_page = self.chk_fit.isChecked()
        s.knots_per_page_x = self.spin_kx.value()
        s.knots_per_page_y = self.spin_ky.value()
        s.cell_size_mm = self.spin_cell.value()
        s.page_overlap = self.spin_overlap.value()
        s.start_raj = self.spin_r0.value()
        s.end_raj = self.spin_r1.value()
        s.crop_marks = self.chk_crop.isChecked()

        s.grid_1 = self.chk_g1.isChecked()
        s.grid_5 = self.chk_g5.isChecked()
        s.grid_10 = self.chk_g10.isChecked()
        s.width_grid_1 = self.spin_w1.value()
        s.width_grid_5 = self.spin_w5.value()
        s.width_grid_10 = self.spin_w10.value()
        s.color_grid_1 = self.btn_c1._hex
        s.color_grid_5 = self.btn_c5._hex
        s.color_grid_10 = self.btn_c10._hex

        s.show_numbers = self.chk_numbers.isChecked()
        s.number_step_knot = self.spin_nk.value()
        s.number_step_raj = self.spin_nr.value()
        s.numbers_both_sides = self.chk_both.isChecked()

        s.show_header = self.chk_header.isChecked()
        s.title_text = self.edit_title.text().strip()
        s.show_specs = self.chk_specs.isChecked()
        s.logo_path = self.edit_logo.text().strip()
        s.show_footer = self.chk_footer.isChecked()
        s.footer_text = self.edit_footer.text().strip()
        s.ad_text = self.edit_ad.text().strip()
        s.show_page_numbers = self.chk_pageno.isChecked()
        return s

    def load_saved(self):
        raw = self._settings.value("print/settings")
        if not isinstance(raw, dict):
            return
        s = PrintSettings.from_dict(raw)
        idx = self.cmb_paper.findData(s.paper)
        if idx >= 0:
            self.cmb_paper.setCurrentIndex(idx)
        self.chk_landscape.setChecked(bool(s.landscape_mode))
        self.spin_mt.setValue(s.margin_top); self.spin_mb.setValue(s.margin_bottom)
        self.spin_ml.setValue(s.margin_left); self.spin_mr.setValue(s.margin_right)
        self.chk_fit.setChecked(bool(s.fit_to_page))
        self.spin_kx.setValue(int(s.knots_per_page_x))
        self.spin_ky.setValue(int(s.knots_per_page_y))
        self.spin_cell.setValue(float(s.cell_size_mm))
        self.edit_footer.setText(s.footer_text or "")
        self.edit_ad.setText(s.ad_text or "")
        self.edit_logo.setText(s.logo_path or "")

    def save_settings(self, s: PrintSettings):
        if self.chk_remember.isChecked():
            self._settings.setValue("print/settings", s.to_dict())

    # =================================================================
    def refresh_preview(self):
        try:
            self.s = self.collect()
            engine = PrintLayoutEngine(self.model, self.s)
            plan = engine.plan()
        except Exception as e:
            self.lbl_summary.setText(f"<span style='color:#f85149'>⚠ {e}</span>")
            self.lbl_preview.setText("تنظیمات نامعتبر است")
            self.lbl_preview.setPixmap(QPixmap())
            return

        total = max(1, plan["pages"])
        self._preview_page = min(self._preview_page, total - 1)

        self.lbl_summary.setText(
            f"<div dir='rtl'>"
            f"<b>تعداد کل صفحات:</b> {plan['pages']} صفحه "
            f"({plan['cols_blocks']} ستون × {plan['rows_blocks']} ردیف)<br>"
            f"<b>کاغذ:</b> {plan['page_w_mm']:.0f} × {plan['page_h_mm']:.0f} میلی‌متر<br>"
            f"<b>هر صفحه:</b> {plan['knots_x']} گره × {plan['knots_y']} رج<br>"
            f"<b>اندازه هر گره روی کاغذ:</b> {plan['cell_mm']:.2f} میلی‌متر<br>"
            f"<b>مقیاس چاپ:</b> {plan['scale_percent']:.0f}٪ "
            f"(اندازه واقعی گره در فرش: {plan['real_knot_mm']:.2f} میلی‌متر)"
            f"</div>"
        )
        self.lbl_page.setText(f"صفحه {self._preview_page + 1} از {total}")
        self.btn_prev.setEnabled(self._preview_page > 0)
        self.btn_next.setEnabled(self._preview_page < total - 1)

        self._render_preview_image(engine)

    def _render_preview_image(self, engine):
        """رندر واقعی صفحه با PyMuPDF.

        اگر PyMuPDF نصب نباشد، پیش‌نمایش تصویری غیرفعال می‌شود ولی بقیه
        برنامه سالم کار می‌کند.
        """
        try:
            import fitz
        except ImportError:
            self.lbl_preview.setPixmap(QPixmap())
            self.lbl_preview.setText(
                "برای دیدن پیش‌نمایش تصویری این دستور را اجرا کنید:\n\n"
                "pip install pymupdf\n\n"
                "(بدون آن هم تولید PDF کاملاً کار می‌کند)"
            )
            return

        try:
            if self._tmp_pdf is None:
                fd, self._tmp_pdf = tempfile.mkstemp(suffix=".pdf",
                                                     prefix="cstudio_prev_")
                os.close(fd)
            engine.export_preview_page(self._tmp_pdf, self._preview_page)

            doc = fitz.open(self._tmp_pdf)
            page = doc.load_page(0)
            pix = page.get_pixmap(dpi=96)
            img = QImage(pix.samples, pix.width, pix.height,
                         pix.stride, QImage.Format_RGB888).copy()
            doc.close()

            self.lbl_preview.setText("")
            self.lbl_preview.setPixmap(QPixmap.fromImage(img).scaled(
                self.lbl_preview.width() - 8,
                self.lbl_preview.height() - 8,
                Qt.KeepAspectRatio, Qt.SmoothTransformation
            ))
        except Exception as e:
            self.lbl_preview.setPixmap(QPixmap())
            self.lbl_preview.setText(f"خطا در پیش‌نمایش:\n{e}")

    def change_page(self, delta: int):
        self._preview_page = max(0, self._preview_page + delta)
        self.refresh_preview()

    # =================================================================
    def export_pdf(self):
        try:
            s = self.collect()
            PrintLayoutEngine(self.model, s).plan()
        except Exception as e:
            QMessageBox.warning(self, "تنظیمات نامعتبر", str(e))
            return

        default = f"{self.model.name}_PrintLayout.pdf"
        path, _ = QFileDialog.getSaveFileName(
            self, "ذخیره نقشه چاپی", default, "PDF Files (*.pdf)")
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"

        self.save_settings(s)

        self.btn_export.setEnabled(False)
        self.btn_close.setEnabled(False)
        self.progress.setVisible(True)
        self.progress.setValue(0)

        self._thread = QThread(self)
        self._worker = ExportWorker(self.model, s, path)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(self.on_progress)
        self._worker.finished.connect(self.on_export_done)
        self._worker.failed.connect(self.on_export_failed)
        self._thread.start()

    def on_progress(self, cur, total):
        self.progress.setMaximum(total)
        self.progress.setValue(cur)
        self.progress.setFormat(f"صفحه {cur} از {total}")

    def _cleanup(self):
        if self._thread is not None:
            self._thread.quit()
            self._thread.wait()
            self._thread = None
            self._worker = None
        self.progress.setVisible(False)
        self.btn_export.setEnabled(True)
        self.btn_close.setEnabled(True)

    def on_export_done(self, path):
        self._cleanup()
        QMessageBox.information(
            self, "موفقیت",
            f"نقشه چاپی با موفقیت ذخیره شد:\n{path}")
        self.accept()

    def on_export_failed(self, msg):
        self._cleanup()
        QMessageBox.critical(self, "خطا در تولید PDF", msg)

    # -----------------------------------------------------------------
    def system_print_preview(self):
        """پیش‌نمایش چاپ با پنجره استاندارد ویندوز و ارسال به چاپگر."""
        try:
            import fitz
        except ImportError:
            QMessageBox.information(
                self, "نیاز به نصب",
                "برای پیش‌نمایش چاپ سیستمی این دستور را اجرا کنید:\n\n"
                "pip install pymupdf"
            )
            return

        from PySide6.QtPrintSupport import QPrinter, QPrintPreviewDialog
        from PySide6.QtGui import QPainter

        try:
            s = self.collect()
            engine = PrintLayoutEngine(self.model, s)
            if self._tmp_pdf is None:
                fd, self._tmp_pdf = tempfile.mkstemp(suffix=".pdf",
                                                     prefix="cstudio_prev_")
                os.close(fd)
            engine.export(self._tmp_pdf)
        except Exception as e:
            QMessageBox.critical(self, "خطا", str(e))
            return

        doc = fitz.open(self._tmp_pdf)

        def render(printer: QPrinter):
            painter = QPainter(printer)
            for i in range(doc.page_count):
                if i > 0:
                    printer.newPage()
                pix = doc.load_page(i).get_pixmap(dpi=150)
                img = QImage(pix.samples, pix.width, pix.height,
                             pix.stride, QImage.Format_RGB888).copy()
                rect = painter.viewport()
                scaled = img.scaled(rect.size(), Qt.KeepAspectRatio,
                                    Qt.SmoothTransformation)
                x = (rect.width() - scaled.width()) // 2
                y = (rect.height() - scaled.height()) // 2
                painter.drawImage(x, y, scaled)
            painter.end()

        printer = QPrinter(QPrinter.HighResolution)
        dlg = QPrintPreviewDialog(printer, self)
        dlg.paintRequested.connect(render)
        dlg.resize(900, 700)
        dlg.exec()
        doc.close()

    # -----------------------------------------------------------------
    def reject(self):
        if self._thread is not None:
            return
        self._remove_tmp()
        super().reject()

    def accept(self):
        self._remove_tmp()
        super().accept()

    def _remove_tmp(self):
        if self._tmp_pdf and os.path.isfile(self._tmp_pdf):
            try:
                os.remove(self._tmp_pdf)
            except OSError:
                pass
        self._tmp_pdf = None