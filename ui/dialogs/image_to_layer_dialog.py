# -*- coding: utf-8 -*-
"""
درج عکس داخل نقشه فعلی (روی یک لایه) — فاز ۶
================================================
تفاوت این پنجره با «کاهش رنگ هوشمند» چیست؟

    کاهش رنگ هوشمند  →  یک پروژه کاملاً جدید از روی عکس می‌سازد
                          (نقشه فعلی شما بسته می‌شود)

    این پنجره         →  عکس را داخل همین نقشه، روی یک لایه تازه
                          می‌نشاند تا بتوانید ترکیبش کنید

کاربرد واقعی: می‌خواهید یک ترنج یا نقش‌مایه از روی عکس را وسط فرشی
که دارید بگذارید، بدون اینکه بقیه طرح از بین برود.

رنگ‌های عکس روی «کارت رنگ فعلی شما» نگاشت می‌شوند (نزدیک‌ترین رنگ در
فضای LAB)، پس هیچ رنگ جدید و غیرقابل بافتی وارد نقشه نمی‌شود.
"""
import numpy as np

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QPushButton,
    QSpinBox, QCheckBox, QComboBox, QFileDialog, QMessageBox, QGroupBox,
    QSlider
)
from PySide6.QtGui import QPixmap, QImage
from PySide6.QtCore import Qt, QTimer

from core.color_quantizer import ColorProcessingEngine
from core.color_utils import rgb_to_lab


class ImageToLayerDialog(QDialog):

    def __init__(self, model, parent=None):
        super().__init__(parent)
        self.setWindowTitle("درج عکس در نقشه فعلی (روی لایه جدید)")
        self.setLayoutDirection(Qt.RightToLeft)
        self.resize(760, 640)
        self.model = model
        self.source_rgb = None          # تصویر اصلی
        self.result_matrix = None       # ماتریس گره نهایی
        self.result_mask = None         # کدام گره‌ها پر می‌شوند

        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(260)
        self._debounce.timeout.connect(self.refresh)

        self._build()

    # =================================================================
    def _build(self):
        v = QVBoxLayout(self)

        hint = QLabel(
            "عکس روی «کارت رنگ فعلی» شما نگاشت می‌شود، پس هیچ رنگ تازه‌ای\n"
            "به نقشه اضافه نمی‌شود و طرح کاملاً قابل بافت می‌ماند."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet(
            "background:#12291c; color:#7ee787; padding:8px; border-radius:6px;")
        v.addWidget(hint)

        b_load = QPushButton("📂 انتخاب فایل عکس...")
        b_load.setObjectName("PrimaryButton")
        b_load.clicked.connect(self.pick_image)
        v.addWidget(b_load)

        # ---------------- تنظیمات ----------------
        box = QGroupBox("اندازه و موقعیت روی نقشه")
        g = QGridLayout(box)

        g.addWidget(QLabel("عرض (گره):"), 0, 0)
        self.spin_w = QSpinBox()
        self.spin_w.setRange(2, 20000)
        self.spin_w.setValue(min(100, int(self.model.width)))
        self.spin_w.valueChanged.connect(self._on_w)
        g.addWidget(self.spin_w, 0, 1)

        g.addWidget(QLabel("ارتفاع (رج):"), 0, 2)
        self.spin_h = QSpinBox()
        self.spin_h.setRange(2, 20000)
        self.spin_h.setValue(min(100, int(self.model.height)))
        self.spin_h.valueChanged.connect(self._on_h)
        g.addWidget(self.spin_h, 0, 3)

        self.chk_ratio = QCheckBox("حفظ تناسب عکس")
        self.chk_ratio.setChecked(True)
        g.addWidget(self.chk_ratio, 1, 0, 1, 2)

        b_fit = QPushButton("جا دادن در کل نقشه")
        b_fit.clicked.connect(self.fit_to_map)
        g.addWidget(b_fit, 1, 2, 1, 2)

        g.addWidget(QLabel("فاصله از راست:"), 2, 0)
        self.spin_x = QSpinBox()
        self.spin_x.setRange(0, max(0, int(self.model.width)))
        self.spin_x.valueChanged.connect(self._touch)
        g.addWidget(self.spin_x, 2, 1)

        g.addWidget(QLabel("فاصله از بالا:"), 2, 2)
        self.spin_y = QSpinBox()
        self.spin_y.setRange(0, max(0, int(self.model.height)))
        self.spin_y.valueChanged.connect(self._touch)
        g.addWidget(self.spin_y, 2, 3)

        b_center = QPushButton("◎ وسط‌چین کردن")
        b_center.clicked.connect(self.center_it)
        g.addWidget(b_center, 3, 0, 1, 4)
        v.addWidget(box)

        # ---------------- رنگ ----------------
        box2 = QGroupBox("تبدیل رنگ")
        g2 = QGridLayout(box2)

        self.chk_dither = QCheckBox("دیترینگ (نرم‌تر شدن طیف‌ها)")
        self.chk_dither.toggled.connect(self._touch)
        g2.addWidget(self.chk_dither, 0, 0, 1, 4)

        self.chk_transparent = QCheckBox("رنگ زمینه عکس را نادیده بگیر (شفاف)")
        self.chk_transparent.setChecked(True)
        self.chk_transparent.setToolTip(
            "گره‌هایی که رنگشان به رنگ انتخابی نزدیک است، روی لایه\n"
            "قرار نمی‌گیرند تا نقشه زیرین از آن‌جا دیده شود.")
        self.chk_transparent.toggled.connect(self._touch)
        g2.addWidget(self.chk_transparent, 1, 0, 1, 2)

        self.cmb_bg = QComboBox()
        for p in self.model.palette:
            self.cmb_bg.addItem(f"{p['id']} — {p['name']}", int(p["id"]))
        self.cmb_bg.currentIndexChanged.connect(self._touch)
        g2.addWidget(self.cmb_bg, 1, 2, 1, 2)

        g2.addWidget(QLabel("آستانه شفافیت:"), 2, 0)
        self.sl_tol = QSlider(Qt.Horizontal)
        self.sl_tol.setRange(0, 60)
        self.sl_tol.setValue(12)
        self.sl_tol.valueChanged.connect(self._touch)
        g2.addWidget(self.sl_tol, 2, 1, 1, 2)
        self.lbl_tol = QLabel("۱۲")
        g2.addWidget(self.lbl_tol, 2, 3)
        v.addWidget(box2)

        self.lbl_info = QLabel("ابتدا یک عکس انتخاب کنید.")
        self.lbl_info.setWordWrap(True)
        self.lbl_info.setStyleSheet(
            "background:#161b22; color:#c9d1d9; padding:8px; border-radius:6px;")
        v.addWidget(self.lbl_info)

        self.lbl_prev = QLabel("پیش‌نمایش")
        self.lbl_prev.setAlignment(Qt.AlignCenter)
        self.lbl_prev.setMinimumHeight(220)
        self.lbl_prev.setStyleSheet(
            "background:#0d1117; border-radius:8px; color:#8b949e;")
        v.addWidget(self.lbl_prev, 1)

        row = QHBoxLayout()
        self.b_ok = QPushButton("✔ درج روی لایه جدید")
        self.b_ok.setObjectName("PrimaryButton")
        self.b_ok.setEnabled(False)
        self.b_ok.clicked.connect(self.apply_now)
        row.addWidget(self.b_ok)
        b_c = QPushButton("انصراف")
        b_c.clicked.connect(self.reject)
        row.addWidget(b_c)
        v.addLayout(row)

    # =================================================================
    def _touch(self, *_):
        self.lbl_tol.setText(str(self.sl_tol.value()))
        self._debounce.start()

    def _on_w(self, val):
        if self.chk_ratio.isChecked() and self.source_rgb is not None:
            h0, w0 = self.source_rgb.shape[:2]
            self.spin_h.blockSignals(True)
            self.spin_h.setValue(max(2, int(round(val * h0 / max(1, w0)))))
            self.spin_h.blockSignals(False)
        self._touch()

    def _on_h(self, val):
        if self.chk_ratio.isChecked() and self.source_rgb is not None:
            h0, w0 = self.source_rgb.shape[:2]
            self.spin_w.blockSignals(True)
            self.spin_w.setValue(max(2, int(round(val * w0 / max(1, h0)))))
            self.spin_w.blockSignals(False)
        self._touch()

    def fit_to_map(self):
        self.chk_ratio.setChecked(False)
        self.spin_w.setValue(int(self.model.width))
        self.spin_h.setValue(int(self.model.height))
        self.spin_x.setValue(0)
        self.spin_y.setValue(0)
        self._touch()

    def center_it(self):
        self.spin_x.setValue(max(0, (int(self.model.width) - self.spin_w.value()) // 2))
        self.spin_y.setValue(max(0, (int(self.model.height) - self.spin_h.value()) // 2))
        self._touch()

    # =================================================================
    def pick_image(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "انتخاب عکس", "",
            "تصاویر (*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.webp)")
        if not path:
            return
        try:
            img = ColorProcessingEngine.load_image_file(path)
        except Exception as e:
            QMessageBox.critical(self, "خطا در خواندن عکس", str(e))
            return
        if img is None:
            QMessageBox.critical(self, "خطا", "این فایل قابل خواندن نیست.")
            return
        self.source_rgb = np.asarray(img)[:, :, :3]
        h0, w0 = self.source_rgb.shape[:2]

        # اندازه پیشنهادی: نصف عرض نقشه با حفظ تناسب
        target_w = max(2, min(int(self.model.width), int(self.model.width) // 2))
        self.chk_ratio.setChecked(True)
        self.spin_w.blockSignals(True)
        self.spin_w.setValue(target_w)
        self.spin_w.blockSignals(False)
        self.spin_h.blockSignals(True)
        self.spin_h.setValue(max(2, int(round(target_w * h0 / max(1, w0)))))
        self.spin_h.blockSignals(False)
        self.center_it()
        self.b_ok.setEnabled(True)
        self.refresh()

    # =================================================================
    def _palette_lab(self):
        pal = self.model.palette
        ids = np.array([int(p["id"]) for p in pal], dtype=np.uint8)
        labs = np.array([rgb_to_lab(tuple(int(v) for v in p["rgb"]))
                         for p in pal], dtype=np.float32)
        return ids, labs

    def _map_to_palette(self, rgb_block):
        """نگاشت هر پیکسل به نزدیک‌ترین رنگ کارت رنگ فعلی (در فضای LAB)."""
        ids, labs = self._palette_lab()
        h, w = rgb_block.shape[:2]
        flat = rgb_block.reshape(-1, 3).astype(np.float32)

        # تبدیل به LAB به‌صورت برداری (سریع)
        srgb = flat / 255.0
        lin = np.where(srgb <= 0.04045, srgb / 12.92,
                       ((srgb + 0.055) / 1.055) ** 2.4)
        M = np.array([[0.4124, 0.3576, 0.1805],
                      [0.2126, 0.7152, 0.0722],
                      [0.0193, 0.1192, 0.9505]], dtype=np.float32)
        xyz = lin @ M.T
        white = np.array([0.95047, 1.00000, 1.08883], dtype=np.float32)
        xyz = xyz / white
        eps = 216.0 / 24389.0
        k = 24389.0 / 27.0
        f = np.where(xyz > eps, np.cbrt(xyz), (k * xyz + 16.0) / 116.0)
        L = 116.0 * f[:, 1] - 16.0
        A = 500.0 * (f[:, 0] - f[:, 1])
        B = 200.0 * (f[:, 1] - f[:, 2])
        pix_lab = np.stack([L, A, B], axis=1)

        # نزدیک‌ترین رنگ پالت — تکه‌تکه تا حافظه منفجر نشود
        out = np.empty(pix_lab.shape[0], dtype=np.uint8)
        chunk = 200_000
        for s in range(0, pix_lab.shape[0], chunk):
            e = min(s + chunk, pix_lab.shape[0])
            d = ((pix_lab[s:e, None, :] - labs[None, :, :]) ** 2).sum(axis=2)
            out[s:e] = ids[np.argmin(d, axis=1)]
        return out.reshape(h, w)

    def _compute(self):
        """محاسبه ماتریس و ماسک نهایی."""
        if self.source_rgb is None:
            return None, None
        import cv2
        tw, th = self.spin_w.value(), self.spin_h.value()
        small = cv2.resize(self.source_rgb, (tw, th),
                           interpolation=cv2.INTER_AREA)

        if self.chk_dither.isChecked():
            pal_rgb = np.array([[int(v) for v in p["rgb"]]
                                for p in self.model.palette], dtype=np.uint8)
            try:
                small = ColorProcessingEngine._floyd_steinberg_dither(
                    small, pal_rgb)
            except Exception:
                pass

        block = self._map_to_palette(small)
        mask = np.ones(block.shape, dtype=bool)

        if self.chk_transparent.isChecked():
            bg_id = int(self.cmb_bg.currentData() or 0)
            tol = float(self.sl_tol.value())
            if tol <= 0:
                mask &= (block != bg_id)
            else:
                bg = self.model.get_color_by_id(bg_id)
                if bg is not None:
                    from core.color_utils import delta_e
                    drop = set()
                    for p in self.model.palette:
                        if delta_e(tuple(int(v) for v in p["rgb"]),
                                   tuple(int(v) for v in bg["rgb"])) <= tol:
                            drop.add(int(p["id"]))
                    if drop:
                        mask &= ~np.isin(block, list(drop))
        return block, mask

    # =================================================================
    def refresh(self):
        if self.source_rgb is None:
            return
        try:
            block, mask = self._compute()
        except Exception as e:
            self.lbl_info.setText(f"<span style='color:#f85149'>خطا: {e}</span>")
            return
        if block is None:
            return

        placed = int(mask.sum())
        used = len(set(np.unique(block[mask]))) if placed else 0
        x0, y0 = self.spin_x.value(), self.spin_y.value()
        ok_fit = (x0 + block.shape[1] <= self.model.width and
                  y0 + block.shape[0] <= self.model.height)

        warn = "" if ok_fit else (
            "<br><span style='color:#e3b341'>⚠ بخشی از عکس بیرون نقشه می‌افتد "
            "و بریده می‌شود.</span>")
        self.lbl_info.setText(
            f"<div dir='rtl'><b>اندازه روی نقشه:</b> "
            f"{block.shape[1]} گره × {block.shape[0]} رج<br>"
            f"<b>گره‌های پرشده:</b> {placed:,} از {block.size:,} "
            f"({placed / max(1, block.size) * 100:.0f}٪)<br>"
            f"<b>رنگ‌های استفاده‌شده:</b> {used} رنگ از کارت رنگ فعلی{warn}</div>")

        # پیش‌نمایش: نقشه فعلی + عکس روی آن
        try:
            lut = np.zeros((256, 3), dtype=np.uint8)
            lut[:] = 255
            for p in self.model.palette:
                lut[int(p["id"])] = p["rgb"]
            base = self.model.composite_matrix.copy()
            H, W = base.shape
            bh, bw = block.shape
            ys, xs = max(0, y0), max(0, x0)
            ye, xe = min(H, y0 + bh), min(W, x0 + bw)
            if ye > ys and xe > xs:
                sub_m = mask[0:ye - ys, 0:xe - xs]
                sub_b = block[0:ye - ys, 0:xe - xs]
                region = base[ys:ye, xs:xe]
                region[sub_m] = sub_b[sub_m]
                base[ys:ye, xs:xe] = region
            step = max(1, int(max(base.shape) / 300))
            rgb = np.ascontiguousarray(lut[base[::step, ::step]])
            hh, ww, _ = rgb.shape
            img = QImage(rgb.data, ww, hh, 3 * ww, QImage.Format_RGB888).copy()
            self.lbl_prev.setText("")
            self.lbl_prev.setPixmap(QPixmap.fromImage(img).scaled(
                self.lbl_prev.width() - 10, self.lbl_prev.height() - 10,
                Qt.KeepAspectRatio, Qt.FastTransformation))
        except Exception as e:
            self.lbl_prev.setText(f"خطا در پیش‌نمایش:\n{e}")

    # =================================================================
    def apply_now(self):
        try:
            block, mask = self._compute()
        except Exception as e:
            QMessageBox.critical(self, "خطا", str(e))
            return
        if block is None or not mask.any():
            QMessageBox.warning(self, "چیزی درج نشد",
                                "هیچ گره‌ای برای درج باقی نماند.\n"
                                "شاید آستانه شفافیت خیلی زیاد است.")
            return
        self.result_matrix = block
        self.result_mask = mask
        self.pos_x = self.spin_x.value()
        self.pos_y = self.spin_y.value()
        self.accept()
