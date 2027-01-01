"""
دیالوگ‌های مدیریت رنگ (افزودن، ویرایش و جایگزینی رنگ در پالت)
"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
    QLineEdit, QComboBox, QPushButton, QColorDialog, QCheckBox,
    QRadioButton, QButtonGroup, QFrame, QGroupBox
)
from PySide6.QtGui import QColor, QImage, QPixmap
from PySide6.QtCore import Qt

class EditColorDialog(QDialog):
    def __init__(self, color_data=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("ویرایش مشخصات رنگ" if color_data else "افزودن رنگ جدید")
        self.setMinimumWidth(380)
        self.setLayoutDirection(Qt.RightToLeft)

        if color_data:
            self.selected_rgb = color_data["rgb"]
            self.init_name = color_data["name"]
            self.init_thread = color_data["thread"]
        else:
            self.selected_rgb = (200, 50, 50)
            self.init_name = "رنگ جدید"
            self.init_thread = "معمولی"

        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        grid = QGridLayout()
        grid.setSpacing(10)

        grid.addWidget(QLabel("نام رنگ:"), 0, 0)
        self.name_edit = QLineEdit(self.init_name)
        grid.addWidget(self.name_edit, 0, 1)

        grid.addWidget(QLabel("جنس نخ:"), 1, 0)
        self.thread_combo = QComboBox()
        self.thread_combo.addItems(["معمولی", "ابریشم", "گلیم", "گل‌ابریشم", "مرینوس", "پنبه"])
        self.thread_combo.setCurrentText(self.init_thread)
        grid.addWidget(self.thread_combo, 1, 1)

        grid.addWidget(QLabel("نمونه رنگ:"), 2, 0)
        color_row = QHBoxLayout()
        
        self.btn_color_preview = QPushButton()
        self.btn_color_preview.setFixedSize(45, 30)
        self.update_color_preview()
        self.btn_color_preview.clicked.connect(self.choose_rgb)
        color_row.addWidget(self.btn_color_preview)

        self.lbl_rgb_code = QLabel()
        self.update_rgb_label()
        color_row.addWidget(self.lbl_rgb_code)
        color_row.addStretch()

        grid.addLayout(color_row, 2, 1)
        layout.addLayout(grid)

        btn_layout = QHBoxLayout()
        self.btn_ok = QPushButton("تایید")
        self.btn_ok.setObjectName("PrimaryButton")
        self.btn_ok.clicked.connect(self.accept)

        self.btn_cancel = QPushButton("انصراف")
        self.btn_cancel.clicked.connect(self.reject)

        btn_layout.addWidget(self.btn_ok)
        btn_layout.addWidget(self.btn_cancel)
        layout.addLayout(btn_layout)

    def choose_rgb(self):
        cur_qcolor = QColor(*self.selected_rgb)
        chosen = QColorDialog.getColor(cur_qcolor, self, "انتخاب رنگ پالت")
        if chosen.isValid():
            self.selected_rgb = (chosen.red(), chosen.green(), chosen.blue())
            self.update_color_preview()
            self.update_rgb_label()

    def update_color_preview(self):
        r, g, b = self.selected_rgb
        self.btn_color_preview.setStyleSheet(f"background-color: rgb({r},{g},{b}); border: 1px solid #777; border-radius: 4px;")

    def update_rgb_label(self):
        r, g, b = self.selected_rgb
        self.lbl_rgb_code.setText(f"RGB: ({r}, {g}, {b})")

    def get_data(self):
        return {
            "name": self.name_edit.text().strip() or "بدون نام",
            "thread": self.thread_combo.currentText(),
            "rgb": self.selected_rgb
        }


class ReplaceColorDialog(QDialog):
    """پنجره جایگزینی رنگ، همراه با پیش‌نمایش زنده (بند ۱۸ مدیر پروژه).

    قبلاً کاربر فقط رنگ مقصد را انتخاب می‌کرد و تا وقتی تأیید نمی‌کرد
    نمی‌دانست نتیجه چه شکلی می‌شود. حالا:
      * تصویر کوچکی از نقشه، قبل و بعد از تغییر، کنار هم نشان داده می‌شود
      * تعداد و درصد گره‌های متأثر زنده به‌روز می‌شود
      * اگر دو رنگ خیلی نزدیک باشند هشدار داده می‌شود
      * می‌توان تغییر را فقط به محدوده انتخاب‌شده محدود کرد
    """

    def __init__(self, palette, current_color_id, parent=None, model=None):
        super().__init__(parent)
        self.setWindowTitle("حذف و جایگزینی رنگ")
        self.setMinimumWidth(560)
        self.setLayoutDirection(Qt.RightToLeft)

        self.palette = palette
        self.current_color_id = current_color_id
        self.model = model          # اختیاری؛ اگر داده شود پیش‌نمایش فعال می‌شود

        self.init_ui()
        self.update_preview()

    # ------------------------------------------------------------------
    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        current_color = next(
            (p for p in self.palette if p["id"] == self.current_color_id), None)
        nm = current_color.get("name", "") if current_color else ""
        layout.addWidget(QLabel(
            f"رنگ در حال حذف: <b>کد {self.current_color_id} - {nm}</b>"))

        layout.addWidget(QLabel("رنگ جدید برای جایگزینی گره‌ها:"))
        self.combo_target = QComboBox()
        for p in self.palette:
            if p["id"] != self.current_color_id:
                self.combo_target.addItem(
                    f"کد {p['id']}: {p['name']} ({p.get('thread','')})", p["id"])
        self.combo_target.currentIndexChanged.connect(self.update_preview)
        layout.addWidget(self.combo_target)

        # ---------------- محدوده اعمال ----------------
        box_scope = QGroupBox("این تغییر کجا اعمال شود؟")
        sl = QVBoxLayout(box_scope)
        self.rb_all = QRadioButton("کل نقشه")
        self.rb_sel = QRadioButton("فقط داخل محدوده انتخاب‌شده")
        self.rb_all.setChecked(True)
        self.grp_scope = QButtonGroup(self)
        self.grp_scope.addButton(self.rb_all)
        self.grp_scope.addButton(self.rb_sel)
        self.rb_all.toggled.connect(self.update_preview)
        sl.addWidget(self.rb_all)
        sl.addWidget(self.rb_sel)
        # اگر محدوده‌ای فعال نیست، گزینه دوم بی‌معناست
        if not self._has_region():
            self.rb_sel.setEnabled(False)
            self.rb_sel.setToolTip("در حال حاضر هیچ محدوده‌ای انتخاب نشده است.")
        layout.addWidget(box_scope)

        # ---------------- پیش‌نمایش ----------------
        self.box_prev = QGroupBox("پیش‌نمایش نتیجه")
        pl = QVBoxLayout(self.box_prev)

        row = QHBoxLayout()
        self.lbl_before = QLabel()
        self.lbl_after = QLabel()
        for lb, cap in ((self.lbl_before, "قبل"), (self.lbl_after, "بعد")):
            col = QVBoxLayout()
            cl = QLabel(cap)
            cl.setAlignment(Qt.AlignCenter)
            lb.setAlignment(Qt.AlignCenter)
            lb.setMinimumSize(210, 150)
            lb.setFrameShape(QFrame.StyledPanel) if hasattr(lb, "setFrameShape") else None
            lb.setStyleSheet("border:1px solid #555; background:#1e1e1e;")
            col.addWidget(cl)
            col.addWidget(lb)
            row.addLayout(col)
        pl.addLayout(row)

        self.lbl_stats = QLabel()
        self.lbl_stats.setWordWrap(True)
        self.lbl_stats.setTextFormat(Qt.RichText)
        pl.addWidget(self.lbl_stats)
        layout.addWidget(self.box_prev)

        if self.model is None:
            self.box_prev.setVisible(False)

        self.chk_delete_palette = QCheckBox(
            "این رنگ به‌طور کامل از کارت رنگ نیز حذف شود")
        self.chk_delete_palette.setChecked(True)
        layout.addWidget(self.chk_delete_palette)
        # حذف از پالت وقتی فقط بخشی از نقشه عوض می‌شود خطرناک است
        self.rb_sel.toggled.connect(self._sync_delete_option)

        btn_layout = QHBoxLayout()
        self.btn_replace = QPushButton("جایگزینی گره‌ها")
        self.btn_replace.setObjectName("PrimaryButton")
        self.btn_replace.clicked.connect(self.accept)
        self.btn_cancel = QPushButton("انصراف")
        self.btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(self.btn_replace)
        btn_layout.addWidget(self.btn_cancel)
        layout.addLayout(btn_layout)

    # ------------------------------------------------------------------
    def _has_region(self) -> bool:
        try:
            return self.model is not None and \
                self.model.guard.active_mask() is not None
        except Exception:
            return False

    def _sync_delete_option(self, only_region: bool):
        if only_region:
            self.chk_delete_palette.setChecked(False)
            self.chk_delete_palette.setEnabled(False)
            self.chk_delete_palette.setToolTip(
                "وقتی تغییر فقط در یک محدوده اعمال می‌شود، رنگ هنوز جای دیگری\n"
                "استفاده می‌شود و نباید از کارت رنگ حذف شود.")
        else:
            self.chk_delete_palette.setEnabled(True)
            self.chk_delete_palette.setToolTip("")

    # ------------------------------------------------------------------
    def _thumb(self, matrix, lut, max_px=210):
        """ساخت تصویر کوچک از ماتریس با جدول رنگ داده‌شده."""
        import numpy as np
        h, w = matrix.shape
        step = max(1, int(max(h, w) / max_px) + (1 if max(h, w) % max_px else 0))
        small = matrix[::step, ::step]
        rgb = lut[np.clip(small, 0, len(lut) - 1)].astype("uint8")
        rgb = np.ascontiguousarray(rgb)
        hh, ww, _ = rgb.shape
        img = QImage(rgb.data, ww, hh, ww * 3, QImage.Format_RGB888).copy()
        return QPixmap.fromImage(img).scaled(
            max_px, 150, Qt.KeepAspectRatio, Qt.FastTransformation)

    def _lut(self, override=None):
        import numpy as np
        n = max((p["id"] for p in self.palette), default=0) + 1
        lut = np.zeros((max(n, 1), 3), dtype="uint8")
        for p in self.palette:
            lut[p["id"]] = p["rgb"]
        if override:
            src, dst_rgb = override
            lut[src] = dst_rgb
        return lut

    def update_preview(self):
        if self.model is None:
            return
        try:
            import numpy as np
            # composite_matrix در این مدل یک property است، نه متد
            mat = getattr(self.model, "composite_matrix", None)
            if mat is None:
                mat = self.model.matrix
            if callable(mat):          # سازگاری با نسخه‌های احتمالی متدی
                mat = mat()
            target_id = self.combo_target.currentData()
            dst = next((p for p in self.palette if p["id"] == target_id), None)
            src = next((p for p in self.palette
                        if p["id"] == self.current_color_id), None)
            if dst is None or src is None:
                return

            hit = (mat == self.current_color_id)
            if self.rb_sel.isChecked():
                m = self.model.guard.active_mask()
                if m is not None:
                    hit = hit & m
            affected = int(np.count_nonzero(hit))
            total = int(mat.size) or 1

            self.lbl_before.setPixmap(self._thumb(mat, self._lut()))
            after = mat.copy()
            after[hit] = target_id
            self.lbl_after.setPixmap(self._thumb(after, self._lut()))

            try:
                from core import color_utils
                diff = color_utils.delta_e(src["rgb"], dst["rgb"])
            except Exception:
                diff = 0.0

            warn = ""
            if affected == 0:
                warn = ("<br><span style='color:#f85149'>⚠ هیچ گره‌ای تغییر "
                        "نمی‌کند — این رنگ در محدوده انتخابی استفاده نشده.</span>")
            elif diff < 3:
                warn = ("<br><span style='color:#d29922'>⚠ این دو رنگ تقریباً "
                        "یکسان‌اند و تغییر به‌سختی دیده می‌شود.</span>")

            self.lbl_stats.setText(
                f"<div dir='rtl'><b>{affected:,} گره</b> "
                f"({affected / total * 100:.2f}٪ از نقشه) تغییر می‌کند."
                f"<br>فاصله دیداری دو رنگ: <b>{diff:.1f}</b>{warn}</div>")
            self.btn_replace.setEnabled(affected > 0)
        except Exception as e:
            self.lbl_stats.setText(f"پیش‌نمایش در دسترس نیست: {e}")

    # ------------------------------------------------------------------
    def get_replacement_data(self):
        return {
            "target_color_id": self.combo_target.currentData(),
            "delete_from_palette": self.chk_delete_palette.isChecked(),
            "only_region": self.rb_sel.isChecked(),
        }
