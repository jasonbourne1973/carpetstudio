"""
پنجره اصلی نرم‌افزار طراحی فرش (Main Window) - پیاده‌سازی کامل و تعاملی ابزارها، نوار وضعیت، پیش‌نمایش رنگ فعال و خروجی‌ها
"""
import os
import numpy as np
from PySide6.QtWidgets import (
    QMainWindow, QToolBar, QDockWidget, QPushButton, QToolButton, QButtonGroup,
    QLabel, QSpinBox, QFrame, QFileDialog, QMessageBox, QApplication, QMenu
)
from PySide6.QtGui import QAction, QActionGroup, QKeySequence, QDragEnterEvent, QDropEvent, QColor
from PySide6.QtCore import Qt, QSize, QTimer, QSettings

from core.carpet_model import CarpetModel
from core.tools import ToolType
from core.color_quantizer import ColorProcessingEngine
from core.export_engine import ExportEngine
from core import project_io
from ui.canvas import KnotCanvas
from ui.color_table_dock import ColorTableDock
from ui.history_dock import HistoryDock
from ui.layers_dock import LayersDock          # فاز ۵
from ui.dialogs.new_carpet_dialog import NewCarpetDialog
from ui.dialogs.perspective_dialog import PerspectiveDialog
from ui.dialogs.text_tool_dialog import TextToolDialog
from ui.dialogs.reference_image_dialog import ReferenceImageDock
from ui.dialogs.quantize_dialog import QuantizeDialog
from ui.dialogs.gradient_studio_dialog import GradientStudioDialog
from ui.dialogs.speckle_dialog import SpeckleDialog
from ui.dialogs.reverse_coding_dialog import ReverseCodingDialog
from ui.dialogs.customer_report_dialog import CustomerReportDialog
from ui.dialogs.print_studio_dialog import PrintStudioDialog
from ui.dialogs.filter_studio_dialog import FilterStudioDialog
from ui.dialogs.export_dialogs import (
    CheckeredPdfDialog, CodingPdfDialog, PngExportDialog
)
from ui.theme import DARK_THEME_QSS

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("CarpetStudio - نرم‌افزار تخصصی طراحی و نقشه‌سازی فرش")
        self.resize(1440, 900)
        self.setLayoutDirection(Qt.RightToLeft)
        self.setAcceptDrops(True)

        self.setStyleSheet(DARK_THEME_QSS)

        # --- فاز ۱: وضعیت پروژه و تنظیمات ---
        self.current_project_path = None
        self._is_dirty = False
        self._autosave_minutes = 5
        self._settings = QSettings("CarpetStudioTeam", "CarpetStudio")
        try:
            self.recent_files = list(self._settings.value("recent_files", []) or [])
        except Exception:
            self.recent_files = []
        try:
            self._autosave_minutes = int(self._settings.value("autosave_minutes", 5) or 5)
        except Exception:
            self._autosave_minutes = 5
        # --- فاز ۱: میزکار (ذخیره چیدمان پنجره‌ها و نوار ابزارها) ---
        self._workspace_autosave = str(
            self._settings.value("workspace/autosave", "true")
        ).lower() in ("true", "1", "yes")
        self._default_state = None
        self._default_geometry = None
        self.autosave_timer = QTimer(self)
        self.autosave_timer.timeout.connect(self.perform_autosave)

        # بوم مرکزی
        self.canvas = KnotCanvas(self)
        self.setCentralWidget(self.canvas)

        # اجزای رابط کاربری
        self.create_actions()
        self.create_menus()
        self.create_toolbars()
        self.create_docks()
        # منوی «پنل‌ها و نوار ابزارها» باید *بعد* از ساخته شدن داک‌ها و
        # نوار ابزارها دوباره پر شود. قبلاً فقط داخل create_menus صدا زده
        # می‌شد — یعنی زمانی که هنوز هیچ داکی وجود نداشت و منو همیشه
        # خالی می‌ماند.
        self.build_panels_menu()
        self.create_statusbar()
        # --- فاز ۱: نگه‌داشتن چیدمان کارخانه‌ای برای دکمه «بازنشانی» ---
        self._default_state = self.saveState()
        self._default_geometry = self.saveGeometry()

        # اتصال سیگنال‌های بوم
        self.canvas.cursor_position_changed.connect(self.on_cursor_moved)
        self.canvas.zoom_changed.connect(self.on_zoom_changed)
        self.canvas.model_updated.connect(self.on_model_updated)
        self.canvas.tool_changed.connect(self.on_canvas_tool_changed)
        self.canvas.color_picked.connect(self.on_canvas_color_picked)

        # اتصال سیگنال‌های کارت رنگ
        self.color_dock.color_selected.connect(self.on_palette_color_selected)
        self.color_dock.palette_modified.connect(self.on_palette_modified)
        self.color_dock.mask_toggled.connect(self.canvas.set_mask_highlight)

        # --- فاز ۲: اتصال پنل تاریخچه ---
        self.canvas.history_changed.connect(self.refresh_history_dock)
        self.color_dock.palette_modified.connect(self.refresh_history_dock)
        # --- فاز ۲: نشانگر قفل ویرایش همیشه به‌روز بماند ---
        self.canvas.guard_changed.connect(self.refresh_guard_status)
        # تیک «قفل روی تیک‌ها» در کارت رنگ
        self.color_dock.lock_colors_toggled.connect(self.on_dock_lock_toggled)
        # «انتخاب همه گره‌های این رنگ» از منوی راست‌کلیک کارت رنگ
        self.color_dock.select_knots_requested.connect(
            self.canvas.select_knots_of_color)
        # تیک زدن/برداشتن رنگ در کارت رنگ ناحیه مجاز را عوض می‌کند
        self.color_dock.palette_modified.connect(self.refresh_guard_status)
        self.history_dock.jump_requested.connect(self.on_history_jump)
        self.history_dock.undo_requested.connect(self.canvas.undo)
        self.history_dock.redo_requested.connect(self.canvas.redo)
        self.history_dock.clear_requested.connect(self.on_history_clear)

        # --- فاز ۵: اتصال پنل لایه‌ها ---
        self.layers_dock.layers_changed.connect(self.on_layers_changed)
        self.layers_dock.history_changed.connect(self.refresh_history_dock)
        self.canvas.layers_changed.connect(self.refresh_layers_dock)

        # --- فاز ۶ ---
        from ui.phase6_integration import install_phase6
        install_phase6(self)

        # اتصال سیگنال‌های استمپ
        self.ref_dock.stamp_settings_changed.connect(self.canvas.set_reference_image_data)

        # مقداردهی اولیه نوار ابزار و وضعیت
        self.update_active_color_ui(self.canvas.active_color_id)
        self.update_info_panel()
        self.refresh_history_dock()
        self._set_dirty(False)
        self.apply_autosave_interval(self._autosave_minutes)

        # --- فاز ۱: بازگرداندن چیدمان ذخیره‌شده میزکار ---
        self.load_workspace(silent=True)
        # --- فاز ۲: نمایش اولیه وضعیت قفل ---
        self.refresh_guard_status()
        # بررسی بازیابی اضطراری پس از کرش قبلی
        # پنجره بازیابی اضطراری فقط در اجرای عادی برنامه معنا دارد.
        # در حالت تست/بررسی خودکار نباید پنجره‌ای باز شود که منتظر کلیک
        # کاربر بماند و اجرا را قفل کند. با متغیر محیطی
        # CARPETSTUDIO_NO_DIALOGS=1 می‌توان آن را خاموش کرد.
        if os.environ.get("CARPETSTUDIO_NO_DIALOGS") != "1":
            QTimer.singleShot(400, self.check_emergency_recovery)

    def create_actions(self):
        # پرونده
        self.act_new = QAction("➕ طرح جدید...", self)
        self.act_new.setShortcut(QKeySequence.New)
        self.act_new.setStatusTip("ایجاد یک طرح خالی یا بازسازی از عکس")
        self.act_new.triggered.connect(self.open_new_project_dialog)

        self.act_open_image = QAction("🖼 ورود تصویر راهنما...", self)
        self.act_open_image.setStatusTip("نمایش تصویر راهنما در پنل سمت راست و استفاده در ابزار استمپ")
        self.act_open_image.triggered.connect(self.open_image_file_dialog)

        self.act_perspective = QAction("📐 برش و اصلاح پرسپکتیو عکس فرش...", self)
        self.act_perspective.setStatusTip("صاف کردن عکس زاویه‌دار و اصلاح پرسپکتیو با ۴ نقطه")
        self.act_perspective.triggered.connect(self.open_perspective_dialog)

        self.act_open_project = QAction("📂 باز کردن طرح (.cstudio)...", self)
        self.act_open_project.setShortcut(QKeySequence.Open)
        self.act_open_project.setStatusTip("باز کردن فایل پروژه با فرمت فشرده اختصاصی")
        self.act_open_project.triggered.connect(self.open_project_dialog)

        self.act_save_project = QAction("💾 ذخیره طرح", self)
        self.act_save_project.setShortcut(QKeySequence.Save)
        self.act_save_project.setStatusTip("ذخیره سریع نقشه در مسیر جاری")
        self.act_save_project.triggered.connect(self.save_project)

        self.act_save_project_as = QAction("💾 ذخیره طرح در مسیر جدید...", self)
        self.act_save_project_as.setShortcut(QKeySequence.SaveAs)
        self.act_save_project_as.setStatusTip("ذخیره نقشه با نام یا فرمت جدید")
        self.act_save_project_as.triggered.connect(self.save_project_as)

        self.act_quantize = QAction("🎨 کاهش رنگ هوشمند تصویر به نقشه...", self)
        self.act_quantize.setStatusTip("تبدیل تصویر به نقشه شطرنجی فرش با پالت دلخواه")
        self.act_quantize.triggered.connect(self.open_quantize_dialog)

        self.act_gradient = QAction("🌈 استودیوی گرادیان و طیف رنگ...", self)
        self.act_gradient.setStatusTip("تولید ریاضی طیف رنگ پیوسته بین رنگ‌های پالت")
        self.act_gradient.triggered.connect(self.open_gradient_dialog)

        self.act_speckle = QAction("🧹 رفع لکه‌ها و تک‌گره‌های ایزوله...", self)
        self.act_speckle.setStatusTip("پاکسازی هوشمند تک‌گره‌های تصادفی در سراسر نقشه")
        self.act_speckle.triggered.connect(self.open_speckle_dialog)

        self.act_export_checkered = QAction("📄 خروجی نقشه شطرنجی برداری (PDF)...", self)
        self.act_export_checkered.setStatusTip("تولید فایل PDF شطرنجی چاپی با کیفیت نامحدود")
        self.act_export_checkered.triggered.connect(self.open_checkered_pdf_dialog)

        self.act_export_coding = QAction("🔢 خروجی نقشه کدبندی کامپیوتری (PDF)...", self)
        self.act_export_coding.setStatusTip("تولید دفترچه کدبندی عددی رج‌به‌رج فرش")
        self.act_export_coding.triggered.connect(self.open_coding_pdf_dialog)

        self.act_reverse_coding = QAction("🔢 ورود نقشه کدبندی عددی...", self)
        self.act_reverse_coding.setStatusTip("بازسازی نقشه گره‌ای از متن کدبندی عددی")
        self.act_reverse_coding.triggered.connect(self.open_reverse_coding_dialog)

        self.act_export_excel = QAction("📑 گزارش تعداد گره‌ها و رنگ‌ها (Excel)...", self)
        self.act_export_excel.setStatusTip("خروجی جدول اکسل از تعداد گره‌ها و مشخصات رنگ‌های نقشه")
        self.act_export_excel.triggered.connect(self.export_excel)

        self.act_export_png = QAction("🖼 خروجی عکس نقشه (PNG)...", self)
        self.act_export_png.triggered.connect(self.open_png_export_dialog)

        # --- فاز ۱: گزارش مختصر مشتری ---
        self.act_customer_report = QAction("👤 گزارش مختصر مشتری (PDF)...", self)
        self.act_customer_report.triggered.connect(self.open_customer_report_dialog)

        # --- فاز ۱: چرخش و آینه کل نقشه ---
        self.act_rot_cw = QAction("🔃 چرخش ۹۰ درجه ساعتگرد", self)
        self.act_rot_cw.triggered.connect(
            lambda: self.canvas.rotate_whole_map(clockwise=True))

        self.act_rot_ccw = QAction("🔄 چرخش ۹۰ درجه پادساعتگرد", self)
        self.act_rot_ccw.triggered.connect(
            lambda: self.canvas.rotate_whole_map(clockwise=False))

        self.act_rot_180 = QAction("⤵ چرخش ۱۸۰ درجه", self)
        self.act_rot_180.triggered.connect(self.canvas.rotate_whole_map_180)

        self.act_flip_h = QAction("↔ آینه افقی (چپ و راست)", self)
        self.act_flip_h.setShortcut("Ctrl+Shift+H")
        self.act_flip_h.triggered.connect(
            lambda: self.canvas.flip_whole_map(horizontal=True))

        self.act_flip_v = QAction("↕ آینه عمودی (بالا و پایین)", self)
        self.act_flip_v.setShortcut("Ctrl+Shift+V")
        self.act_flip_v.triggered.connect(
            lambda: self.canvas.flip_whole_map(horizontal=False))

        # --- فاز ۵: لایه‌ها ---
        self.act_layer_add = QAction("➕ لایه جدید", self)
        self.act_layer_add.setShortcut("Ctrl+Shift+N")
        self.act_layer_add.triggered.connect(lambda: self.layers_dock.add_layer())

        self.act_layer_dup = QAction("⧉ تکثیر لایه فعال", self)
        self.act_layer_dup.setShortcut("Ctrl+Shift+D")
        self.act_layer_dup.triggered.connect(lambda: self.layers_dock.duplicate_layer())

        self.act_layer_merge = QAction("⇩ ادغام با لایه زیرین", self)
        self.act_layer_merge.setShortcut("Ctrl+E")
        self.act_layer_merge.triggered.connect(lambda: self.layers_dock.merge_down())

        self.act_layer_flat = QAction("▣ یکی کردن همه لایه‌ها", self)
        self.act_layer_flat.setShortcut("Ctrl+Shift+E")
        self.act_layer_flat.triggered.connect(lambda: self.layers_dock.flatten())

        self.act_layer_from_sel = QAction("✂ محدوده انتخابی ← لایه جدید", self)
        self.act_layer_from_sel.setShortcut("Ctrl+Shift+J")
        self.act_layer_from_sel.setStatusTip(
            "گره‌های داخل محدوده انتخابی را به یک لایه تازه منتقل می‌کند")
        self.act_layer_from_sel.triggered.connect(
            lambda: self.selection_to_new_layer(cut=True))

        self.act_layer_copy_sel = QAction("⧉ محدوده انتخابی ← کپی در لایه جدید", self)
        self.act_layer_copy_sel.triggered.connect(
            lambda: self.selection_to_new_layer(cut=False))

        # --- فاز ۴: استودیوی چاپ حرفه‌ای ---
        self.act_print_studio = QAction("🖨 استودیوی چاپ نقشه...", self)
        self.act_print_studio.setShortcut("Ctrl+P")
        self.act_print_studio.setStatusTip(
            "تنظیمات کامل کاغذ، حاشیه، خانه‌بندی، سربرگ و پیش‌نمایش چاپ"
        )
        self.act_print_studio.triggered.connect(self.open_print_studio)
        
        # --- فاز ۳: استودیوی فیلتر تصویر ---
        self.act_filter_studio = QAction("🎛 استودیوی فیلتر تصویر...", self)
        self.act_filter_studio.setShortcut("Ctrl+Shift+I")
        self.act_filter_studio.setStatusTip(
            "فیلترهای عمومی و تخصصی فرش با پیش‌نمایش زنده"
        )
        self.act_filter_studio.triggered.connect(self.open_filter_studio)

        # --- فاز ۲: قفل ویرایش (ماسک واقعی) ---
        self.act_lock_colors = QAction("🎨 فقط روی رنگ‌های تیک‌خورده کار کن", self)
        self.act_lock_colors.setCheckable(True)
        self.act_lock_colors.setShortcut("Ctrl+Shift+K")
        self.act_lock_colors.setStatusTip(
            "وقتی روشن است، همه ابزارها فقط گره‌هایی را تغییر می‌دهند که "
            "رنگشان در کارت رنگ تیک دارد"
        )
        self.act_lock_colors.toggled.connect(self.canvas.set_lock_to_checked_colors)

        self.act_lock_selection = QAction("⬚ فقط داخل محدوده انتخابی کار کن", self)
        self.act_lock_selection.setCheckable(True)
        self.act_lock_selection.setChecked(True)
        self.act_lock_selection.setShortcut("Ctrl+Shift+L")
        self.act_lock_selection.setStatusTip(
            "وقتی روشن است، قلم و سطل رنگ از مرز محدوده انتخابی بیرون نمی‌زنند"
        )
        self.act_lock_selection.toggled.connect(self.canvas.set_lock_to_selection)

        self.act_lock_off = QAction("🔓 برداشتن همه قفل‌ها", self)
        self.act_lock_off.setShortcut("Ctrl+Shift+U")
        self.act_lock_off.triggered.connect(self.unlock_all_edits)

        self.act_guard_report = QAction("📊 گزارش ناحیه قابل ویرایش...", self)
        self.act_guard_report.triggered.connect(self.show_guard_report)

        self.act_fill_masked = QAction("🪣 پر کردن ناحیه مجاز با رنگ فعال", self)
        self.act_fill_masked.setShortcut("Ctrl+Shift+F")
        self.act_fill_masked.triggered.connect(self.fill_allowed_area)

        # --- فاز ۱: میزکار (چیدمان پنجره‌ها) ---
        self.act_ws_save = QAction("💾 ذخیره چیدمان فعلی", self)
        self.act_ws_save.triggered.connect(self.save_workspace)

        self.act_ws_load = QAction("📂 بازگرداندن چیدمان ذخیره‌شده", self)
        self.act_ws_load.triggered.connect(self.load_workspace)

        self.act_ws_reset = QAction("♻ بازنشانی چیدمان به حالت اولیه", self)
        self.act_ws_reset.triggered.connect(self.reset_workspace)

        self.act_ws_auto = QAction("ذخیره خودکار چیدمان هنگام خروج", self)
        self.act_ws_auto.setCheckable(True)
        self.act_ws_auto.setChecked(self._workspace_autosave)
        self.act_ws_auto.toggled.connect(self._set_workspace_autosave)

        self.act_text = QAction("✍ ابزار درج متن، کتیبه و امضا...", self)
        self.act_text.setStatusTip("رسم متن و کتیبه با فونت فارسی مستقیم روی نقشه فرش")
        self.act_text.triggered.connect(self.open_text_dialog)

        self.act_undo = QAction("↩ واگرد (Undo)", self)
        self.act_undo.setShortcut(QKeySequence.Undo)
        self.act_undo.setStatusTip("بازگشت به حالت قبلی")
        self.act_undo.triggered.connect(self.canvas.undo)

        self.act_redo = QAction("↪ از نو (Redo)", self)
        self.act_redo.setShortcut(QKeySequence.Redo)
        self.act_redo.setStatusTip("اعمال مجدد تغییر")
        self.act_redo.triggered.connect(self.canvas.redo)

        self.act_fill_sel = QAction("🪣 پرکردن محدوده انتخابی با رنگ فعال", self)
        self.act_fill_sel.setShortcut("Shift+F")
        self.act_fill_sel.setStatusTip("رنگ‌آمیزی یکدست تمام گره‌های محدوده انتخابی")
        self.act_fill_sel.triggered.connect(self.canvas.fill_selection_with_active_color)

        self.act_fit = QAction("⊡ جاگیری در صفحه", self)
        self.act_fit.setShortcut("Ctrl+0")
        self.act_fit.setStatusTip("تنظیم زوم جهت مشاهده کل نقشه")
        self.act_fit.triggered.connect(self.canvas.fit_to_screen)

        self.act_zoom_in = QAction("🔍 بزرگ‌نمایی (+)", self)
        self.act_zoom_in.setShortcut(QKeySequence.ZoomIn)
        self.act_zoom_in.setStatusTip("افزایش بزرگ‌نمایی")
        self.act_zoom_in.triggered.connect(lambda *_: self.change_zoom(1.25))

        self.act_zoom_out = QAction("🔍 کوچک‌نمایی (-)", self)
        self.act_zoom_out.setShortcut(QKeySequence.ZoomOut)
        self.act_zoom_out.setStatusTip("کاهش بزرگ‌نمایی")
        self.act_zoom_out.triggered.connect(lambda *_: self.change_zoom(0.8))

        self.act_toggle_grid = QAction("نمایش شبکه شطرنجی", self)
        self.act_toggle_grid.setCheckable(True)
        self.act_toggle_grid.setChecked(True)
        self.act_toggle_grid.setShortcut("Ctrl+G")
        self.act_toggle_grid.setStatusTip("روشن/خاموش کردن خطوط شطرنجی گره‌ها")
        self.act_toggle_grid.triggered.connect(self.canvas.toggle_grid)

        self.act_about = QAction("درباره CarpetStudio", self)
        self.act_about.triggered.connect(self.show_about)

    def create_menus(self):
        mb = self.menuBar()

        # --------------------------------------------------------------
        # نگه‌داشتن ارجاع پایتونی به همه منوها.
        # در نسخه‌های جدید PySide6 (مخصوصاً روی پایتون ۳.۱۴) اگر منو فقط
        # در یک متغیر محلی نگه داشته شود، بعد از پایان این متد ممکن است
        # جمع‌آوری زباله شود و شیء ++C آن نابود گردد. نتیجه این خطا بود:
        #   RuntimeError: Internal C++ object (QMenu) already deleted
        # با نگه‌داشتن منوها در self، عمر آن‌ها برابر عمر پنجره می‌شود.
        # --------------------------------------------------------------
        self._menus = {}
        self._menu_list = []

        def _mk(parent, title):
            """ساخت منو به شکلی که هرگز زودتر از پنجره نابود نشود.

            به‌جای parent.addMenu(title) که مالکیت شیء را به والد
            می‌سپارد، منو را مستقیماً با والدِ «پنجره اصلی» می‌سازیم و
            سپس اضافه می‌کنیم. اینطور مالک ++C آن خودِ MainWindow است و
            حتی اگر منوی والد clear() یا بازسازی شود، این منو زنده
            می‌ماند. علاوه بر آن ارجاع پایتونی هم در self._menus و
            self._menu_list نگه داشته می‌شود.
            """
            m = QMenu(title, self)          # والد = پنجره اصلی (نه منوی والد)
            parent.addMenu(m)
            self._menus[title] = m
            self._menu_list.append(m)       # ارجاع دوم، محض احتیاط
            return m

        # منوی پرونده
        m_file = _mk(mb, "پرونده (File)")
        m_file.addAction(self.act_new)
        m_file.addAction(self.act_open_project)
        m_file.addAction(self.act_save_project)
        m_file.addAction(self.act_save_project_as)
        m_file.addSeparator()

        self.menu_recent = _mk(m_file, "🕒 پروژه‌های اخیر")
        self.rebuild_recent_menu()

        self.menu_autosave = _mk(m_file, "⏱ فاصله ذخیره خودکار")
        self.build_autosave_menu()

        m_file.addSeparator()
        m_file.addAction(self.act_open_image)
        m_file.addSeparator()

        # زیرمنوی خروجی‌ها
        m_export = _mk(m_file, "📤 خروجی‌ها و چاپ")
        m_export.addAction(self.act_print_studio)   # فاز ۴
        m_export.addAction(self.act_export_checkered)
        m_export.addAction(self.act_export_coding)
        m_export.addAction(self.act_export_excel)
        m_export.addAction(self.act_export_png)
        m_export.addSeparator()
        m_export.addAction(self.act_customer_report)

        m_file.addSeparator()
        act_exit = m_file.addAction("❌ خروج")
        act_exit.setShortcut(QKeySequence.Quit)
        act_exit.triggered.connect(self.close)

        # منوی ویرایش
        m_edit = _mk(mb, "ویرایش (Edit)")
        m_edit.addAction(self.act_undo)
        m_edit.addAction(self.act_redo)
        m_edit.addSeparator()
        m_edit.addAction(self.act_fill_sel)
        m_edit.addSeparator()

        # زیرمنوی قفل ویرایش (فاز ۲)
        m_lock = _mk(m_edit, "🔒 قفل ویرایش (ماسک)")
        m_lock.addAction(self.act_lock_colors)
        m_lock.addAction(self.act_lock_selection)
        m_lock.addSeparator()
        m_lock.addAction(self.act_lock_off)
        m_lock.addAction(self.act_guard_report)
        m_lock.addSeparator()
        m_lock.addAction(self.act_fill_masked)

        m_edit.addSeparator()

        # زیرمنوی چرخش و آینه کل نقشه (فاز ۱)
        m_transform = _mk(m_edit, "🔃 چرخش و آینه کل نقشه")
        m_transform.addAction(self.act_rot_cw)
        m_transform.addAction(self.act_rot_ccw)
        m_transform.addAction(self.act_rot_180)
        m_transform.addSeparator()
        m_transform.addAction(self.act_flip_h)
        m_transform.addAction(self.act_flip_v)

        # --- فاز ۵: منوی لایه‌ها ---
        m_layer = _mk(mb, "لایه‌ها (Layers)")
        m_layer.addAction(self.act_layer_add)
        m_layer.addAction(self.act_layer_dup)
        m_layer.addSeparator()
        m_layer.addAction(self.act_layer_from_sel)
        m_layer.addAction(self.act_layer_copy_sel)
        m_layer.addSeparator()
        m_layer.addAction(self.act_layer_merge)
        m_layer.addAction(self.act_layer_flat)

        # منوی پردازش تصویر و هوش مصنوعی
        m_proc = _mk(mb, "پردازش و هوش مصنوعی")
        m_proc.addAction(self.act_perspective)
        m_proc.addAction(self.act_quantize)
        m_proc.addAction(self.act_gradient)
        m_proc.addAction(self.act_speckle)
        m_proc.addAction(self.act_filter_studio)   # فاز ۳
        m_proc.addAction(self.act_text)
        m_proc.addAction(self.act_reverse_coding)

        # منوی نمایش
        m_view = _mk(mb, "نمایش (View)")
        m_view.addAction(self.act_fit)
        m_view.addAction(self.act_zoom_in)
        m_view.addAction(self.act_zoom_out)
        m_view.addSeparator()
        m_view.addAction(self.act_toggle_grid)
        m_view.addSeparator()

        # زیرمنوی پنل‌های کناری (فاز ۱)
        self.menu_panels = _mk(m_view, "🗂 پنل‌ها و نوار ابزارها")
        self.build_panels_menu()

        # زیرمنوی میزکار (فاز ۱)
        m_ws = _mk(m_view, "🖥 میزکار (چیدمان صفحه)")
        m_ws.addAction(self.act_ws_save)
        m_ws.addAction(self.act_ws_load)
        m_ws.addAction(self.act_ws_reset)
        m_ws.addSeparator()
        m_ws.addAction(self.act_ws_auto)

        # منوی راهنما
        m_help = _mk(mb, "راهنما (Help)")
        m_help.addAction(self.act_about)

    def create_toolbars(self):
        tb_top = QToolBar("نوار ابزار اصلی", self)
        tb_top.setObjectName("MainToolBar")   # لازم برای ذخیره چیدمان میزکار
        tb_top.setIconSize(QSize(20, 20))
        tb_top.setMovable(True)
        self.addToolBar(Qt.TopToolBarArea, tb_top)

        btn_new = QPushButton("➕ طرح جدید")
        btn_new.clicked.connect(self.open_new_project_dialog)
        tb_top.addWidget(btn_new)

        btn_save = QPushButton("💾 ذخیره")
        btn_save.clicked.connect(self.save_project)
        tb_top.addWidget(btn_save)

        btn_open = QPushButton("🖼 عکس راهنما")
        btn_open.clicked.connect(self.open_image_file_dialog)
        tb_top.addWidget(btn_open)

        tb_top.addSeparator()

        btn_quant = QPushButton("🎨 تفکیک رنگ (Quantize)")
        btn_quant.clicked.connect(self.open_quantize_dialog)
        tb_top.addWidget(btn_quant)

        btn_grad = QPushButton("🌈 طیف‌ساز (Gradient)")
        btn_grad.clicked.connect(self.open_gradient_dialog)
        tb_top.addWidget(btn_grad)

        tb_top.addSeparator()

        btn_chk_pdf = QPushButton("📄 PDF شطرنجی")
        btn_chk_pdf.clicked.connect(self.open_checkered_pdf_dialog)
        tb_top.addWidget(btn_chk_pdf)

        btn_cod_pdf = QPushButton("🔢 PDF کدبندی")
        btn_cod_pdf.clicked.connect(self.open_coding_pdf_dialog)
        tb_top.addWidget(btn_cod_pdf)

        tb_top.addSeparator()

        btn_undo = QPushButton("↩")
        btn_undo.setToolTip("واگرد (Ctrl+Z)")
        btn_undo.clicked.connect(self.canvas.undo)
        tb_top.addWidget(btn_undo)

        btn_redo = QPushButton("↪")
        btn_redo.setToolTip("از نو (Ctrl+Y)")
        btn_redo.clicked.connect(self.canvas.redo)
        tb_top.addWidget(btn_redo)

        btn_fit = QPushButton("⊡ Fit")
        btn_fit.setToolTip("جاگیری در صفحه (Ctrl+0)")
        btn_fit.clicked.connect(self.canvas.fit_to_screen)
        tb_top.addWidget(btn_fit)

        btn_grid = QPushButton("▦ شبکه")
        btn_grid.setCheckable(True)
        btn_grid.setChecked(True)
        btn_grid.clicked.connect(lambda *_: self.canvas.toggle_grid(btn_grid.isChecked()))
        tb_top.addWidget(btn_grid)

        # نوار ابزار طراحی (سمت راست)
        tb_draw = QToolBar("ابزارهای طراحی", self)
        tb_draw.setObjectName("DrawToolBar")  # لازم برای ذخیره چیدمان میزکار
        tb_draw.setIconSize(QSize(24, 24))
        tb_draw.setMovable(True)
        self.addToolBar(Qt.RightToolBarArea, tb_draw)

        # ویجت نمایش رنگ فعال در بالای نوار ابزار طراحی
        self.active_color_indicator = QFrame()
        self.active_color_indicator.setFixedSize(36, 36)
        self.active_color_indicator.setStyleSheet("background-color: #000000; border: 2px solid #FFFFFF; border-radius: 4px;")
        tb_draw.addWidget(self.active_color_indicator)

        self.lbl_active_color_name = QLabel("کد: ۱")
        self.lbl_active_color_name.setAlignment(Qt.AlignCenter)
        self.lbl_active_color_name.setStyleSheet("font-size: 10px; font-weight: bold; margin-bottom: 5px;")
        tb_draw.addWidget(self.lbl_active_color_name)

        tb_draw.addSeparator()

        # گروه دکمه‌های ابزار
        self.tool_button_group = QButtonGroup(self)
        self.tool_button_group.setExclusive(True)

        self.btn_tool_pen = QToolButton()
        self.btn_tool_pen.setText("✏ قلاب (P)")
        self.btn_tool_pen.setCheckable(True)
        self.btn_tool_pen.setChecked(True)
        self.btn_tool_pen.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.btn_tool_pen.clicked.connect(lambda *_: self.select_tool(ToolType.HOOK_PEN))
        self.tool_button_group.addButton(self.btn_tool_pen)
        tb_draw.addWidget(self.btn_tool_pen)

        self.btn_tool_eraser = QToolButton()
        self.btn_tool_eraser.setText("🧹 پاک‌کن (E)")
        self.btn_tool_eraser.setCheckable(True)
        self.btn_tool_eraser.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.btn_tool_eraser.clicked.connect(lambda *_: self.select_tool(ToolType.ERASER))
        self.tool_button_group.addButton(self.btn_tool_eraser)
        tb_draw.addWidget(self.btn_tool_eraser)

        self.btn_tool_fill = QToolButton()
        self.btn_tool_fill.setText("🪣 سطل رنگ (G)")
        self.btn_tool_fill.setCheckable(True)
        self.btn_tool_fill.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.btn_tool_fill.clicked.connect(lambda *_: self.select_tool(ToolType.FLOOD_FILL))
        self.tool_button_group.addButton(self.btn_tool_fill)
        tb_draw.addWidget(self.btn_tool_fill)

        self.btn_tool_stamp = QToolButton()
        self.btn_tool_stamp.setText("📸 استمپ (S)")
        self.btn_tool_stamp.setCheckable(True)
        self.btn_tool_stamp.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.btn_tool_stamp.clicked.connect(lambda *_: self.select_tool(ToolType.STAMP_CLONE))
        self.tool_button_group.addButton(self.btn_tool_stamp)
        tb_draw.addWidget(self.btn_tool_stamp)

        self.btn_tool_circle = QToolButton()
        self.btn_tool_circle.setText("⚪ کمان و دایره (C)")
        self.btn_tool_circle.setCheckable(True)
        self.btn_tool_circle.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.btn_tool_circle.clicked.connect(lambda *_: self.select_tool(ToolType.CIRCLE_ARC))
        self.tool_button_group.addButton(self.btn_tool_circle)
        tb_draw.addWidget(self.btn_tool_circle)

        self.btn_tool_curve = QToolButton()
        self.btn_tool_curve.setText("〰 منحنی بزیه (B)")
        self.btn_tool_curve.setCheckable(True)
        self.btn_tool_curve.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.btn_tool_curve.clicked.connect(lambda *_: self.select_tool(ToolType.BEZIER_CURVE))
        self.tool_button_group.addButton(self.btn_tool_curve)
        tb_draw.addWidget(self.btn_tool_curve)

        self.btn_tool_select = QToolButton()
        self.btn_tool_select.setText("⬚ انتخاب (M)")
        self.btn_tool_select.setCheckable(True)
        self.btn_tool_select.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.btn_tool_select.clicked.connect(lambda *_: self.select_tool(ToolType.RECT_SELECT))
        self.tool_button_group.addButton(self.btn_tool_select)
        tb_draw.addWidget(self.btn_tool_select)

        self.btn_tool_magic = QToolButton()
        self.btn_tool_magic.setText("🪄 عصای جادویی (W)")
        self.btn_tool_magic.setCheckable(True)
        self.btn_tool_magic.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.btn_tool_magic.clicked.connect(lambda *_: self.select_tool(ToolType.MAGIC_SELECT))
        self.tool_button_group.addButton(self.btn_tool_magic)
        tb_draw.addWidget(self.btn_tool_magic)

        self.btn_tool_picker = QToolButton()
        self.btn_tool_picker.setText("💉 قطره‌چکان (I)")
        self.btn_tool_picker.setCheckable(True)
        self.btn_tool_picker.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.btn_tool_picker.clicked.connect(lambda *_: self.select_tool(ToolType.PICKER))
        self.tool_button_group.addButton(self.btn_tool_picker)
        tb_draw.addWidget(self.btn_tool_picker)

        self.btn_tool_text = QToolButton()
        self.btn_tool_text.setText("✍ کتیبه و متن (T)")
        self.btn_tool_text.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.btn_tool_text.clicked.connect(self.open_text_dialog)
        tb_draw.addWidget(self.btn_tool_text)

        tb_draw.addSeparator()

        # تنظیم ضخامت قلم
        lbl_size = QLabel("ضخامت قلم:")
        lbl_size.setStyleSheet("font-size: 10px;")
        tb_draw.addWidget(lbl_size)

        self.spin_pen_size = QSpinBox()
        self.spin_pen_size.setRange(1, 10)
        self.spin_pen_size.setValue(1)
        self.spin_pen_size.valueChanged.connect(self.canvas.set_pen_size)
        tb_draw.addWidget(self.spin_pen_size)

    def select_tool(self, tool_type: ToolType):
        self.canvas.set_tool(tool_type)

    def on_canvas_tool_changed(self, tool_type: ToolType):
        mapping = {
            ToolType.HOOK_PEN: self.btn_tool_pen,
            ToolType.ERASER: self.btn_tool_eraser,
            ToolType.FLOOD_FILL: self.btn_tool_fill,
            ToolType.STAMP_CLONE: self.btn_tool_stamp,
            ToolType.CIRCLE_ARC: self.btn_tool_circle,
            ToolType.BEZIER_CURVE: self.btn_tool_curve,
            ToolType.RECT_SELECT: self.btn_tool_select,
            ToolType.MAGIC_SELECT: self.btn_tool_magic,
            ToolType.PICKER: self.btn_tool_picker,
        }
        btn = mapping.get(tool_type)
        if btn:
            btn.setChecked(True)

    def create_docks(self):
        # داک پالت رنگ
        self.color_dock = ColorTableDock(self)
        self.addDockWidget(Qt.LeftDockWidgetArea, self.color_dock)
        self.color_dock.set_model(self.canvas.model)

        # داک تاریخچه
        self.history_dock = HistoryDock(self)
        self.history_dock.setObjectName("HistoryDock")
        self.addDockWidget(Qt.LeftDockWidgetArea, self.history_dock)

        # --- فاز ۵: داک لایه‌ها ---
        self.layers_dock = LayersDock(self.canvas.model, self)
        self.addDockWidget(Qt.RightDockWidgetArea, self.layers_dock)

        # داک تصویر راهنما
        self.ref_dock = ReferenceImageDock(self)
        self.ref_dock.setObjectName("ReferenceImageDock")
        self.addDockWidget(Qt.RightDockWidgetArea, self.ref_dock)

    def create_statusbar(self):
        sb = self.statusBar()

        self.lbl_coord = QLabel("موقعیت: (رج: - , گره: -)")
        self.lbl_coord.setMinimumWidth(160)
        sb.addPermanentWidget(self.lbl_coord)

        self.lbl_color_under = QLabel("رنگ زیر نشانگر: -")
        self.lbl_color_under.setMinimumWidth(150)
        sb.addPermanentWidget(self.lbl_color_under)

        self.lbl_zoom = QLabel("بزرگ‌نمایی: ۱۰۰٪")
        self.lbl_zoom.setMinimumWidth(110)
        sb.addPermanentWidget(self.lbl_zoom)

        self.lbl_info_maghat = QLabel("📊 مقاط: ۰.۰۰ (۰ گره)")
        sb.addWidget(self.lbl_info_maghat)

        self.status_dims = QLabel("")
        sb.addWidget(self.status_dims)

        # --- فاز ۲: نشانگر وضعیت قفل ویرایش ---
        self.lbl_guard = QLabel("🔓 بدون محدودیت")
        self.lbl_guard.setToolTip(
            "وضعیت قفل ویرایش — از منوی «ویرایش ← قفل ویرایش» تغییر می‌کند"
        )
        self.lbl_guard.setStyleSheet(
            "padding:1px 8px; border-radius:4px; font-weight:bold;"
        )
        sb.addPermanentWidget(self.lbl_guard)

    # رویدادهای درگ و دراپ تصویر به داخل نرم‌افزار
    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        urls = event.mimeData().urls()
        if not urls:
            return
        file_path = urls[0].toLocalFile()
        if not os.path.exists(file_path):
            return

        ext = os.path.splitext(file_path)[1].lower()
        if ext in [".cstudio", ".zip"]:
            self.open_project_file(file_path)
        elif ext in [".png", ".jpg", ".jpeg", ".bmp", ".webp"]:
            self.open_image_file_dialog(file_path)

    def open_image_file_dialog(self, file_path: str = None):
        if not file_path or not isinstance(file_path, str):
            file_path, _ = QFileDialog.getOpenFileName(
                self, "انتخاب تصویر راهنما", "",
                "تصاویر (*.png *.jpg *.jpeg *.bmp *.webp);;همه فایل‌ها (*.*)"
            )
            if not file_path:
                return

        self.ref_dock.load_reference_file(file_path)
        self.statusBar().showMessage(f"تصویر راهنما بارگذاری شد: {os.path.basename(file_path)}", 5000)

    # تعامل با پالت و بوم
    def on_palette_color_selected(self, color_id: int):
        self.canvas.set_active_color(color_id)
        self.update_active_color_ui(color_id)

    def on_canvas_color_picked(self, color_id: int):
        self.color_dock.select_color_by_id(color_id)
        self.update_active_color_ui(color_id)

    def update_active_color_ui(self, color_id: int):
        col = self.canvas.model.get_color_by_id(color_id)
        if col:
            rgb = col["rgb"]
            self.active_color_indicator.setStyleSheet(
                f"background-color: rgb({rgb[0]}, {rgb[1]}, {rgb[2]}); border: 2px solid #FFFFFF; border-radius: 4px;"
            )
            self.lbl_active_color_name.setText(f"کد: {color_id}\n{col['name']}")

    def on_palette_modified(self):
        self.canvas.update()
        self.canvas._update_qimage_cache()
        self.update_info_panel()
        self.mark_dirty("ویرایش مشخصات پالت")

    def on_model_updated(self):
        self.color_dock.refresh_table()
        self.update_info_panel()
        self.mark_dirty()
        # فاز ۵: شمارنده گره لایه فعال هم به‌روز بماند
        if hasattr(self, "layers_dock"):
            self.layers_dock._update_info()

    # =================================================================
    # فاز ۵: لایه‌ها
    # =================================================================
    def on_layers_changed(self):
        """لایه‌ای روشن/خاموش/جابه‌جا شد — بوم باید دوباره رسم شود."""
        self.canvas.invalidate_cache()
        self.canvas.update()
        self.update_info_panel()
        self.refresh_guard_status()
        self.mark_dirty()

    def refresh_layers_dock(self):
        if hasattr(self, "layers_dock"):
            self.layers_dock.model = self.canvas.model
            self.layers_dock.refresh()

    def selection_to_new_layer(self, cut=True):
        """بردن محدوده انتخابی روی یک لایه تازه."""
        canvas = self.canvas
        model = canvas.model
        mask = None
        guard = getattr(model, "guard", None)
        if guard is not None and guard.has_region():
            mask = guard._region_mask
        elif canvas.has_active_selection and canvas.selection_rect():
            import numpy as _np
            x0, y0, x1, y1 = canvas.selection_rect()
            mask = _np.zeros((model.height, model.width), dtype=bool)
            mask[min(y0, y1):max(y0, y1) + 1,
                 min(x0, x1):max(x0, x1) + 1] = True
        if mask is None or not mask.any():
            QMessageBox.information(
                self, "لایه جدید از محدوده",
                "اول با ابزار انتخاب، یک محدوده روی نقشه مشخص کنید.")
            return
        try:
            idx = model.layer_region_to_new(
                mask, None, cut=cut)
        except ValueError as e:
            QMessageBox.warning(self, "امکان‌پذیر نیست", str(e))
            return
        self.refresh_layers_dock()
        self.refresh_history_dock()
        self.on_layers_changed()
        self.statusBar().showMessage(
            f"محدوده انتخابی به لایه «{model.layers[idx].name}» منتقل شد.", 4000)

    def on_cursor_moved(self, raj: int, knot: int, color_id: int):
        self.lbl_coord.setText(f"موقعیت: (رج: {raj} , گره: {knot})")
        col = self.canvas.model.get_color_by_id(color_id)
        if col:
            self.lbl_color_under.setText(f"رنگ: {color_id} ({col['name']})")
        else:
            self.lbl_color_under.setText("رنگ: -")

    def on_zoom_changed(self, scale: float):
        percent = int(scale * 10)
        self.lbl_zoom.setText(f"بزرگ‌نمایی: {percent}٪")

    def change_zoom(self, factor: float):
        new_scale = max(self.canvas.min_scale, min(self.canvas.max_scale, self.canvas.scale * factor))
        self.canvas.scale = new_scale
        self.canvas.zoom_changed.emit(new_scale)
        self.canvas.update()

    def update_info_panel(self):
        m = self.canvas.model
        self.lbl_info_maghat.setText(f"📊 مقاط: {m.total_maghat} ({m.total_knots:,} گره)")
        self.status_dims.setText(f"📐 ابعاد کل: {m.width} × {m.height} گره ({m.rajshmar} رج)")

    def open_new_project_dialog(self):
        if not self.maybe_save():
            return
        dlg = NewCarpetDialog(self)
        dlg.project_created.connect(self.on_project_created)
        dlg.exec()

    def on_project_created(self, new_model: CarpetModel, history_label: str = "ایجاد طرح جدید"):
        self.adopt_model(new_model, path=None, dirty=False, history_label=history_label)

    def open_quantize_dialog(self, initial_path: str = None):
        if not self.maybe_save():
            return
        init_img = self.ref_dock.reference_image if initial_path is None else None
        dlg = QuantizeDialog(initial_image=init_img, initial_path=initial_path, parent=self)
        dlg.carpet_ready.connect(lambda m: self.on_project_created(m, "ساخت نقشه از عکس"))
        dlg.exec()

    def open_gradient_dialog(self):
        dlg = GradientStudioDialog(current_palette=self.canvas.model.palette, parent=self)
        dlg.gradient_ready.connect(self.on_gradient_ready)
        dlg.exec()

    def on_gradient_ready(self, colors_list, thread_name, apply_ramp=False):
        """رنگ‌های طیف را به کارت رنگ اضافه می‌کند و در صورت درخواست،
        طیف را روی محدوده انتخابی (یا کل نقشه) می‌کشد."""
        m = self.canvas.model
        if not colors_list:
            return

        self.canvas.commit_history("افزودن طیف گرادیان")

        new_ids = []
        skipped = 0
        existing = {tuple(int(v) for v in p["rgb"]): p["id"] for p in m.palette}

        for idx, rgb in enumerate(colors_list, start=1):
            key = tuple(int(v) for v in rgb)
            if key in existing:
                new_ids.append(existing[key])
                skipped += 1
                continue
            cid = m.add_color(key, f"طیف {idx} ({thread_name})", thread_name)
            if cid is None:
                QMessageBox.warning(
                    self, "پالت پر است",
                    f"کارت رنگ به سقف {CarpetModel.MAX_PALETTE_COLORS} رنگ رسید. "
                    f"{len(colors_list) - len(new_ids)} رنگ اضافه نشد."
                )
                break
            existing[key] = cid
            new_ids.append(cid)

        # کشیدن نوار طیف روی نقشه
        if apply_ramp and new_ids:
            ramp = np.array(new_ids, dtype=np.uint8)
            if self.canvas.has_active_selection and self.canvas.selection_rect():
                r = self.canvas.selection_rect()
                # فاز ۲: رفع باگ — selection_rect یک تاپل (x0, y0, x1, y1) است
                x0, y0, x1, y1 = r
            else:
                y0, y1, x0, x1 = 0, m.height - 1, 0, m.width - 1

            span_w = x1 - x0 + 1
            span_h = y1 - y0 + 1
            idxs = np.linspace(0, len(ramp) - 1, span_w).round().astype(int)
            row = ramp[idxs]
            block = np.tile(row, (span_h, 1))

            # فاز ۲: نوشتن از طریق نگهبان ماسک تا قفل رنگ و قفل محدوده
            # هر دو رعایت شوند
            proposed = m.matrix.copy()
            proposed[y0:y1 + 1, x0:x1 + 1] = block
            painted = m.guard.apply_matrix(proposed)
            self.statusBar().showMessage(
                f"🎨 طیف روی {painted:,} گره کشیده شد.", 5000)

        self.canvas._update_qimage_cache()
        self.canvas.update()
        self.color_dock.refresh_table()
        self.update_info_panel()
        msg = f"{len(new_ids) - skipped} رنگ جدید به کارت رنگ اضافه شد."
        if skipped:
            msg += f" ({skipped} رنگ تکراری بود)"
        self.statusBar().showMessage(msg, 5000)
        self.mark_dirty("طیف گرادیان")

    def open_speckle_dialog(self):
        dlg = SpeckleDialog(parent=self)
        dlg.apply_speckle_removal.connect(self.on_speckle_removal_requested)
        dlg.exec()

    def on_speckle_removal_requested(self, max_island_size: int):
        m = self.canvas.model
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            # نام درست متد موتور
            cleaned_matrix = ColorProcessingEngine.remove_speckles(
                m.matrix, max_island_size=max_island_size
            )
        except Exception as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "خطا در فیلتر",
                                 f"اجرای فیلتر رفع لکه ناموفق بود:\n{e}")
            return
        else:
            QApplication.restoreOverrideCursor()

        # ثبت تاریخچه باید «قبل» از تغییر ماتریس انجام شود
        cleaned_matrix = cleaned_matrix.astype(np.uint8, copy=False)

        # فاز ۲: پیش‌نمایش تعداد گره‌های متأثر پیش از اعمال
        affected = m.guard.preview_affected(cleaned_matrix)
        if affected == 0:
            QMessageBox.information(
                self, "رفع لکه‌ها",
                "هیچ گره‌ای تغییر نمی‌کند.\n"
                "اگر قفل ویرایش روشن است، شاید لکه‌ها بیرون از ناحیه مجاز باشند."
            )
            return

        if m.guard.is_restricted():
            ask = QMessageBox.question(
                self, "تأیید رفع لکه‌ها",
                f"{m.guard.describe()}\n\n"
                f"{affected:,} گره تغییر خواهد کرد. ادامه می‌دهید؟",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes
            )
            if ask != QMessageBox.Yes:
                return

        self.canvas.commit_history(f"فیلتر رفع لکه‌ها (حداکثر {max_island_size} گره)")
        m.guard.apply_matrix(cleaned_matrix)
        self.statusBar().showMessage(f"🧽 {affected:,} گره اصلاح شد.", 5000)
        self.canvas._update_qimage_cache()
        self.canvas.update()
        self.color_dock.refresh_table()
        self.update_info_panel()
        self.mark_dirty("فیلتر رفع لکه‌ها")

    def open_perspective_dialog(self):
        init_img = getattr(self.ref_dock, "reference_image", None)
        dlg = PerspectiveDialog(initial_image=init_img, parent=self)
        dlg.warped_image_ready.connect(self.on_warped_image_received)
        dlg.exec()

    def on_warped_image_received(self, warped_img):
        self.ref_dock.set_image(warped_img)
        resp = QMessageBox.question(
            self, "تصویر اصلاح‌شده",
            "تصویر زاویه‌دار با موفقیت صاف گردید و در پنل راهنما قرار گرفت.\nآیا مایلید هم‌اکنون دیالوگ تبدیل این عکس به نقشه فرش (کاهش رنگ) باز شود؟",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes
        )
        if resp == QMessageBox.Yes:
            self.open_quantize_dialog()

    def open_text_dialog(self):
        dlg = TextToolDialog(parent=self)
        dlg.text_rendered.connect(self.on_text_rendered)
        dlg.exec()

    def on_text_rendered(self, text_mask, text_content):
        # امضای متد بوم حالا دو پارامتری است
        self.canvas.set_pending_text_mask(text_mask, text_content)
        self.statusBar().showMessage(
            f"متن «{text_content}» آماده شد. روی بوم کلیک کنید تا در محل دلخواه درج شود.", 6000
        )

    def open_checkered_pdf_dialog(self):
        dlg = CheckeredPdfDialog(self.canvas.model, parent=self)
        dlg.exec()

    def open_coding_pdf_dialog(self):
        dlg = CodingPdfDialog(self.canvas.model, parent=self)
        dlg.exec()

    def open_reverse_coding_dialog(self):
        dlg = ReverseCodingDialog(
            model_width=self.canvas.model.width,
            model_height=self.canvas.model.height,
            parent=self
        )
        dlg.matrix_parsed.connect(self.on_reverse_coding_parsed)
        dlg.exec()

    def on_reverse_coding_parsed(self, parsed_matrix):
        m = self.canvas.model
        raw = np.asarray(parsed_matrix)
        if raw.ndim != 2 or raw.shape != (m.height, m.width):
            QMessageBox.warning(
                self, "ابعاد نقشه نامعتبر",
                "ابعاد نقشه کدبندی‌شده با طرح فعلی یکسان نیست؛ هیچ تغییری اعمال نشد."
            )
            return
        if not np.issubdtype(raw.dtype, np.integer) or (raw.size and (
                int(raw.min()) < 0 or int(raw.max()) > 255)):
            QMessageBox.warning(
                self, "کد رنگ نامعتبر",
                "کدهای رنگ نقشه واردشده باید اعداد صحیح بین ۰ تا ۲۵۵ باشند."
            )
            return
        parsed_matrix = raw.astype(np.uint8, copy=False)

        # ورود کدبندی، جایگزینی کامل نقشه است؛ روی چندلایه یا زیر هر
        # محدودیت ویرایش نباید فقط بخشی از پروژه را بازنویسی کند.
        layers = getattr(m, "layers", None)
        if layers is not None and len(layers.layers) > 1:
            QMessageBox.warning(
                self, "ورود نقشه متوقف شد",
                "برای جلوگیری از تخت‌شدن یا از دست رفتن لایه‌ها، ابتدا "
                "لایه‌ها را یکی کنید و سپس نقشه کدبندی را وارد کنید."
            )
            return
        allowed = m.guard.active_mask()
        if allowed is not None and not bool(np.all(allowed)):
            QMessageBox.warning(
                self, "محدودیت ویرایش فعال است",
                "ورود نقشه کدبندی کل بوم را جایگزین می‌کند. ابتدا قفل‌ها، "
                "انتخاب محدودکننده و محدوده کاری را بردارید."
            )
            return

        # کدهای رنگی که در کارت رنگ نیستند را پیش از تغییر شناسایی کن.
        used = set(int(v) for v in np.unique(parsed_matrix))
        known = {int(p["id"]) for p in m.palette}
        unknown = sorted(used - known)
        if unknown:
            resp = QMessageBox.question(
                self, "کد رنگ ناشناخته",
                f"این کدهای رنگ در کارت رنگ فعلی وجود ندارند:\\n{unknown}\\n\\n"
                "آیا برای آن‌ها رنگ خاکستری موقت ساخته شود؟",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes
            )
            if resp != QMessageBox.Yes:
                return
            if len(m.palette) + len(unknown) > CarpetModel.MAX_PALETTE_COLORS:
                QMessageBox.warning(
                    self, "ظرفیت کارت رنگ",
                    "برای افزودن همه کدهای ناشناخته ظرفیت کافی در کارت رنگ وجود ندارد؛ "
                    "هیچ تغییری اعمال نشد."
                )
                return

        # تاریخچه باید قبل از تغییر ماتریس و پالت ثبت شود تا Undo هر دو را
        # به وضعیت قبلی برگرداند.
        self.canvas.commit_history("ورود نقشه کدبندی عددی")
        for cid in unknown:
            shade = 60 + (cid * 37) % 160
            m.palette.append({
                "id": int(cid),
                "rgb": (shade, shade, shade),
                "name": f"رنگ واردشده {cid}",
                "thread": "معمولی",
                "checked": True,
            })
        m.matrix = parsed_matrix
        self.canvas._update_qimage_cache()
        self.canvas.update()
        self.color_dock.refresh_table()
        self.update_info_panel()
        self.mark_dirty("کدبندی معکوس")

    def export_excel(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "خروجی آمار گره و رنگ به اکسل",
            f"{self.canvas.model.name}_color-knot-report.xlsx",
            "Excel Files (*.xlsx);;All Files (*.*)"
        )
        if not path:
            return
        if not path.lower().endswith(".xlsx"):
            path += ".xlsx"
        try:
            ExportEngine.export_color_knot_report(self.canvas.model, path)
            QMessageBox.information(self, "خروجی اکسل", f"گزارش آمار گره و رنگ با موفقیت ذخیره شد:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "خطا در خروجی اکسل", f"خطا در ایجاد فایل اکسل:\n{e}")

    def open_png_export_dialog(self):
        dlg = PngExportDialog(self.canvas.model, parent=self)
        dlg.exec()

    def open_customer_report_dialog(self):
        """برگه یک‌صفحه‌ای مشخصات طرح برای ارائه به مشتری — فاز ۱."""
        dlg = CustomerReportDialog(self.canvas.model, parent=self)
        dlg.exec()

    # =================================================================
    # فاز ۴: استودیوی چاپ حرفه‌ای
    # =================================================================
    def open_print_studio(self):
        dlg = PrintStudioDialog(self.canvas.model, parent=self)
        dlg.exec()

    # =================================================================
    # فاز ۳: استودیوی فیلتر تصویر
    # =================================================================
    def open_filter_studio(self):
        dlg = FilterStudioDialog(self.canvas.model, parent=self)
        dlg.filter_ready.connect(self.on_filter_ready)
        dlg.exec()

    def on_filter_ready(self, new_matrix, label: str):
        """نتیجه فیلتر آماده است — با رعایت قفل ویرایش روی نقشه بنشان."""
        m = self.canvas.model

        affected = m.guard.preview_affected(new_matrix)
        if affected == 0:
            QMessageBox.information(
                self, "فیلتر",
                "هیچ گره‌ای تغییر نکرد.\n"
                "اگر قفل ویرایش روشن است، شاید ناحیه مجاز خیلی کوچک باشد "
                "یا شدت فیلتر خیلی کم باشد."
            )
            return

        if m.guard.is_restricted():
            ask = QMessageBox.question(
                self, "تأیید اعمال فیلتر",
                f"{m.guard.describe()}\n\n"
                f"{affected:,} گره تغییر خواهد کرد. ادامه می‌دهید؟",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes
            )
            if ask != QMessageBox.Yes:
                return

        self.canvas.commit_history(label)
        m.guard.apply_matrix(new_matrix)

        self.canvas._cache_dirty = True
        self.canvas.model_updated.emit()
        self.canvas.update()
        self.color_dock.refresh_table()
        self.update_info_panel()
        self.mark_dirty(label)
        self.statusBar().showMessage(
            f"🎛 {label} روی {affected:,} گره اعمال شد.", 6000)
        
    # =================================================================
    # فاز ۲: قفل ویرایش (ماسک واقعی)
    # =================================================================
    def refresh_guard_status(self):
        """به‌روزرسانی نشانگر قفل در نوار وضعیت."""
        guard = self.canvas.model.guard
        # همگام‌سازی تیک کارت رنگ با وضعیت واقعی قفل
        self.color_dock.set_lock_checkbox(guard.lock_to_checked_colors)
        text = guard.describe()
        self.lbl_guard.setText(text)
        if guard.is_restricted():
            self.lbl_guard.setStyleSheet(
                "padding:1px 8px; border-radius:4px; font-weight:bold;"
                "background:#7d4e00; color:#ffd479;"
            )
        else:
            self.lbl_guard.setStyleSheet(
                "padding:1px 8px; border-radius:4px; font-weight:bold;"
                "background:#1f3d24; color:#7ee787;"
            )
        # بوم را تازه کن تا کم‌رنگ‌سازی نواحی قفل درست دیده شود
        self.canvas._cache_dirty = True
        self.canvas.update()

    def on_dock_lock_toggled(self, checked: bool):
        """تیک قفل در کارت رنگ زده شد — منوی اصلی را هم همگام کن."""
        if self.act_lock_colors.isChecked() != checked:
            self.act_lock_colors.setChecked(checked)   # خودش قفل را اعمال می‌کند
        else:
            self.canvas.set_lock_to_checked_colors(checked)

    def unlock_all_edits(self):
        """برداشتن هر دو قفل و بازگشت به ویرایش آزاد روی کل نقشه."""
        self.act_lock_colors.setChecked(False)
        self.act_lock_selection.setChecked(False)
        self.canvas.model.guard.lock_to_checked_colors = False
        self.canvas.model.guard.lock_to_selection = False
        self.refresh_guard_status()
        self.statusBar().showMessage(
            "🔓 همه قفل‌ها برداشته شد — ویرایش روی کل نقشه آزاد است.", 4000)

    def show_guard_report(self):
        """گزارش کامل ناحیه‌ای که هم‌اکنون قابل ویرایش است."""
        m = self.canvas.model
        guard = m.guard
        allowed = guard.allowed_knot_count()
        total = int(m.matrix.size)
        pct = allowed / max(1, total) * 100.0

        counts = m.masked_color_counts()
        rows = [(cid, n) for cid, n in counts.items() if n > 0]
        rows.sort(key=lambda t: -t[1])

        lines = []
        for cid, n in rows[:15]:
            p = m.get_color_by_id(cid)
            nm = p.get("name", "") if p else ""
            share = n / max(1, allowed) * 100.0
            lines.append(
                f"<tr><td>{cid}</td><td>{nm}</td>"
                f"<td align='left'>{n:,}</td>"
                f"<td align='left'>{share:.1f}٪</td></tr>"
            )
        more = (f"<p>... و {len(rows) - 15} رنگ دیگر</p>"
                if len(rows) > 15 else "")

        QMessageBox.information(
            self, "گزارش ناحیه قابل ویرایش",
            f"<div dir='rtl'>"
            f"<p><b>{guard.describe()}</b></p>"
            f"<p>گره‌های قابل ویرایش: <b>{allowed:,}</b> از {total:,} "
            f"({pct:.2f}٪ از نقشه)</p>"
            f"<p>معادل مقاط: <b>{allowed / max(1, m.knot_per_maghat):.2f}</b></p>"
            f"<hr><p><b>تفکیک رنگ‌ها در این ناحیه:</b></p>"
            f"<table cellpadding='4'>"
            f"<tr><th>کد</th><th>نام رنگ</th><th>تعداد گره</th><th>سهم</th></tr>"
            + "".join(lines) +
            f"</table>{more}</div>"
        )

    def fill_allowed_area(self):
        """پر کردن کل ناحیه مجاز با رنگ فعال قلم."""
        m = self.canvas.model
        guard = m.guard

        if not guard.is_restricted():
            ask = QMessageBox.question(
                self, "پر کردن کل نقشه",
                "هیچ قفلی فعال نیست، پس <b>کل نقشه</b> با رنگ فعال پر می‌شود.<br>"
                "مطمئن هستید؟",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No
            )
            if ask != QMessageBox.Yes:
                return

        cid = self.canvas.active_color_id
        p = m.get_color_by_id(cid)
        name = p.get("name", "") if p else str(cid)

        self.canvas.commit_history(f"پر کردن ناحیه مجاز با «{name}»")
        painted = m.fill_masked(cid)

        self.canvas._cache_dirty = True
        self.canvas.model_updated.emit()
        self.canvas.update()
        self.color_dock.refresh_table()
        self.update_info_panel()
        self.mark_dirty("پر کردن ناحیه مجاز")
        self.statusBar().showMessage(
            f"🪣 {painted:,} گره با رنگ «{name}» پر شد.", 5000)
    # =================================================================
    # فاز ۱: مدیریت میزکار (چیدمان پنجره‌ها، داک‌ها و نوار ابزارها)
    # =================================================================
    def build_panels_menu(self):
        """ساخت منوی روشن/خاموش کردن پنل‌های کناری و نوار ابزارها."""
        self.menu_panels.clear()
        for dock in self.findChildren(QDockWidget):
            self.menu_panels.addAction(dock.toggleViewAction())
        self.menu_panels.addSeparator()
        for bar in self.findChildren(QToolBar):
            self.menu_panels.addAction(bar.toggleViewAction())

    def _set_workspace_autosave(self, enabled: bool):
        self._workspace_autosave = bool(enabled)
        self._settings.setValue("workspace/autosave",
                                "true" if enabled else "false")

    def save_workspace(self, silent: bool = False):
        """ذخیره اندازه پنجره و محل همه داک‌ها و نوار ابزارها."""
        try:
            self._settings.setValue("workspace/geometry", self.saveGeometry())
            self._settings.setValue("workspace/state", self.saveState())
            self._settings.sync()
        except Exception as e:
            if not silent:
                QMessageBox.warning(self, "میزکار",
                                    f"ذخیره چیدمان ناموفق بود:\n{e}")
            return
        if not silent:
            self.statusBar().showMessage(
                "✅ چیدمان فعلی میزکار ذخیره شد.", 4000)

    def load_workspace(self, silent: bool = False):
        """بازگرداندن چیدمان ذخیره‌شده میزکار."""
        geo = self._settings.value("workspace/geometry")
        state = self._settings.value("workspace/state")

        if not geo and not state:
            if not silent:
                QMessageBox.information(
                    self, "میزکار",
                    "هنوز هیچ چیدمانی ذخیره نشده است.\n"
                    "اول از منوی «نمایش ← میزکار» گزینه «ذخیره چیدمان فعلی» را بزنید."
                )
            return

        try:
            if geo:
                self.restoreGeometry(geo)
            if state:
                self.restoreState(state)
        except Exception as e:
            if not silent:
                QMessageBox.warning(self, "میزکار",
                                    f"بازگرداندن چیدمان ناموفق بود:\n{e}")
            return

        if not silent:
            self.statusBar().showMessage(
                "✅ چیدمان ذخیره‌شده میزکار بازگردانده شد.", 4000)

    def reset_workspace(self):
        """بازگشت به چیدمان کارخانه‌ای برنامه."""
        ask = QMessageBox.question(
            self, "بازنشانی میزکار",
            "چیدمان پنل‌ها و نوار ابزارها به حالت اولیه برنامه برگردد؟",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if ask != QMessageBox.Yes:
            return

        if self._default_geometry is not None:
            self.restoreGeometry(self._default_geometry)
        if self._default_state is not None:
            self.restoreState(self._default_state)

        for dock in self.findChildren(QDockWidget):
            dock.setVisible(True)
        for bar in self.findChildren(QToolBar):
            bar.setVisible(True)

        self._settings.remove("workspace/geometry")
        self._settings.remove("workspace/state")
        self.statusBar().showMessage("♻ چیدمان میزکار به حالت اولیه برگشت.", 4000)

    def show_about(self):
        QMessageBox.about(
            self, "درباره CarpetStudio",
            f"<h3>CarpetStudio v{project_io.APP_VERSION}</h3>"
            "<p>استودیوی جامع و هوشمند طراحی، ویرایش، کدبندی و محاسبات نساجی "
            "نقشه فرش دستباف و ماشینی</p>"
            "<p>پشتیبانی از نقشه شطرنجی برداری، خروجی کدبندی، کتابخانه پالت و موتیف، "
            "استمپ کلونر، طیف‌ساز ریاضی و اصلاح پرسپکتیو</p>"
        )

    # مدیریت پروژه، ذخیره، بازیابی و فایل‌های اخیر
    def mark_dirty(self, label: str = ""):
        self._set_dirty(True)

    def _set_dirty(self, value: bool):
        value = bool(value)
        if value == self._is_dirty:
            return
        self._is_dirty = value
        self.update_window_title()

    def update_window_title(self):
        m = self.canvas.model
        dirty_mark = " ●" if self._is_dirty else ""
        if self.current_project_path:
            fname = os.path.basename(self.current_project_path)
            self.setWindowTitle(f"CarpetStudio - {m.name}{dirty_mark}  [{fname}]")
        else:
            self.setWindowTitle(f"CarpetStudio - {m.name}{dirty_mark}  (ذخیره نشده)")

    def adopt_model(self, model: CarpetModel, path=None, dirty: bool = False, history_label: str = "طرح جدید"):
        """نشاندن یک مدل جدید (طرح تازه، بازشده یا بازیابی‌شده) روی کل رابط کاربری."""
        self.canvas.set_model(model)
        self.color_dock.set_model(model)
        # فاز ۵: پنل لایه‌ها هم باید به مدل تازه وصل شود
        if hasattr(self, "layers_dock"):
            self.layers_dock.model = model
            self.layers_dock.refresh()
        model.history.reset(model, history_label)
        self.current_project_path = path
        self.update_info_panel()
        first_color = model.palette[1]["id"] if len(model.palette) > 1 else 0
        self.canvas.set_active_color(first_color)
        self.color_dock.active_color_id = first_color
        self.update_active_color_ui(first_color)
        self._set_dirty(dirty)
        self.update_window_title()
        if path:
            self._push_recent(path)
        self.refresh_history_dock()

    def maybe_save(self) -> bool:
        """اگر تغییری ذخیره‌نشده باشد از کاربر می‌پرسد. False یعنی انصراف از ادامه."""
        if not self._is_dirty:
            return True
        m = self.canvas.model
        resp = QMessageBox.question(
            self, "ذخیره تغییرات",
            f"طرح «{m.name}» تغییر کرده است. آیا مایلید پیش از ادامه ذخیره شود؟",
            QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Save
        )
        if resp == QMessageBox.StandardButton.Save:
            return self.save_project()
        elif resp == QMessageBox.StandardButton.Discard:
            return True
        return False

    def save_project(self) -> bool:
        if not self.current_project_path:
            return self.save_project_as()
        return self._save_to_path(self.current_project_path)

    def save_project_as(self) -> bool:
        m = self.canvas.model
        default_name = f"{m.name}.cstudio" if m.name else "carpet_project.cstudio"
        path, _ = QFileDialog.getSaveFileName(
            self, "ذخیره طرح فرش", default_name,
            "CarpetStudio Projects (*.cstudio *.zip);;All Files (*.*)"
        )
        if not path:
            return False
        path = project_io.ensure_suffix(path, ".cstudio")
        return self._save_to_path(path)

    def _save_to_path(self, path: str) -> bool:
        m = self.canvas.model
        try:
            project_io.save_project(m, path, is_autosave=False)
            self.current_project_path = path
            self._set_dirty(False)
            self._push_recent(path)
            self._clear_autosave()
            self.update_window_title()
            self.statusBar().showMessage(f"طرح با موفقیت ذخیره شد: {os.path.basename(path)}", 5000)
            return True
        except Exception as e:
            QMessageBox.critical(self, "خطا در ذخیره طرح", f"ذخیره فایل با خطا مواجه شد:\n{e}")
            return False

    def open_project_dialog(self):
        if not self.maybe_save():
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "باز کردن فایل طرح فرش", "",
            "CarpetStudio Projects (*.cstudio *.zip);;All Files (*.*)"
        )
        if not path:
            return
        self.open_project_file(path)

    def open_project_file(self, file_path: str):
        if not os.path.exists(file_path):
            QMessageBox.warning(self, "فایل یافت نشد", f"فایل موردنظر پیدا نشد:\n{file_path}")
            return
        try:
            model = project_io.load_project(file_path)
            self.adopt_model(model, path=file_path, dirty=False, history_label="باز کردن طرح")
            self._clear_autosave()
            self.statusBar().showMessage(f"طرح با موفقیت باز شد: {os.path.basename(file_path)}", 5000)
        except Exception as e:
            QMessageBox.critical(self, "خطا در باز کردن طرح", f"فایل پروژه قابل خواندن نیست یا آسیب دیده است:\n{e}")

    # منوی فایل‌های اخیر
    def _push_recent(self, file_path: str):
        recents = self._read_recent_list()
        file_path = os.path.abspath(file_path)
        if file_path in recents:
            recents.remove(file_path)
        recents.insert(0, file_path)
        recents = recents[:10]
        self._write_recent_list(recents)
        self.rebuild_recent_menu()

    def rebuild_recent_menu(self):
        """بازسازی منوی «پروژه‌های اخیر».

        نکته مهم: این تابع منو را clear() می‌کند و اکشن‌های قبلی را
        نابود می‌سازد. اگر همین حالا داخل کلیکِ یکی از همان اکشن‌ها
        باشیم، آن شیء وسط اجرای خودش از بین می‌رود و Qt این خطا را
        می‌دهد:
            RuntimeError: Internal C++ object (QAction) already deleted
        برای همین اگر بازسازی در میانه یک کلیک درخواست شود، آن را به
        بعد از پایان کلیک موکول می‌کنیم.
        """
        if getattr(self, "_in_recent_click", False):
            self._recent_rebuild_pending = True
            return
        self._recent_rebuild_pending = False

        self.menu_recent.clear()
        recents = self._read_recent_list()
        if not recents:
            act_empty = self.menu_recent.addAction("هیچ فایلی اخیراً باز نشده است")
            act_empty.setEnabled(False)
            return

        seen = set()
        for path in recents:
            key = os.path.normcase(os.path.abspath(path))
            if key in seen:          # جلوگیری از گزینه تکراری
                continue
            seen.add(key)
            fname = os.path.basename(path)
            act = self.menu_recent.addAction(f"📄 {fname}")
            act.setStatusTip(path)
            act.setData(path)
            act.triggered.connect(lambda ch=False, p=path: self._open_recent_file(p))

    def _open_recent_file(self, path: str):
        """باز کردن یک فایل از فهرست اخیر.

        در طول این عملیات پرچمی روشن می‌شود تا منو وسط کار بازسازی
        (و اکشن جاری نابود) نشود. بازسازی بعد از پایان کار انجام می‌گیرد.
        """
        self._in_recent_click = True
        try:
            if not self.maybe_save():
                return
            self.open_project_file(path)
        finally:
            self._in_recent_click = False
            if getattr(self, "_recent_rebuild_pending", False):
                # حالا که از دست اکشن خارج شده‌ایم، امن است
                QTimer.singleShot(0, self.rebuild_recent_menu)

    def _read_recent_list(self) -> list:
        cfg = os.path.join(project_io.get_autosave_dir(), "recent_files.txt")
        if not os.path.exists(cfg):
            return []
        try:
            with open(cfg, "r", encoding="utf-8") as f:
                out, seen = [], set()
                for line in f:
                    q = line.strip()
                    if not q or not os.path.exists(q):
                        continue
                    # مسیرها را یکسان‌سازی می‌کنیم وگرنه یک فایل چند بار
                    # در فهرست «اخیر» تکرار می‌شود (روی ویندوز حتی با
                    # تفاوت بزرگی/کوچکی حروف).
                    key = os.path.normcase(os.path.abspath(q))
                    if key in seen:
                        continue
                    seen.add(key)
                    out.append(os.path.abspath(q))
                return out
        except Exception:
            return []

    def _write_recent_list(self, recents: list):
        cfg = os.path.join(project_io.get_autosave_dir(), "recent_files.txt")
        try:
            with open(cfg, "w", encoding="utf-8") as f:
                for r in recents:
                    f.write(r + "\n")
        except Exception:
            pass

    # سیستم ذخیره خودکار
    def build_autosave_menu(self):
        self.menu_autosave.clear()
        intervals = [
            (1, "هر ۱ دقیقه"),
            (2, "هر ۲ دقیقه"),
            (5, "هر ۵ دقیقه (پیش‌فرض)"),
            (10, "هر ۱۰ دقیقه"),
            (0, "غیرفعال"),
        ]
        group = QActionGroup(self)
        group.setExclusive(True)

        for minutes, label in intervals:
            act = self.menu_autosave.addAction(label)
            act.setCheckable(True)
            act.setData(minutes)
            if minutes == self._autosave_minutes:
                act.setChecked(True)
            act.triggered.connect(lambda ch=False, m=minutes: self._set_autosave_interval(m))
            group.addAction(act)

    def _set_autosave_interval(self, minutes: int):
        self._autosave_minutes = minutes
        self._settings.setValue("autosave_minutes", minutes)
        self.apply_autosave_interval(minutes)
        msg = f"ذخیره خودکار روی {minutes} دقیقه تنظیم شد." if minutes > 0 else "ذخیره خودکار غیرفعال گردید."
        self.statusBar().showMessage(msg, 4000)

    def apply_autosave_interval(self, minutes: int):
        if minutes <= 0:
            self.autosave_timer.stop()
        else:
            self.autosave_timer.setInterval(minutes * 60 * 1000)
            self.autosave_timer.start()

    def _autosave_path(self) -> str:
        # یک نام واحد برای ذخیره خودکار در کل برنامه (رفع ناهماهنگی نام‌گذاری)
        return project_io.get_autosave_path()

    def perform_autosave(self):
        if not self._is_dirty:
            return
        m = self.canvas.model
        auto_path = self._autosave_path()
        try:
            project_io.save_project(m, auto_path, is_autosave=True)
            self.statusBar().showMessage(f"ذخیره اضطراری خودکار انجام شد ({m.name})", 3000)
        except Exception as e:
            self.statusBar().showMessage(f"خطای ذخیره خودکار: {e}", 3000)

    def _clear_autosave(self):
        auto_path = self._autosave_path()
        if os.path.exists(auto_path):
            try:
                os.remove(auto_path)
            except Exception:
                pass

    def check_emergency_recovery(self):
        auto_path = self._autosave_path()
        if not os.path.exists(auto_path):
            return

        resp = QMessageBox.question(
            self, "بازیابی اضطراری طرح",
            "یک نسخه پشتیبان از تغییرات ذخیره‌نشده نشست قبلی شناسایی شد.\nآیا مایلید طرح بازیابی شود؟",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes
        )

        if resp == QMessageBox.StandardButton.Yes:
            try:
                restored_model = project_io.load_project(auto_path)
                meta = project_io.read_project_info(auto_path)
                target_path = meta.get("original_path") if meta else None
                self.adopt_model(restored_model, path=target_path, dirty=True, history_label="بازیابی نسخه اضطراری")
                self.statusBar().showMessage("طرح با موفقیت از نسخه پشتیبان بازیابی شد.", 6000)
            except Exception as e:
                QMessageBox.warning(self, "خطا در بازیابی", f"بازیابی نسخه اضطراری با خطا مواجه شد:\n{e}")
                self._clear_autosave()
        else:
            self._clear_autosave()

    def closeEvent(self, event):
        if not self.maybe_save():
            event.ignore()
            return
        # فاز ۱: ذخیره خودکار چیدمان میزکار هنگام خروج
        if self._workspace_autosave:
            self.save_workspace(silent=True)
        if not self._is_dirty:
            self._clear_autosave()
        event.accept()

    # مدیریت داک تاریخچه مراحل
    def refresh_history_dock(self):
        self.history_dock.refresh_history(self.canvas.model.history)

    def on_history_jump(self, target_index: int):
        self.canvas.jump_to_history(target_index)
        self.color_dock.refresh_table()
        self.update_info_panel()
        self.refresh_history_dock()
        self._set_dirty(True)

    def on_history_clear(self):
        resp = QMessageBox.question(
            self, "پاکسازی تاریخچه",
            "آیا از پاک کردن تاریخچه مراحل واگرد مطمئن هستید؟ وضعیت فعلی طرح به عنوان نقطه شروع جدید تعیین می‌شود.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if resp == QMessageBox.StandardButton.Yes:
            self.canvas.clear_history()
            self.refresh_history_dock()