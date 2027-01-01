# -*- coding: utf-8 -*-
"""
پنل لایه‌ها (Layers Dock) — فاز ۵
====================================
پنل کناری مدیریت لایه‌ها، شبیه فتوشاپ ولی فارسی و ساده:

    * فهرست لایه‌ها از بالا به پایین (بالاترین لایه در بالای فهرست)
    * تیک 👁 برای نمایش/مخفی کردن
    * قفل 🔒 برای جلوگیری از ویرایش اشتباهی
    * نوار شفافیت برای لایه انتخاب‌شده
    * دکمه‌های: لایه جدید، تکثیر، بالا، پایین، ادغام با زیرین، حذف
    * دوبار کلیک روی نام = تغییر نام
"""
from PySide6.QtWidgets import (
    QDockWidget, QWidget, QVBoxLayout, QHBoxLayout, QListWidget,
    QListWidgetItem, QPushButton, QLabel, QSlider, QMessageBox,
    QInputDialog, QMenu, QAbstractItemView
)
from PySide6.QtCore import Qt, Signal


class LayersDock(QDockWidget):
    """پنل مدیریت لایه‌ها."""

    layers_changed = Signal()       # نقشه عوض شد، بوم باید دوباره رسم شود
    history_changed = Signal()      # قدم تازه‌ای در تاریخچه ثبت شد

    def __init__(self, model, parent=None):
        super().__init__("لایه‌ها", parent)
        self.model = model
        self.setObjectName("LayersDock")
        self.setAllowedAreas(Qt.RightDockWidgetArea | Qt.LeftDockWidgetArea)
        self._loading = False
        self._build()
        self.refresh()

    # =================================================================
    def _build(self):
        root = QWidget()
        v = QVBoxLayout(root)
        v.setContentsMargins(6, 6, 6, 6)
        v.setSpacing(6)

        self.list = QListWidget()
        self.list.setSelectionMode(QAbstractItemView.SingleSelection)
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._context_menu)
        self.list.currentRowChanged.connect(self._on_row_changed)
        self.list.itemChanged.connect(self._on_item_changed)
        self.list.itemDoubleClicked.connect(lambda _i: self.rename_layer())
        v.addWidget(self.list, 1)

        # ---- شفافیت ----
        op = QHBoxLayout()
        op.addWidget(QLabel("شفافیت:"))
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, 100)
        self.slider.setValue(100)
        self._opacity_edit_open = False
        self.slider.valueChanged.connect(self._on_opacity)
        self.slider.sliderPressed.connect(self._begin_opacity_edit)
        self.slider.sliderReleased.connect(self._end_opacity_edit)
        op.addWidget(self.slider, 1)
        self.lbl_op = QLabel("۱۰۰٪")
        self.lbl_op.setMinimumWidth(46)
        op.addWidget(self.lbl_op)
        v.addLayout(op)

        # ---- دکمه‌ها ----
        row1 = QHBoxLayout()
        self.btn_add = self._btn("➕", "لایه جدید", self.add_layer)
        self.btn_dup = self._btn("⧉", "تکثیر لایه", self.duplicate_layer)
        self.btn_up = self._btn("▲", "انتقال به بالا", lambda: self.move_layer(+1))
        self.btn_down = self._btn("▼", "انتقال به پایین", lambda: self.move_layer(-1))
        for b in (self.btn_add, self.btn_dup, self.btn_up, self.btn_down):
            row1.addWidget(b)
        v.addLayout(row1)

        row2 = QHBoxLayout()
        self.btn_merge = self._btn("⇩ ادغام", "ادغام با لایه زیرین", self.merge_down)
        self.btn_flat = self._btn("▣ یکی‌کردن", "ادغام همه لایه‌ها در یکی", self.flatten)
        self.btn_del = self._btn("🗑", "حذف لایه", self.remove_layer)
        for b in (self.btn_merge, self.btn_flat, self.btn_del):
            row2.addWidget(b)
        v.addLayout(row2)

        self.lbl_info = QLabel("")
        self.lbl_info.setWordWrap(True)
        self.lbl_info.setStyleSheet(
            "color:#8b949e; font-size:11px; padding:3px;")
        v.addWidget(self.lbl_info)

        self.setWidget(root)

    def _btn(self, text, tip, slot):
        b = QPushButton(text)
        b.setToolTip(tip)
        b.clicked.connect(slot)
        return b

    # =================================================================
    def refresh(self):
        """بازسازی کامل فهرست از روی مدل."""
        self._loading = True
        self.list.clear()
        stack = self.model.layers
        # بالاترین لایه اول نمایش داده می‌شود (مثل فتوشاپ)
        for i in range(len(stack) - 1, -1, -1):
            layer = stack[i]
            it = QListWidgetItem(self._label_for(layer))
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if layer.visible else Qt.Unchecked)
            it.setData(Qt.UserRole, i)
            if layer.locked:
                it.setForeground(Qt.gray)
            self.list.addItem(it)

        self.list.setCurrentRow(self._row_of(stack.active_index))
        self.slider.setValue(int(round(stack.active.opacity * 100)))
        self._loading = False
        self._update_info()

    def _label_for(self, layer) -> str:
        bits = [layer.name]
        if layer.locked:
            bits.append("🔒")
        if layer.opacity < 0.999:
            bits.append(f"{int(layer.opacity * 100)}٪")
        return "  ".join(bits)

    def _row_of(self, layer_index: int) -> int:
        return len(self.model.layers) - 1 - layer_index

    def _index_of_row(self, row: int) -> int:
        if row < 0:
            return self.model.layers.active_index
        it = self.list.item(row)
        return int(it.data(Qt.UserRole)) if it else 0

    def _update_info(self):
        stack = self.model.layers
        layer = stack.active
        total = int(self.model.width) * int(self.model.height)
        n = layer.knot_count()
        pct = n / max(1, total) * 100.0
        hist = ""
        try:
            hist = " · " + self.model.history.memory_report()
        except Exception:
            pass
        self.lbl_info.setText(
            f"لایه فعال: «{layer.name}» — {n:,} گره ({pct:.1f}٪ از نقشه)"
            f" · مجموع {len(stack)} لایه{hist}"
        )

    # =================================================================
    # رویدادها
    # =================================================================
    def _on_row_changed(self, row: int):
        if self._loading or row < 0:
            return
        idx = self._index_of_row(row)
        if not self._record_layer_change(
                "تغییر لایه فعال",
                lambda: self.model.layer_set_active(idx)):
            return
        self._loading = True
        self.slider.setValue(int(round(self.model.layers.active.opacity * 100)))
        self._loading = False
        self._update_info()

    def _on_item_changed(self, item: QListWidgetItem):
        """تیک 👁 (نمایش/مخفی) خورد."""
        if self._loading:
            return
        idx = int(item.data(Qt.UserRole))
        vis = (item.checkState() == Qt.Checked)
        stack = self.model.layers
        if 0 <= idx < len(stack) and stack[idx].visible != vis:
            self._record_layer_change(
                "تغییر وضعیت نمایش لایه",
                lambda: setattr(stack[idx], "visible", vis))

    def _begin_opacity_edit(self):
        if self._loading or self._opacity_edit_open:
            return
        self.model.history.do(self.model, "تغییر شفافیت لایه")
        self._opacity_edit_open = True

    def _end_opacity_edit(self):
        if not self._opacity_edit_open:
            return
        self.model.history.commit(self.model)
        self._opacity_edit_open = False
        self.refresh()
        self.layers_changed.emit()
        self.history_changed.emit()

    def _on_opacity(self, val: int):
        if self._loading:
            return
        layer = self.model.layers.active
        if self._opacity_edit_open:
            layer.opacity = val / 100.0
        else:
            self._record_layer_change(
                "تغییر شفافیت لایه",
                lambda: setattr(layer, "opacity", val / 100.0))
        self.lbl_op.setText(f"{val}٪")
        row = self.list.currentRow()
        if row >= 0:
            self._loading = True
            self.list.item(row).setText(self._label_for(layer))
            self._loading = False

    def _record_layer_change(self, label, mutate):
        """ثبت تغییر مشخصات/انتخاب لایه به‌صورت یک عملیات Undo مستقل."""
        before_steps = self.model.history.total_steps
        before_index = self.model.history.current_index
        self.model.history.do(self.model, label)
        try:
            result = mutate()
            self.model.history.commit(self.model)
        except Exception:
            # اگر عملیات شکست خورد، pending را جمع کن تا تاریخچه نیمه‌کاره نماند.
            self.model.history.commit(self.model)
            raise
        changed = (self.model.history.total_steps != before_steps
                   or self.model.history.current_index != before_index)
        if changed:
            self.refresh()
            self.layers_changed.emit()
            self.history_changed.emit()
        return changed

    # =================================================================
    # عملیات
    # =================================================================
    def _guarded(self, fn, *args):
        """اجرای یک عملیات لایه با نمایش خطای فارسی در صورت مشکل."""
        try:
            fn(*args)
            self.model.history.commit(self.model)
        except ValueError as e:
            QMessageBox.warning(self, "امکان‌پذیر نیست", str(e))
            return False
        self.refresh()
        self.layers_changed.emit()
        self.history_changed.emit()
        return True

    def add_layer(self):
        """لایه جدید — حالا نام و محدوده کاری را از کاربر می‌پرسد."""
        from ui.dialogs.new_layer_dialog import NewLayerDialog
        import numpy as np

        h, w = self.model.matrix.shape
        sel = None
        canvas = getattr(self.parent(), "canvas", None)
        if canvas is not None:
            sel = getattr(canvas, "selection_mask", None)
        has_sel = sel is not None and bool(np.any(sel))

        dlg = NewLayerDialog(w, h, f"لایه {len(self.model.layers.layers) + 1}",
                             has_selection=has_sel, parent=self)
        if not dlg.exec():
            return
        data = dlg.result_data()

        # محدوده کاری باید پیش از commit تاریخچه روی لایه قرار بگیرد تا
        # Undo/Redo کل عملیات ایجاد لایه را با هم برگرداند.
        if data["mode"] == "selection" and has_sel:
            area = np.asarray(sel, dtype=bool)
        elif data["mode"] == "custom" and data["box"]:
            x0, y0, x1, y1 = data["box"]
            area = np.zeros((h, w), dtype=bool)
            area[y0:y1 + 1, x0:x1 + 1] = True
        else:
            area = None

        def create_layer_with_work_area():
            idx = self.model.layer_add(data["name"])
            if area is not None:
                self.model.layers[idx].work_area = area.copy()
            return idx

        self._guarded(create_layer_with_work_area)

    def duplicate_layer(self):
        self._guarded(self.model.layer_duplicate)

    def remove_layer(self):
        layer = self.model.layers.active
        if layer.knot_count() > 0:
            ans = QMessageBox.question(
                self, "حذف لایه",
                f"لایه «{layer.name}» شامل {layer.knot_count():,} گره است.\n"
                "مطمئنید حذف شود؟ (با کلید Ctrl+Z برمی‌گردد)",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if ans != QMessageBox.Yes:
                return
        self._guarded(self.model.layer_remove)

    def move_layer(self, delta: int):
        idx = self.model.layers.active_index
        self._guarded(self.model.layer_move, idx, delta)

    def merge_down(self):
        self._guarded(self.model.layer_merge_down)

    def flatten(self):
        if len(self.model.layers) <= 1:
            QMessageBox.information(self, "لایه‌ها",
                                    "نقشه فقط یک لایه دارد.")
            return
        ans = QMessageBox.question(
            self, "یکی کردن لایه‌ها",
            f"همه {len(self.model.layers)} لایه در یک لایه ادغام می‌شوند.\n"
            "ادامه می‌دهید؟ (با Ctrl+Z برمی‌گردد)",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if ans == QMessageBox.Yes:
            self._guarded(self.model.layer_flatten)

    def rename_layer(self):
        idx = self.model.layers.active_index
        cur = self.model.layers[idx].name
        name, ok = QInputDialog.getText(self, "تغییر نام لایه",
                                        "نام جدید:", text=cur)
        if ok and name.strip():
            self._record_layer_change(
                "تغییر نام لایه",
                lambda: self.model.layer_rename(idx, name))

    def toggle_lock(self):
        layer = self.model.layers.active
        locked = not layer.locked
        self._record_layer_change(
            "تغییر قفل لایه",
            lambda: setattr(layer, "locked", locked))

    # =================================================================
    def _context_menu(self, pos):
        row = self.list.indexAt(pos).row()
        if row >= 0:
            self.list.setCurrentRow(row)
        layer = self.model.layers.active

        menu = QMenu(self)
        menu.addAction("✏ تغییر نام...", self.rename_layer)
        menu.addAction("🔓 باز کردن قفل" if layer.locked else "🔒 قفل کردن",
                       self.toggle_lock)
        menu.addSeparator()
        menu.addAction("➕ لایه جدید", self.add_layer)
        menu.addAction("⧉ تکثیر لایه", self.duplicate_layer)
        menu.addSeparator()
        menu.addAction("▲ یک پله بالا", lambda: self.move_layer(+1))
        menu.addAction("▼ یک پله پایین", lambda: self.move_layer(-1))
        menu.addAction("⇩ ادغام با زیرین", self.merge_down)
        menu.addSeparator()
        menu.addAction("🗑 حذف لایه", self.remove_layer)
        menu.exec(self.list.mapToGlobal(pos))