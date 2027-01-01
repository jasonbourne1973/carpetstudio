# -*- coding: utf-8 -*-
"""
استودیوی فیلتر (Filter Studio Dialog) — فاز ۳
================================================
یک پنجره واحد برای همه فیلترهای تصویر با:

    * پیش‌نمایش زنده (قبل و بعد کنار هم)
    * اسلایدر شدت با تأخیر هوشمند تا رابط لگ نخورد
    * اجرای فیلتر نهایی در نخ جداگانه (QThread) تا برنامه فریز نشود
    * رعایت کامل قفل ویرایش فاز ۲
"""
import numpy as np

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox,
    QSlider, QGroupBox, QCheckBox, QMessageBox, QProgressBar, QListWidget,
    QListWidgetItem, QSplitter, QWidget, QSpinBox
)
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtCore import Qt, QThread, Signal, QTimer, QObject

from core import image_filters as F


# ===========================================================================
# کارگر پس‌زمینه — اجرای فیلتر سنگین بدون فریز شدن برنامه
# ===========================================================================
class FilterWorker(QObject):
    """اجرای فیلتر روی کل نقشه در یک نخ جداگانه."""

    finished = Signal(object)     # ماتریس نتیجه
    failed = Signal(str)

    def __init__(self, model, filter_key, strength, allowed_ids):
        super().__init__()
        self.model = model
        self.filter_key = filter_key
        self.strength = strength
        self.allowed_ids = allowed_ids

    def run(self):
        try:
            result = F.apply_filter_to_matrix(
                self.model, self.filter_key, self.strength,
                allowed_ids=self.allowed_ids
            )
        except Exception as e:
            self.failed.emit(str(e))
            return
        self.finished.emit(result)


# ===========================================================================
# پنجره اصلی استودیوی فیلتر
# ===========================================================================
class FilterStudioDialog(QDialog):

    # ماتریس نهایی آماده است — پنجره اصلی آن را با نگهبان ماسک اعمال می‌کند
    filter_ready = Signal(object, str)

    def __init__(self, model, parent=None):
        super().__init__(parent)
        self.setWindowTitle("استودیوی فیلتر تصویر")
        self.resize(940, 620)
        self.setLayoutDirection(Qt.RightToLeft)

        self.model = model
        self.current_key = "blur"
        self._thread = None
        self._worker = None

        # تایمر تأخیر: تا کاربر دست از کشیدن اسلایدر برندارد پیش‌نمایش
        # دوباره ساخته نمی‌شود. بدون این، اسلایدر روی نقشه بزرگ لگ می‌خورد.
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(140)
        self._debounce.timeout.connect(self.refresh_preview)

        self.init_ui()
        self.populate_filters()
        self.refresh_preview()

    # -----------------------------------------------------------------
    def init_ui(self):
        root = QVBoxLayout(self)

        splitter = QSplitter(Qt.Horizontal)

        # ---------------- ستون راست: فهرست فیلترها ----------------
        left_box = QWidget()
        left = QVBoxLayout(left_box)
        left.setContentsMargins(0, 0, 0, 0)

        left.addWidget(QLabel("<b>فیلترهای تخصصی فرش</b>"))
        self.list_carpet = QListWidget()
        self.list_carpet.setMaximumHeight(140)
        self.list_carpet.itemSelectionChanged.connect(
            lambda: self.on_filter_picked(self.list_carpet))
        left.addWidget(self.list_carpet)

        left.addWidget(QLabel("<b>فیلترهای عمومی</b>"))
        self.list_general = QListWidget()
        self.list_general.itemSelectionChanged.connect(
            lambda: self.on_filter_picked(self.list_general))
        left.addWidget(self.list_general)

        splitter.addWidget(left_box)

        # ---------------- ستون چپ: پیش‌نمایش و تنظیمات ----------------
        right_box = QWidget()
        right = QVBoxLayout(right_box)
        right.setContentsMargins(0, 0, 0, 0)

        # توضیح فیلتر
        self.lbl_help = QLabel("")
        self.lbl_help.setWordWrap(True)
        self.lbl_help.setStyleSheet(
            "background:#161b22; color:#c9d1d9; padding:8px; "
            "border-radius:6px; font-size:12px;"
        )
        right.addWidget(self.lbl_help)

        # پیش‌نمایش قبل و بعد
        prev_box = QGroupBox("پیش‌نمایش")
        prev_layout = QHBoxLayout(prev_box)

        before_col = QVBoxLayout()
        before_col.addWidget(QLabel("قبل", alignment=Qt.AlignCenter))
        self.lbl_before = QLabel()
        self.lbl_before.setMinimumSize(300, 300)
        self.lbl_before.setAlignment(Qt.AlignCenter)
        self.lbl_before.setStyleSheet("background:#0d1117; border-radius:6px;")
        before_col.addWidget(self.lbl_before)
        prev_layout.addLayout(before_col)

        after_col = QVBoxLayout()
        after_col.addWidget(QLabel("بعد", alignment=Qt.AlignCenter))
        self.lbl_after = QLabel()
        self.lbl_after.setMinimumSize(300, 300)
        self.lbl_after.setAlignment(Qt.AlignCenter)
        self.lbl_after.setStyleSheet("background:#0d1117; border-radius:6px;")
        after_col.addWidget(self.lbl_after)
        prev_layout.addLayout(after_col)

        right.addWidget(prev_box)

        # اسلایدر شدت
        strength_row = QHBoxLayout()
        strength_row.addWidget(QLabel("شدت:"))
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, 100)
        self.slider.setValue(30)
        self.slider.valueChanged.connect(self.on_strength_changed)
        strength_row.addWidget(self.slider, 1)

        self.spin_strength = QSpinBox()
        self.spin_strength.setRange(0, 100)
        self.spin_strength.setValue(30)
        self.spin_strength.valueChanged.connect(self.slider.setValue)
        self.slider.valueChanged.connect(self.spin_strength.setValue)
        strength_row.addWidget(self.spin_strength)
        right.addLayout(strength_row)

        # گزینه‌ها
        self.chk_only_checked = QCheckBox(
            "نتیجه فقط از نخ‌های تیک‌خورده کارت رنگ ساخته شود"
        )
        self.chk_only_checked.setToolTip(
            "اگر روشن باشد، فیلتر اجازه ندارد از نخ‌هایی که تیک ندارند\n"
            "در نتیجه استفاده کند."
        )
        self.chk_only_checked.toggled.connect(self.on_strength_changed)
        right.addWidget(self.chk_only_checked)

        self.lbl_guard = QLabel("")
        self.lbl_guard.setWordWrap(True)
        self.lbl_guard.setStyleSheet("color:#ffd479; font-size:11px;")
        right.addWidget(self.lbl_guard)

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)          # حالت نامعین
        self.progress.setVisible(False)
        right.addWidget(self.progress)

        # دکمه‌ها
        btn_row = QHBoxLayout()
        self.btn_apply = QPushButton("✅ اعمال روی نقشه")
        self.btn_apply.setObjectName("PrimaryButton")
        self.btn_apply.clicked.connect(self.apply_filter)
        btn_row.addWidget(self.btn_apply)

        self.btn_close = QPushButton("انصراف")
        self.btn_close.clicked.connect(self.reject)
        btn_row.addWidget(self.btn_close)
        right.addLayout(btn_row)

        splitter.addWidget(right_box)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        root.addWidget(splitter)

        self.refresh_guard_note()

    # -----------------------------------------------------------------
    def populate_filters(self):
        for key in F.CARPET_FILTERS:
            it = QListWidgetItem(F.filter_title(key))
            it.setData(Qt.UserRole, key)
            self.list_carpet.addItem(it)

        for key in F.GENERAL_FILTERS:
            it = QListWidgetItem(F.filter_title(key))
            it.setData(Qt.UserRole, key)
            self.list_general.addItem(it)

        self.list_general.setCurrentRow(0)

    def on_filter_picked(self, which):
        item = which.currentItem()
        if item is None:
            return
        # انتخاب در یک فهرست، انتخاب فهرست دیگر را پاک می‌کند
        other = (self.list_general if which is self.list_carpet
                 else self.list_carpet)
        other.blockSignals(True)
        other.clearSelection()
        other.setCurrentRow(-1)
        other.blockSignals(False)

        self.current_key = item.data(Qt.UserRole)
        self.lbl_help.setText(
            f"<b>{F.filter_title(self.current_key)}</b><br>"
            f"{F.filter_help(self.current_key)}"
        )
        self.slider.blockSignals(True)
        self.slider.setValue(F.default_strength(self.current_key))
        self.slider.blockSignals(False)
        self.spin_strength.setValue(F.default_strength(self.current_key))
        self.refresh_preview()

    def on_strength_changed(self, *_):
        # به‌جای پردازش فوری، تایمر را ریست کن
        self._debounce.start()

    # -----------------------------------------------------------------
    def allowed_ids(self):
        if not self.chk_only_checked.isChecked():
            return None
        ids = sorted(self.model.get_checked_color_ids())
        return ids or None

    def refresh_guard_note(self):
        guard = getattr(self.model, "guard", None)
        if guard is None:
            self.lbl_guard.setText("")
            return
        if guard.is_restricted():
            self.lbl_guard.setText(
                f"⚠ {guard.describe()}\n"
                "فیلتر فقط روی همین ناحیه اعمال می‌شود."
            )
        else:
            self.lbl_guard.setText(
                "🔓 هیچ قفلی فعال نیست — فیلتر روی کل نقشه اعمال می‌شود."
            )

    def _to_pixmap(self, rgb: np.ndarray, box: int = 300) -> QPixmap:
        rgb = np.ascontiguousarray(rgb, dtype=np.uint8)
        h, w = rgb.shape[:2]
        img = QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888).copy()
        return QPixmap.fromImage(img).scaled(
            box, box, Qt.KeepAspectRatio, Qt.FastTransformation
        )

    def refresh_preview(self):
        try:
            lut = F.palette_lut(self.model.palette)
            mat = self.model.matrix
            h, w = mat.shape[:2]
            if max(h, w) > 320:
                import cv2
                ratio = 320.0 / max(h, w)
                mat_small = cv2.resize(
                    mat, (max(1, int(w * ratio)), max(1, int(h * ratio))),
                    interpolation=cv2.INTER_NEAREST)
            else:
                mat_small = mat

            self.lbl_before.setPixmap(self._to_pixmap(lut[mat_small]))

            after = F.preview_rgb(
                self.model, self.current_key, float(self.slider.value()),
                allowed_ids=self.allowed_ids()
            )
            self.lbl_after.setPixmap(self._to_pixmap(after))
        except Exception as e:
            self.lbl_after.setText(f"خطا در پیش‌نمایش:\n{e}")

        self.refresh_guard_note()

    # -----------------------------------------------------------------
    def apply_filter(self):
        """اجرای فیلتر نهایی در نخ جداگانه."""
        if self._thread is not None:
            return

        self.btn_apply.setEnabled(False)
        self.btn_close.setEnabled(False)
        self.progress.setVisible(True)

        self._thread = QThread(self)
        self._worker = FilterWorker(
            self.model, self.current_key,
            float(self.slider.value()), self.allowed_ids()
        )
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.finished.connect(self.on_worker_done)
        self._worker.failed.connect(self.on_worker_failed)
        self._thread.start()

    def _cleanup_thread(self):
        if self._thread is not None:
            self._thread.quit()
            self._thread.wait()
            self._thread = None
            self._worker = None
        self.progress.setVisible(False)
        self.btn_apply.setEnabled(True)
        self.btn_close.setEnabled(True)

    def on_worker_done(self, matrix):
        self._cleanup_thread()
        label = f"فیلتر {F.filter_title(self.current_key)}"
        self.filter_ready.emit(matrix, label)
        self.accept()

    def on_worker_failed(self, msg):
        self._cleanup_thread()
        QMessageBox.critical(self, "خطا در اجرای فیلتر", msg)

    def reject(self):
        if self._thread is not None:
            return          # تا نخ تمام نشده اجازه بستن نده
        super().reject()