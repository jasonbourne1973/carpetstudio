# -*- coding: utf-8 -*-
"""
پنل پیشرفته کارت رنگ و مدیریت پالت (Advanced Color Table Dock) — فاز ۱
"""
from PySide6.QtWidgets import (
    QDockWidget, QWidget, QVBoxLayout, QHBoxLayout, QTableWidget,
    QTableWidgetItem, QHeaderView, QPushButton, QCheckBox, QLineEdit,
    QComboBox, QLabel, QMessageBox, QMenu, QToolButton, QAbstractItemView,
    QInputDialog
)
from PySide6.QtGui import QColor, QBrush, QAction
from PySide6.QtCore import Qt, Signal

from ui.dialogs.edit_color_dialog import EditColorDialog, ReplaceColorDialog
from core import color_utils


# شماره ستون‌ها — برای اینکه در کد جادوی عددی نداشته باشیم
COL_CHECK, COL_ID, COL_SWATCH, COL_NAME, COL_THREAD, \
    COL_HEX, COL_HSL, COL_CMYK, COL_COUNT = range(9)


class ColorTableDock(QDockWidget):
    color_selected = Signal(int)
    palette_modified = Signal()
    mask_toggled = Signal(bool)
    # درخواست انتخاب گره‌های یک رنگ روی بوم — فاز ۲
    select_knots_requested = Signal(int)
    # درخواست روشن/خاموش کردن قفل «فقط رنگ‌های تیک‌خورده» — فاز ۲
    lock_colors_toggled = Signal(bool)

    def __init__(self, parent=None):
        super().__init__("کارت رنگ و مدیریت پالت", parent)
        self.setObjectName("ColorTableDock")   # لازم برای ذخیره چیدمان میزکار
        self.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea)

        self.model = None
        self.active_color_id = 1
        self._sort_mode = "id"
        self._sort_reverse = False
        self._filter_text = ""
        self._only_unused = False

        self.init_ui()

    # =====================================================================
    # ساخت رابط کاربری
    # =====================================================================
    def init_ui(self):
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(6)

        # ---------- ردیف دکمه‌های اصلی ----------
        tb_layout = QHBoxLayout()
        tb_layout.setSpacing(4)

        self.btn_add_color = QPushButton("➕ افزودن")
        self.btn_add_color.setToolTip("افزودن یک رنگ جدید به کارت رنگ")
        self.btn_add_color.clicked.connect(self.add_color_dialog)
        tb_layout.addWidget(self.btn_add_color)

        self.btn_edit_color = QPushButton("✏️ ویرایش")
        self.btn_edit_color.setToolTip("ویرایش رنگ، نام و جنس نخ رنگ انتخاب‌شده")
        self.btn_edit_color.clicked.connect(self.edit_selected_color)
        tb_layout.addWidget(self.btn_edit_color)

        self.btn_replace_color = QPushButton("🔄 جایگزینی")
        self.btn_replace_color.setToolTip("تبدیل همه گره‌های این رنگ به یک رنگ دیگر")
        self.btn_replace_color.clicked.connect(self.replace_selected_color)
        tb_layout.addWidget(self.btn_replace_color)

        self.btn_delete_color = QPushButton("🗑️ حذف")
        self.btn_delete_color.setToolTip("حذف رنگ از کارت رنگ (فقط اگر بی‌استفاده باشد)")
        self.btn_delete_color.clicked.connect(self.delete_selected_color)
        tb_layout.addWidget(self.btn_delete_color)

        layout.addLayout(tb_layout)

        # ---------- ردیف جست‌وجو و مرتب‌سازی ----------
        search_row = QHBoxLayout()
        search_row.setSpacing(4)

        self.edit_search = QLineEdit()
        self.edit_search.setPlaceholderText("🔍 جست‌وجو در نام، کد رنگ یا کد هگز...")
        self.edit_search.setClearButtonEnabled(True)
        self.edit_search.textChanged.connect(self.on_search_changed)
        search_row.addWidget(self.edit_search, 1)

        self.combo_sort = QComboBox()
        self.combo_sort.setToolTip("معیار مرتب‌سازی نمایش رنگ‌ها")
        for key, title in color_utils.SORT_MODES.items():
            self.combo_sort.addItem(title, key)
        self.combo_sort.currentIndexChanged.connect(self.on_sort_changed)
        search_row.addWidget(self.combo_sort)

        self.btn_sort_dir = QToolButton()
        self.btn_sort_dir.setText("↓")
        self.btn_sort_dir.setCheckable(True)
        self.btn_sort_dir.setToolTip("معکوس کردن ترتیب مرتب‌سازی")
        self.btn_sort_dir.clicked.connect(self.on_sort_dir_changed)
        search_row.addWidget(self.btn_sort_dir)

        layout.addLayout(search_row)

        # ---------- ردیف ماسک و فیلتر ----------
        mask_row = QHBoxLayout()
        mask_row.setSpacing(4)

        self.chk_mask_view = QCheckBox("👁️ هایلایت ماسک")
        self.chk_mask_view.setToolTip(
            "گره‌هایی که رنگشان تیک ندارد کم‌رنگ نمایش داده می‌شوند"
        )
        self.chk_mask_view.toggled.connect(self.mask_toggled.emit)
        mask_row.addWidget(self.chk_mask_view)

        # فاز ۲: قفل واقعی — عملیات فقط روی رنگ‌های تیک‌خورده
        self.chk_lock_colors = QCheckBox("🔒 قفل روی تیک‌ها")
        self.chk_lock_colors.setToolTip(
            "وقتی روشن است، همه ابزارها فقط گره‌هایی را تغییر می‌دهند\n"
            "که رنگشان در این جدول تیک دارد."
        )
        self.chk_lock_colors.toggled.connect(self.on_lock_colors_toggled)
        mask_row.addWidget(self.chk_lock_colors) 

        self.chk_only_unused = QCheckBox("فقط بدون استفاده")
        self.chk_only_unused.setToolTip(
            "نمایش فقط رنگ‌هایی که در هیچ گره‌ای از نقشه به کار نرفته‌اند"
        )
        self.chk_only_unused.toggled.connect(self.on_only_unused_changed)
        mask_row.addWidget(self.chk_only_unused)

        mask_row.addStretch()
        layout.addLayout(mask_row)

        # ---------- ردیف عملیات گروهی ----------
        bulk_row = QHBoxLayout()
        bulk_row.setSpacing(4)

        btn_check_all = QPushButton("☑ همه")
        btn_check_all.setToolTip("تیک زدن همه رنگ‌ها")
        btn_check_all.clicked.connect(lambda: self.set_all_checked(True))
        bulk_row.addWidget(btn_check_all)

        btn_uncheck_all = QPushButton("☐ هیچ")
        btn_uncheck_all.setToolTip("برداشتن تیک همه رنگ‌ها")
        btn_uncheck_all.clicked.connect(lambda: self.set_all_checked(False))
        bulk_row.addWidget(btn_uncheck_all)

        btn_invert = QPushButton("⇄ معکوس")
        btn_invert.setToolTip("معکوس کردن تیک همه رنگ‌ها")
        btn_invert.clicked.connect(self.invert_checked)
        bulk_row.addWidget(btn_invert)

        self.btn_purge_unused = QPushButton("🧹 پاکسازی بی‌مصرف‌ها")
        self.btn_purge_unused.setToolTip(
            "حذف یکجای همه رنگ‌هایی که در نقشه استفاده نشده‌اند"
        )
        self.btn_purge_unused.clicked.connect(self.purge_unused_colors)
        bulk_row.addWidget(self.btn_purge_unused)

        layout.addLayout(bulk_row)

        # ---------- جدول رنگ‌ها ----------
        self.table = QTableWidget()
        self.table.setColumnCount(9)
        self.table.setHorizontalHeaderLabels([
            "تیک", "کد", "رنگ", "نام رنگ", "جنس نخ",
            "HEX", "HSL", "CMYK", "تعداد گره"
        ])
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeToContents)
        header.setSectionResizeMode(COL_NAME, QHeaderView.Stretch)

        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        # انتخاب چندتایی برای عملیات گروهی
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.cellClicked.connect(self.on_cell_clicked)
        self.table.itemDoubleClicked.connect(lambda *_: self.edit_selected_color())
        self.table.itemChanged.connect(self.on_item_changed)

        # منوی راست‌کلیک
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.show_context_menu)

        layout.addWidget(self.table)

        # ---------- نوار وضعیت پایین ----------
        self.lbl_stats = QLabel("")
        self.lbl_stats.setStyleSheet("color: #8b949e; font-size: 11px;")
        layout.addWidget(self.lbl_stats)

        self.setWidget(container)

    # =====================================================================
    # مدل و بازسازی جدول
    # =====================================================================
    def set_model(self, model):
        self.model = model
        self.refresh_table()

    def _visible_palette(self) -> list:
        """پالت پس از اعمال مرتب‌سازی، جست‌وجو و فیلتر بدون‌استفاده."""
        if not self.model:
            return []

        counts = self.model.get_color_knot_counts()
        items = color_utils.sort_palette(
            self.model.palette, self._sort_mode, counts, self._sort_reverse
        )

        if self._only_unused:
            items = [p for p in items
                     if p["id"] != 0 and counts.get(p["id"], 0) == 0]

        q = self._filter_text.strip().lower()
        if q:
            def matches(p):
                if q in str(p.get("name", "")).lower():
                    return True
                if q == str(p["id"]):
                    return True
                if q in color_utils.rgb_to_hex(p["rgb"]).lower():
                    return True
                if q in str(p.get("thread", "")).lower():
                    return True
                return False
            items = [p for p in items if matches(p)]

        return items

    def refresh_table(self):
        if not self.model:
            return

        self.table.blockSignals(True)
        self.table.setRowCount(0)

        counts = self.model.get_color_knot_counts()
        total_knots = max(1, self.model.total_knots)
        visible = self._visible_palette()
        target_row = 0

        for row_idx, p in enumerate(visible):
            self.table.insertRow(row_idx)
            cid = p["id"]
            rgb = tuple(int(v) for v in p["rgb"])

            if cid == self.active_color_id:
                target_row = row_idx

            # ستون تیک
            chk_item = QTableWidgetItem()
            chk_item.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled
                              | Qt.ItemIsSelectable)
            chk_item.setCheckState(
                Qt.Checked if p.get("checked", True) else Qt.Unchecked
            )
            chk_item.setData(Qt.UserRole, cid)
            self.table.setItem(row_idx, COL_CHECK, chk_item)

            # ستون کد
            id_item = QTableWidgetItem(str(cid))
            id_item.setTextAlignment(Qt.AlignCenter)
            id_item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            self.table.setItem(row_idx, COL_ID, id_item)

            # نمونه رنگ
            color_item = QTableWidgetItem()
            color_item.setBackground(QBrush(QColor(*rgb)))
            color_item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            color_item.setToolTip(f"RGB({rgb[0]}, {rgb[1]}, {rgb[2]})")
            self.table.setItem(row_idx, COL_SWATCH, color_item)

            # نام رنگ
            name_item = QTableWidgetItem(str(p.get("name", "")))
            name_item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            self.table.setItem(row_idx, COL_NAME, name_item)

            # جنس نخ
            thread_item = QTableWidgetItem(str(p.get("thread", "")))
            thread_item.setTextAlignment(Qt.AlignCenter)
            thread_item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            self.table.setItem(row_idx, COL_THREAD, thread_item)

            # HEX
            hex_item = QTableWidgetItem(color_utils.rgb_to_hex(rgb))
            hex_item.setTextAlignment(Qt.AlignCenter)
            hex_item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            self.table.setItem(row_idx, COL_HEX, hex_item)

            # HSL
            h, s, l = color_utils.rgb_to_hsl(rgb)
            hsl_item = QTableWidgetItem(f"{h}° {s}% {l}%")
            hsl_item.setTextAlignment(Qt.AlignCenter)
            hsl_item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            hsl_item.setToolTip("رنگ‌مایه / اشباع / روشنایی")
            self.table.setItem(row_idx, COL_HSL, hsl_item)

            # CMYK
            cy, mg, ye, kk = color_utils.rgb_to_cmyk(rgb)
            cmyk_item = QTableWidgetItem(f"{cy} {mg} {ye} {kk}")
            cmyk_item.setTextAlignment(Qt.AlignCenter)
            cmyk_item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            cmyk_item.setToolTip("درصد فیروزه‌ای / ارغوانی / زرد / مشکی برای چاپ")
            self.table.setItem(row_idx, COL_CMYK, cmyk_item)

            # تعداد گره
            knot_count = counts.get(cid, 0)
            pct = (knot_count / total_knots) * 100.0
            count_item = QTableWidgetItem(f"{knot_count:,} ({pct:.1f}%)")
            count_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            count_item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            if knot_count == 0 and cid != 0:
                # رنگ‌های بی‌مصرف را کم‌رنگ نشان بده
                gray = QBrush(QColor("#8b949e"))
                for col in (COL_ID, COL_NAME, COL_THREAD, COL_HEX,
                            COL_HSL, COL_CMYK):
                    self.table.item(row_idx, col).setForeground(gray)
                count_item.setForeground(gray)
                count_item.setText("بدون استفاده")
            self.table.setItem(row_idx, COL_COUNT, count_item)

        self.table.blockSignals(False)

        if self.table.rowCount() > 0:
            self.table.setCurrentCell(target_row, COL_ID)

        self._update_stats(counts, len(visible))

    def _update_stats(self, counts: dict, visible_count: int):
        """به‌روزرسانی نوار وضعیت پایین پنل."""
        if not self.model:
            return
        total = len(self.model.palette)
        used = sum(1 for p in self.model.palette if counts.get(p["id"], 0) > 0)
        unused = total - used
        checked = len(self.model.get_checked_color_ids())

        txt = (f"نمایش {visible_count} از {total} رنگ  |  "
               f"به‌کاررفته: {used}  |  بدون استفاده: {unused}  |  "
               f"تیک‌خورده: {checked}")
        self.lbl_stats.setText(txt)

    # =====================================================================
    # جست‌وجو، مرتب‌سازی و فیلتر
    # =====================================================================
    def on_search_changed(self, text: str):
        self._filter_text = text or ""
        self.refresh_table()

    def on_sort_changed(self, _index: int):
        self._sort_mode = self.combo_sort.currentData() or "id"
        self.refresh_table()

    def on_sort_dir_changed(self):
        self._sort_reverse = self.btn_sort_dir.isChecked()
        self.btn_sort_dir.setText("↑" if self._sort_reverse else "↓")
        self.refresh_table()

    def on_only_unused_changed(self, checked: bool):
        self._only_unused = bool(checked)
        self.refresh_table()

    # =====================================================================
    # انتخاب و تیک
    # =====================================================================
    def on_cell_clicked(self, row: int, column: int):
        id_item = self.table.item(row, COL_ID)
        if id_item:
            color_id = int(id_item.text())
            self.active_color_id = color_id
            self.color_selected.emit(color_id)

    def select_color_by_id(self, color_id: int):
        self.active_color_id = color_id
        for r in range(self.table.rowCount()):
            item = self.table.item(r, COL_ID)
            if item and int(item.text()) == color_id:
                self.table.setCurrentCell(r, COL_ID)
                break

    def on_item_changed(self, item):
        if item.column() == COL_CHECK:
            color_id = item.data(Qt.UserRole)
            is_checked = (item.checkState() == Qt.Checked)
            self.model.set_color_checked(color_id, is_checked)
            self._update_stats(self.model.get_color_knot_counts(),
                               self.table.rowCount())
            self.palette_modified.emit()

    def get_selected_color_id(self):
        """شناسه رنگ ردیف جاری."""
        row = self.table.currentRow()
        if row < 0:
            rows = self.table.selectionModel().selectedRows()
            if rows:
                row = rows[0].row()
        if row >= 0:
            item = self.table.item(row, COL_ID)
            if item:
                return int(item.text())
        return None

    def get_selected_color_ids(self) -> list:
        """شناسه همه رنگ‌های انتخاب‌شده (برای عملیات گروهی)."""
        ids = []
        for idx in self.table.selectionModel().selectedRows():
            item = self.table.item(idx.row(), COL_ID)
            if item:
                ids.append(int(item.text()))
        if not ids:
            one = self.get_selected_color_id()
            if one is not None:
                ids = [one]
        return ids

    def set_all_checked(self, checked: bool):
        """تیک زدن یا برداشتن تیک همه رنگ‌های قابل مشاهده."""
        if not self.model:
            return
        for p in self._visible_palette():
            self.model.set_color_checked(p["id"], checked)
        self.refresh_table()
        self.palette_modified.emit()

    def invert_checked(self):
        """معکوس کردن وضعیت تیک همه رنگ‌های قابل مشاهده."""
        if not self.model:
            return
        for p in self._visible_palette():
            self.model.set_color_checked(p["id"], not p.get("checked", True))
        self.refresh_table()
        self.palette_modified.emit()

    def _set_checked_only(self, ids: list):
        """فقط رنگ‌های داده‌شده تیک بخورند و بقیه تیکشان برداشته شود."""
        if not self.model:
            return
        target = set(ids)
        for p in self.model.palette:
            self.model.set_color_checked(p["id"], p["id"] in target)
        self.refresh_table()
        self.palette_modified.emit()

    # =====================================================================
    # منوی راست‌کلیک
    # =====================================================================
    def show_context_menu(self, pos):
        if not self.model:
            return
        item = self.table.itemAt(pos)
        if item is None:
            return

        row = item.row()
        id_item = self.table.item(row, COL_ID)
        if id_item is None:
            return
        color_id = int(id_item.text())
        p = self.model.get_color_by_id(color_id)
        if p is None:
            return

        selected_ids = self.get_selected_color_ids()
        multi = len(selected_ids) > 1

        menu = QMenu(self)

        act_activate = menu.addAction("🖌️ انتخاب به‌عنوان رنگ فعال قلم")
        act_activate.triggered.connect(lambda: self._activate(color_id))

        menu.addSeparator()

        act_only_this = menu.addAction("👁️ فقط این رنگ تیک بخورد (ماسک)")
        act_only_this.triggered.connect(lambda: self._set_checked_only([color_id]))

        if multi:
            act_only_sel = menu.addAction(
                f"👁️ فقط این {len(selected_ids)} رنگ تیک بخورند"
            )
            act_only_sel.triggered.connect(
                lambda: self._set_checked_only(selected_ids)
            )

        act_check_sel = menu.addAction("☑ تیک زدن انتخاب‌شده‌ها")
        act_check_sel.triggered.connect(
            lambda: self._bulk_check(selected_ids, True)
        )
        act_uncheck_sel = menu.addAction("☐ برداشتن تیک انتخاب‌شده‌ها")
        act_uncheck_sel.triggered.connect(
            lambda: self._bulk_check(selected_ids, False)
        )

        menu.addSeparator()

        act_isolate = menu.addAction("🔒 فقط روی این رنگ کار کن (قفل ویرایش)")
        act_isolate.triggered.connect(lambda: self.isolate_and_lock(color_id))

        act_sel_knots = menu.addAction("⬚ انتخاب همه گره‌های این رنگ روی نقشه")
        act_sel_knots.triggered.connect(
            lambda: self.select_knots_requested.emit(color_id)
        )

        menu.addSeparator()
        
        act_similar = menu.addAction("🎯 انتخاب رنگ‌های مشابه این رنگ...")
        act_similar.triggered.connect(lambda: self.select_similar_colors(color_id))

        act_copy_hex = menu.addAction(
            f"📋 کپی کد هگز ({color_utils.rgb_to_hex(p['rgb'])})"
        )
        act_copy_hex.triggered.connect(lambda: self._copy_hex(p))

        menu.addSeparator()

        act_edit = menu.addAction("✏️ ویرایش رنگ...")
        act_edit.triggered.connect(lambda: self._edit_by_id(color_id))

        act_replace = menu.addAction("🔄 جایگزینی با رنگ دیگر...")
        act_replace.triggered.connect(lambda: self._replace_by_id(color_id))

        act_usage = menu.addAction("📊 گزارش مصرف این رنگ")
        act_usage.triggered.connect(lambda: self.show_color_usage(color_id))

        menu.addSeparator()

        act_delete = menu.addAction("🗑️ حذف از کارت رنگ")
        act_delete.triggered.connect(lambda: self._delete_by_id(color_id))

        if color_id == 0:
            act_replace.setEnabled(False)
            act_delete.setEnabled(False)

        menu.exec(self.table.viewport().mapToGlobal(pos))

    def _activate(self, color_id: int):
        self.active_color_id = color_id
        self.select_color_by_id(color_id)
        self.color_selected.emit(color_id)

    def _bulk_check(self, ids: list, checked: bool):
        for cid in ids:
            self.model.set_color_checked(cid, checked)
        self.refresh_table()
        self.palette_modified.emit()

    def _copy_hex(self, p):
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(color_utils.rgb_to_hex(p["rgb"]))
        w = self.window()
        if hasattr(w, "statusBar"):
            w.statusBar().showMessage(
                f"کد هگز «{p.get('name','')}» در حافظه کپی شد.", 3000
            )

    # =====================================================================
    # فاز ۲: قفل ویرایش
    # =====================================================================
    def on_lock_colors_toggled(self, checked: bool):
        self.lock_colors_toggled.emit(bool(checked))

    def set_lock_checkbox(self, checked: bool):
        """همگام‌سازی تیک قفل با منوی اصلی (بدون ایجاد حلقه سیگنال)."""
        self.chk_lock_colors.blockSignals(True)
        self.chk_lock_colors.setChecked(bool(checked))
        self.chk_lock_colors.blockSignals(False)

    def isolate_and_lock(self, color_id: int):
        """فقط این رنگ تیک بخورد و قفل ویرایش هم روشن شود.

        نتیجه: از این لحظه هر ابزاری فقط روی گره‌های همین رنگ اثر می‌گذارد.
        """
        self._set_checked_only([color_id])
        self.chk_lock_colors.setChecked(True)
        p = self.model.get_color_by_id(color_id)
        w = self.window()
        if hasattr(w, "statusBar"):
            w.statusBar().showMessage(
                f"🔒 ویرایش قفل شد روی رنگ «{p.get('name','') if p else color_id}».",
                5000
            )
    # =====================================================================
    # رنگ‌های مشابه و گزارش مصرف
    # =====================================================================
    def select_similar_colors(self, color_id: int):
        """پیدا کردن رنگ‌های نزدیک از نظر دیداری و تیک‌زدن آن‌ها."""
        p = self.model.get_color_by_id(color_id)
        if p is None:
            return

        threshold, ok = QInputDialog.getDouble(
            self, "انتخاب رنگ‌های مشابه",
            "حد تشابه (عدد کوچک‌تر یعنی سخت‌گیرانه‌تر):\n"
            "زیر ۲ = تقریباً یکسان   |   ۵ تا ۱۵ = نزدیک   |   بالای ۳۰ = متفاوت",
            12.0, 0.5, 100.0, 1
        )
        if not ok:
            return

        similar = color_utils.find_similar_colors(
            self.model.palette, p["rgb"], threshold, exclude_id=None
        )
        if len(similar) <= 1:
            QMessageBox.information(
                self, "رنگ مشابه",
                f"هیچ رنگ دیگری با حد تشابه {threshold} نزدیک «{p.get('name','')}» نبود."
            )
            return

        ids = [cid for cid, _d in similar]
        self._set_checked_only(ids)

        lines = []
        for cid, d in similar[:12]:
            q = self.model.get_color_by_id(cid)
            nm = q.get("name", "") if q else ""
            lines.append(f"  • کد {cid} — {nm}   (فاصله {d})")
        more = f"\n... و {len(similar) - 12} رنگ دیگر" if len(similar) > 12 else ""

        QMessageBox.information(
            self, "رنگ‌های مشابه پیدا شد",
            f"{len(similar)} رنگ نزدیک به «{p.get('name','')}» پیدا شد و تیک خورد:\n\n"
            + "\n".join(lines) + more
        )

    def show_color_usage(self, color_id: int):
        """گزارش کوتاه مصرف یک رنگ در نقشه."""
        p = self.model.get_color_by_id(color_id)
        if p is None:
            return
        counts = self.model.get_color_knot_counts()
        n = counts.get(color_id, 0)
        total = max(1, self.model.total_knots)
        pct = n / total * 100.0
        rgb = tuple(int(v) for v in p["rgb"])
        h, s, l = color_utils.rgb_to_hsl(rgb)
        cy, mg, ye, kk = color_utils.rgb_to_cmyk(rgb)

        QMessageBox.information(
            self, f"گزارش رنگ «{p.get('name','')}»",
            f"<div dir='rtl'>"
            f"<b>کد رنگ:</b> {color_id}<br>"
            f"<b>جنس نخ:</b> {p.get('thread','-')}<br>"
            f"<b>RGB:</b> {rgb[0]}, {rgb[1]}, {rgb[2]}<br>"
            f"<b>HEX:</b> {color_utils.rgb_to_hex(rgb)}<br>"
            f"<b>HSL:</b> {h}° / {s}% / {l}%<br>"
            f"<b>CMYK:</b> {cy}% / {mg}% / {ye}% / {kk}%<br><br>"
            f"<b>تعداد گره:</b> {n:,} گره<br>"
            f"<b>سهم از نقشه:</b> {pct:.2f}٪<br>"
            f"<b>معادل مقاط:</b> {n / max(1, self.model.knot_per_maghat):.2f}"
            f"</div>"
        )

    # =====================================================================
    # افزودن، ویرایش، جایگزینی و حذف
    # =====================================================================
    def add_color_dialog(self):
        dlg = EditColorDialog(parent=self)
        if dlg.exec():
            data = dlg.get_data()
            self.model.history.do(self.model, "افزودن رنگ جدید")
            new_id = self.model.add_color(data["rgb"], data["name"], data["thread"])
            if new_id is None:
                QMessageBox.warning(
                    self, "پالت پر است",
                    "حداکثر ۲۵۶ رنگ در پالت جا می‌شود. "
                    "اول یک رنگ بلااستفاده را حذف کنید."
                )
                return
            self.active_color_id = new_id
            self.refresh_table()
            self.color_selected.emit(new_id)
            self.palette_modified.emit()

    def edit_selected_color(self):
        color_id = self.get_selected_color_id()
        if color_id is None:
            QMessageBox.warning(self, "انتخاب رنگ",
                                "لطفاً ابتدا یک رنگ را از جدول انتخاب کنید.")
            return
        self._edit_by_id(color_id)

    def _edit_by_id(self, color_id: int):
        p = self.model.get_color_by_id(color_id)
        if not p:
            return
        dlg = EditColorDialog(color_data=p, parent=self)
        if dlg.exec():
            data = dlg.get_data()
            self.model.history.do(self.model, "ویرایش مشخصات رنگ")
            self.model.update_color(color_id, data["rgb"],
                                    data["name"], data["thread"])
            self.refresh_table()
            self.palette_modified.emit()

    def replace_selected_color(self):
        color_id = self.get_selected_color_id()
        if color_id is None:
            QMessageBox.warning(self, "انتخاب رنگ",
                                "لطفاً ابتدا یک رنگ را از جدول انتخاب کنید.")
            return
        self._replace_by_id(color_id)

    def _replace_by_id(self, color_id: int):
        if color_id == 0:
            QMessageBox.warning(
                self, "رنگ محافظت‌شده",
                "رنگ زمینه (کد ۰) یعنی «گره خالی» و قابل جایگزینی یا حذف نیست."
            )
            return
        if len(self.model.palette) <= 1:
            QMessageBox.warning(self, "خطا",
                                "حداقل باید دو رنگ در پالت وجود داشته باشد.")
            return

        # پنجره حالا خودش پیش‌نمایش زنده (قبل/بعد) و آمار را نشان می‌دهد،
        # پس دیگر لازم نیست بعد از بستن آن دوباره سؤال تأیید بپرسیم.
        dlg = ReplaceColorDialog(self.model.palette, color_id,
                                 parent=self, model=self.model)
        if not dlg.exec():
            return

        data = dlg.get_replacement_data()
        target_id = data["target_color_id"]
        src = self.model.get_color_by_id(color_id)
        dst = self.model.get_color_by_id(target_id)
        if src is None or dst is None:
            return

        if data.get("only_region"):
            # فقط داخل محدوده انتخاب‌شده؛ رنگ از پالت حذف نمی‌شود
            changed = self.model.replace_color_masked(
                old_color_id=color_id, new_color_id=target_id,
                selection_only=True)
            if changed == 0:
                QMessageBox.information(
                    self, "تغییری انجام نشد",
                    "این رنگ در محدوده انتخاب‌شده استفاده نشده بود.")
                return
        else:
            self.model.replace_color(
                old_color_id=color_id,
                new_color_id=target_id,
                delete_from_palette=data["delete_from_palette"]
            )
        if self.active_color_id == color_id:
            self.active_color_id = target_id
            self.color_selected.emit(target_id)
        self.refresh_table()
        self.palette_modified.emit()

    def delete_selected_color(self):
        color_id = self.get_selected_color_id()
        if color_id is None:
            QMessageBox.warning(self, "انتخاب رنگ",
                                "لطفاً ابتدا یک رنگ را از جدول انتخاب کنید.")
            return
        self._delete_by_id(color_id)

    def _delete_by_id(self, color_id: int):
        if color_id == 0:
            QMessageBox.warning(
                self, "رنگ محافظت‌شده",
                "رنگ زمینه (کد ۰) یعنی «گره خالی» و قابل حذف نیست."
            )
            return

        p = self.model.get_color_by_id(color_id)
        if not p:
            return

        used = self.model.count_color_usage(color_id)
        if used > 0:
            ask = QMessageBox.question(
                self, "رنگ در حال استفاده است",
                f"«{p['name']}» در {used:,} گره به کار رفته و بدون جایگزینی حذف نمی‌شود.\n"
                "می‌خواهید اول آن را با رنگ دیگری جایگزین کنید؟",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No
            )
            if ask == QMessageBox.Yes:
                self._replace_by_id(color_id)
            return

        ask = QMessageBox.question(
            self, "حذف رنگ",
            f"«{p['name']}» (کد {color_id}) برای همیشه از پالت حذف شود؟",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if ask != QMessageBox.Yes:
            return

        self.model.history.do(self.model, "حذف رنگ از پالت")
        self.model.remove_color(color_id)
        if self.active_color_id == color_id:
            self.active_color_id = 0
            self.color_selected.emit(0)
        self.refresh_table()
        self.palette_modified.emit()

    def purge_unused_colors(self):
        """حذف یکجای همه رنگ‌هایی که در نقشه استفاده نشده‌اند."""
        if not self.model:
            return

        counts = self.model.get_color_knot_counts()
        unused = color_utils.unused_color_ids(self.model.palette, counts)

        if not unused:
            QMessageBox.information(
                self, "پاکسازی کارت رنگ",
                "همه رنگ‌های کارت رنگ در نقشه استفاده شده‌اند؛ چیزی برای حذف نیست."
            )
            return

        names = []
        for cid in unused[:15]:
            q = self.model.get_color_by_id(cid)
            names.append(f"  • کد {cid} — {q.get('name','') if q else ''}")
        more = f"\n... و {len(unused) - 15} رنگ دیگر" if len(unused) > 15 else ""

        ask = QMessageBox.question(
            self, "پاکسازی رنگ‌های بی‌مصرف",
            f"{len(unused)} رنگ در هیچ گره‌ای استفاده نشده‌اند:\n\n"
            + "\n".join(names) + more +
            "\n\nهمه آن‌ها از کارت رنگ حذف شوند؟\n"
            "(این عملیات با واگرد قابل برگشت است)",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if ask != QMessageBox.Yes:
            return

        self.model.history.do(self.model, f"پاکسازی {len(unused)} رنگ بی‌مصرف")
        for cid in unused:
            self.model.remove_color(cid)

        if self.active_color_id in unused:
            self.active_color_id = 0
            self.color_selected.emit(0)

        self.refresh_table()
        self.palette_modified.emit()

        w = self.window()
        if hasattr(w, "statusBar"):
            w.statusBar().showMessage(
                f"{len(unused)} رنگ بی‌مصرف از کارت رنگ حذف شد.", 5000
            )