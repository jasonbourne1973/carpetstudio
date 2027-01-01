# -*- coding: utf-8 -*-
"""
اتصال قابلیت‌های فاز ۶ به پنجره اصلی
=========================================
همه کارهای فاز ۶ اینجا انجام می‌شود تا فایل main_window.py تقریباً
دست‌نخورده بماند و خطر خرابی کم شود.

فقط یک خط به main_window.py اضافه می‌شود:

        from ui.phase6_integration import install_phase6
        install_phase6(self)

قابلیت‌هایی که نصب می‌کند:
    ۱) مدیریت کلیدهای میانبر
    ۲) مقایسه چند نقشه و چند کارت رنگ
    ۳) چرخش آزاد با زاویه دلخواه
    ۴) انتخاب رنگ‌های مشابه (ΔE)
    ۵) گزارش مساحت و توزیع رنگ
    ۶) درج عکس داخل نقشه فعلی روی لایه جدید
    ۷) تغییر نام گزینه «کاهش رنگ» به نام قابل‌فهم
"""
import numpy as np

from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QMessageBox, QApplication, QDialog
from PySide6.QtCore import Qt

from core.shortcut_manager import ShortcutManager
from core.transform_tools import rotate_free
from ui.dialogs.shortcut_dialog import ShortcutDialog
from ui.dialogs.compare_dialog import CompareDialog
from ui.dialogs.transform_dialogs import FreeRotateDialog, SimilarColorDialog
from ui.dialogs.area_report_dialog import AreaReportDialog
from ui.dialogs.image_to_layer_dialog import ImageToLayerDialog


# ===========================================================================
def install_phase6(win):
    """نصب همه قابلیت‌های فاز ۶ روی پنجره اصلی.

    هر مرحله جداگانه محافظت شده است: اگر یکی از مراحل به هر دلیلی
    شکست بخورد، بقیه قابلیت‌ها همچنان نصب می‌شوند و برنامه بالا می‌آید.
    """
    steps = [
        ("تغییر نام گزینه تبدیل عکس", _rename_existing),
        ("ساخت اکشن‌ها",              _make_actions),
        ("افزودن به منوها",           _add_to_menus),
        ("کلیدهای ابزار",             _install_tool_keys),
        ("مدیر کلیدهای میانبر",       _install_shortcut_manager),
    ]
    failed = []
    for title, fn in steps:
        try:
            fn(win)
        except Exception as e:
            failed.append(f"{title}: {type(e).__name__}: {e}")
    if failed:
        win._phase6_errors = failed
        try:
            import sys
            for f in failed:
                print("[فاز ۶] هشدار —", f, file=sys.stderr)
        except Exception:
            pass
    return not failed


# ===========================================================================
def _rename_existing(win):
    """گزینه «کاهش رنگ هوشمند» اسم فنی داشت و کاربرها پیدایش نمی‌کردند.

    اسمش را به کاری که واقعاً می‌کند تغییر می‌دهیم.
    """
    act = getattr(win, "act_quantize", None)
    if act is not None:
        act.setText("🖼 تبدیل عکس به نقشه فرش (پروژه جدید)...")
        act.setStatusTip(
            "یک عکس را به نقشه گره‌ای فرش تبدیل می‌کند و پروژه جدید می‌سازد")
        act.setToolTip("تبدیل عکس به نقشه فرش — پروژه جدید می‌سازد")


# ===========================================================================
def _make_actions(win):
    win.act_img_to_layer = QAction("🧩 درج عکس در نقشه فعلی (لایه جدید)...", win)
    win.act_img_to_layer.setStatusTip(
        "عکس را روی یک لایه تازه داخل همین نقشه می‌گذارد بدون از بین رفتن طرح فعلی")
    win.act_img_to_layer.triggered.connect(lambda: open_image_to_layer(win))

    win.act_rot_free = QAction("🔄 چرخش آزاد با زاویه دلخواه...", win)
    win.act_rot_free.setStatusTip("چرخش کل نقشه با هر زاویه‌ای، نه فقط ۹۰ درجه")
    win.act_rot_free.triggered.connect(lambda: open_free_rotate(win))

    win.act_similar_colors = QAction("🎯 انتخاب رنگ‌های مشابه (ΔE)...", win)
    win.act_similar_colors.setStatusTip(
        "همه گره‌های هم‌خانواده یک رنگ را با معیار علمی ΔE انتخاب می‌کند")
    win.act_similar_colors.triggered.connect(lambda: open_similar_colors(win))

    win.act_crop = QAction("✂️ برش نقشه (انتخابی / هوشمند)...", win)
    win.act_crop.setStatusTip(
        "نقشه را به محدوده انتخاب‌شده می‌برد یا حاشیه خالی را خودکار حذف می‌کند")
    win.act_crop.triggered.connect(lambda: open_crop(win))

    win.act_master_palette = QAction("🎨 تبدیل به پالت مرجع ۲۵۶ رنگ...", win)
    win.act_master_palette.setStatusTip(
        "نقشه یا عکس را به رنگ‌های پالت استاندارد تبدیل می‌کند و "
        "امکان کاهش تعداد رنگ را می‌دهد")
    win.act_master_palette.triggered.connect(lambda: open_master_palette(win))

    win.act_area_report = QAction("📐 گزارش مساحت و آمار رنگ...", win)
    win.act_area_report.setStatusTip(
        "مساحت واقعی، تعداد گره و سهم هر رنگ در نقشه")
    win.act_area_report.triggered.connect(lambda: open_area_report(win))

    win.act_compare = QAction("🔍 مقایسه چند نقشه و کارت رنگ...", win)
    win.act_compare.setStatusTip("چند فایل نقشه را کنار هم ببینید و پالتشان را مقایسه کنید")
    win.act_compare.triggered.connect(lambda: open_compare(win))

    win.act_shortcuts = QAction("⌨ مدیریت کلیدهای میانبر...", win)
    win.act_shortcuts.setStatusTip("کلید میانبر هر کار را به سلیقه خودتان تغییر دهید")
    win.act_shortcuts.triggered.connect(lambda: open_shortcuts(win))


# ===========================================================================
def _menu_alive(m):
    """آیا این شیء QMenu هنوز در سمت ++C زنده است؟

    روی بعضی نسخه‌های PySide6 ممکن است منویی که فقط در متغیر محلی نگه
    داشته شده جمع‌آوری زباله شود. در آن حالت هر تماسی با آن خطای
    «Internal C++ object already deleted» می‌دهد. اینجا قبل از استفاده
    بررسی می‌کنیم تا برنامه هرگز کرش نکند.
    """
    if m is None:
        return False
    try:
        import shiboken6
        if not shiboken6.isValid(m):
            return False
    except Exception:
        pass
    try:
        m.actions()          # تماس واقعی؛ اگر نابود شده باشد خطا می‌دهد
        return True
    except RuntimeError:
        return False


def _safe_add(menu, action, separator: bool = False) -> bool:
    """افزودن امن یک گزینه به منو. اگر منو نابود شده باشد False می‌دهد."""
    if not _menu_alive(menu):
        return False
    try:
        if separator:
            menu.addSeparator()
        menu.addAction(action)
        return True
    except RuntimeError:
        return False


def _add_to_menus(win):
    """افزودن گزینه‌ها به منوها — بدون دست زدن به ساختار موجود."""
    mb = win.menuBar()
    if not hasattr(win, "_menus"):
        win._menus = {}
    menus = {}

    # منبع اصلی و مطمئن: منوهایی که main_window عمداً روی self نگه داشته.
    # این‌ها هرگز جمع‌آوری زباله نمی‌شوند.
    for title, m in list(getattr(win, "_menus", {}).items()):
        if _menu_alive(m):
            menus[title] = m

    # منبع کمکی: پیمایش نوار منو — فقط برای نسخه‌های قدیمی‌تر برنامه
    # که هنوز _menus ندارند. اگر از منابع بالا چیزی پیدا شده باشد،
    # اصلاً سراغ این نمی‌رویم تا به اشیای مشکوک دست نزنیم.
    if not menus:
        try:
            bar_actions = list(mb.actions())
        except RuntimeError:
            bar_actions = []
        for act in bar_actions:
            try:
                m = act.menu()
            except RuntimeError:
                continue
            if not _menu_alive(m):
                continue
            try:
                txt = act.text()
            except RuntimeError:
                continue
            if txt not in menus:
                menus[txt] = m

    def find(*keywords):
        for title, m in menus.items():
            for k in keywords:
                if k in title:
                    return m
        return None

    m_proc = find("پردازش")
    m_edit = find("ویرایش")
    m_file = find("پرونده", "File")
    m_view = find("نمایش", "View")

    added = set()

    if m_proc is not None:
        if _safe_add(m_proc, win.act_img_to_layer, separator=True):
            added.add("img")
        if _safe_add(m_proc, win.act_compare):
            added.add("cmp")

    if m_edit is not None:
        if _safe_add(m_edit, win.act_rot_free, separator=True):
            added.add("rot")
        if _safe_add(m_edit, win.act_similar_colors):
            added.add("sim")
        if _safe_add(m_edit, win.act_master_palette):
            added.add("mp")
        if _safe_add(m_edit, win.act_crop):
            added.add("crop")

    if m_file is not None:
        # نباید زیر «خروج» بیفتد. آن را کنار بقیه خروجی‌ها می‌گذاریم:
        # داخل زیرمنوی «خروجی‌ها و چاپ» اگر پیدا شد، وگرنه بالای «خروج».
        #
        # نکته مهم: اینجا با «زیرمنو» کار می‌کنیم، نه منوی اصلی.
        # زیرمنوها هم ممکن است نابود شده باشند، پس دقیقاً مثل منوی
        # اصلی باید با _menu_alive بررسی شوند. نبودِ همین بررسی باعث
        # هشدار «QMenu already deleted» روی ویندوز می‌شد.
        m_exp = None
        quit_act = None
        try:
            file_actions = list(m_file.actions())
        except RuntimeError:
            file_actions = []
        for a in file_actions:
            try:
                sub = a.menu()
                txt = a.text()
            except RuntimeError:
                continue
            if _menu_alive(sub) and ("خروجی" in txt or "چاپ" in txt):
                m_exp = sub
            if sub is None and "خروج" in txt and "خروجی" not in txt:
                quit_act = a
        if m_exp is not None:
            _safe_add(m_exp, win.act_area_report, separator=True)
        elif quit_act is not None:
            try:
                m_file.insertAction(quit_act, win.act_area_report)
                m_file.insertSeparator(quit_act)
            except RuntimeError:
                _safe_add(m_file, win.act_area_report, separator=True)
        else:
            _safe_add(m_file, win.act_area_report, separator=True)

    if m_view is not None:
        if _safe_add(m_view, win.act_shortcuts, separator=True):
            added.add("sc")

    # اگر چیزی جا افتاد، یک منوی جداگانه بساز تا هیچ قابلیتی گم نشود
    if not {"img", "cmp", "rot", "sim"} <= added:
        try:
            m_extra = mb.addMenu("ابزارهای پیشرفته")
            win._menus["ابزارهای پیشرفته"] = m_extra   # نگه‌داشتن ارجاع
            for a in (win.act_img_to_layer, win.act_compare, win.act_rot_free,
                      win.act_similar_colors, win.act_master_palette,
                      win.act_crop,
                      win.act_area_report,
                      win.act_shortcuts):
                m_extra.addAction(a)
        except Exception:
            pass


# ===========================================================================
def open_master_palette(win):
    """باز کردن پنجره تبدیل به پالت مرجع و اعمال نتیجه روی نقشه."""
    from ui.dialogs.master_palette_dialog import MasterPaletteDialog
    from PySide6.QtWidgets import QMessageBox
    import numpy as np

    # اگر فایل پالت نصب نشده باشد، پیام روشن بده نه خطای گنگ
    try:
        from core import master_palette as _MP
        _MP.load_master_palette()
    except FileNotFoundError as e:
        QMessageBox.warning(win, "فایل پالت پیدا نشد", str(e))
        return
    except Exception as e:
        QMessageBox.warning(
            win, "خطا در خواندن پالت",
            f"فایل پالت خوانده نشد:\n{e}")
        return

    model = win.canvas.model
    dlg = MasterPaletteDialog(model, parent=win)
    if not dlg.exec():
        return
    if dlg.result_idx is None:
        return

    colors, codes = dlg.result_palette()
    # ساخت پالت تازه برای مدل: کد جدید = ترتیب در پالت نهایی
    remap = {c: i for i, c in enumerate(codes)}
    new_matrix = np.zeros_like(dlg.result_idx, dtype=np.uint8)
    for old, new in remap.items():
        new_matrix[dlg.result_idx == old] = new

    new_palette = []
    for i, c in enumerate(colors):
        new_palette.append({
            "id": i,
            "rgb": tuple(int(v) for v in c["rgb"]),
            "name": c["name"],
            "thread": c.get("thread", "معمولی"),
            "checked": True,
        })

    # تبدیل پالت یک عملیات سراسری روی شناسه رنگ‌هاست؛ اعمال ناقص آن
    # در پروژه چندلایه یا زیر قفل‌ها می‌تواند شناسه‌های نامعتبر بسازد.
    layers = getattr(model, "layers", None)
    if layers is not None and len(layers) > 1:
        QMessageBox.warning(
            win, "تبدیل پالت متوقف شد",
            "برای جلوگیری از ناسازگاری شناسه رنگ در لایه‌های مختلف، "
            "ابتدا لایه‌ها را یکی کنید و سپس تبدیل پالت را انجام دهید.")
        return

    allowed = model.guard.active_mask()
    if allowed is not None and not bool(np.all(allowed)):
        QMessageBox.warning(
            win, "قفل ویرایش فعال است",
            "تبدیل پالت مرجع کل نقشه را تغییر می‌دهد. ابتدا قفل رنگ، "
            "قفل محدوده و محدودیت محدوده کاری را بردارید.")
        return

    # تاریخچه باید *قبل* از تغییر ثبت شود تا واگرد به وضعیت قبلی برگردد.
    win.canvas.commit_history("تبدیل به پالت مرجع")
    model.guard.apply_matrix(new_matrix)
    model.palette = new_palette
    win.canvas.update()
    win.color_dock.set_model(model)
    try:
        win._set_dirty(True)
    except Exception:
        pass
    win.statusBar().showMessage(
        f"نقشه به {len(new_palette)} رنگ از پالت مرجع تبدیل شد.", 6000)


def open_crop(win):
    """برش نقشه: انتخابی، هوشمند یا دستی."""
    from ui.dialogs.crop_dialog import CropDialog
    from core import crop_tools as CT
    from PySide6.QtWidgets import QMessageBox

    model = win.canvas.model
    sel = getattr(win.canvas, "selection_mask", None)
    dlg = CropDialog(model, selection_mask=sel, parent=win)
    if not dlg.exec():
        return

    box = dlg.result_box()
    dl, dt, dr, db = CT.crop_deltas(model.width, model.height, box)
    if (dl, dt, dr, db) == (0, 0, 0, 0):
        return
    try:
        win.canvas.commit_history("برش نقشه")
        model.resize_canvas(dl, dt, dr, db)
    except Exception as e:
        QMessageBox.warning(win, "برش ناموفق", str(e))
        return

    try:
        win.canvas.clear_selection()
    except Exception:
        pass
    win.canvas._cache_dirty = True
    win.canvas.update()
    try:
        win._set_dirty(True)
    except Exception:
        pass
    win.statusBar().showMessage(
        f"نقشه به {model.width} × {model.height} گره بریده شد.", 6000)


def _install_tool_keys(win):
    """کلیدهای تک‌حرفی انتخاب ابزار.

    روی دکمه‌های نوار ابزار نوشته شده «قلاب (P)»، «پاک‌کن (E)» و ...
    ولی این کلیدها هرگز واقعاً تعریف نشده بودند و کار نمی‌کردند.
    اینجا واقعاً فعالشان می‌کنیم تا نوشته روی دکمه درست از آب دربیاید.
    """
    from core.tools import ToolType
    pairs = [
        ("P", ToolType.HOOK_PEN,     "act_tool_pen",    "✏ ابزار قلاب رنگ"),
        ("E", ToolType.ERASER,       "act_tool_eraser", "🧹 ابزار پاک‌کن"),
        ("G", ToolType.FLOOD_FILL,   "act_tool_fill",   "🪣 ابزار سطل رنگ"),
        ("S", ToolType.STAMP_CLONE,  "act_tool_stamp",  "📸 ابزار استمپ"),
        ("C", ToolType.CIRCLE_ARC,   "act_tool_circle", "⚪ ابزار کمان و دایره"),
        ("B", ToolType.BEZIER_CURVE, "act_tool_curve",  "〰 ابزار منحنی بزیه"),
        ("M", ToolType.RECT_SELECT,  "act_tool_select", "⬚ ابزار انتخاب محدوده"),
        ("W", ToolType.MAGIC_SELECT, "act_tool_magic",  "🪄 عصای جادویی"),
        ("I", ToolType.PICKER,       "act_tool_picker", "💉 قطره‌چکان"),
        ("T", ToolType.TEXT,         "act_tool_text",   "✍ ابزار متن و کتیبه"),
    ]
    for key, tool, attr, label in pairs:
        act = QAction(label, win)
        act.setShortcut(QKeySequence(key))
        act.setStatusTip(f"انتخاب {label} (کلید {key})")
        act.triggered.connect(
            lambda _checked=False, t=tool: win.select_tool(t))
        win.addAction(act)          # بدون افزودن به منو، فقط کلید فعال شود
        setattr(win, attr, act)


def _install_shortcut_manager(win):
    win.shortcut_manager = ShortcutManager(win)
    try:
        win.shortcut_manager.apply_saved()
    except Exception:
        pass


# ===========================================================================
# اجراکننده‌ها
# ===========================================================================
def open_shortcuts(win):
    dlg = ShortcutDialog(win.shortcut_manager, win)
    dlg.exec()


def open_compare(win):
    dlg = CompareDialog(current_model=win.canvas.model, parent=win)
    dlg.exec()


def open_area_report(win):
    dlg = AreaReportDialog(win.canvas.model, win)
    dlg.exec()


def open_similar_colors(win):
    model = win.canvas.model
    start = getattr(win, "current_color_id", None)
    if start is None:
        start = getattr(win.canvas, "active_color_id", None)
    dlg = SimilarColorDialog(model, start, win)
    if dlg.exec() != QDialog.DialogCode.Accepted:
        return
    ids = dlg.selected_ids
    if not ids:
        return
    mask = np.isin(model.composite_matrix, ids)
    if not mask.any():
        QMessageBox.information(win, "انتخاب",
                                "این رنگ‌ها در نقشه استفاده نشده‌اند.")
        return
    win.canvas.set_selection_mask(mask) if hasattr(win.canvas, "set_selection_mask") \
        else setattr(win.canvas, "selection_mask", mask)
    win.canvas.invalidate_cache()
    win.canvas.update()
    win.statusBar().showMessage(
        f"{int(mask.sum()):,} گره از {len(ids)} رنگ هم‌خانواده انتخاب شد.", 6000)


def open_free_rotate(win):
    model = win.canvas.model
    dlg = FreeRotateDialog(model, win)
    if dlg.exec() != QDialog.DialogCode.Accepted:
        return

    angle, expand, fill_id = dlg.angle, dlg.expand, dlg.fill_id

    # چرخش کل نقشه یک عملیات ساختاری است و با «قفل ویرایش» سازگار نیست،
    # چون ابعاد نقشه عوض می‌شود و ناحیه مجاز دیگر معنا ندارد.
    # پس به‌جای نادیده گرفتن بی‌صدای قفل، به کاربر هشدار می‌دهیم.
    guard = getattr(model, "guard", None)
    if guard is not None and guard.is_restricted():
        ans = QMessageBox.question(
            win, "قفل ویرایش روشن است",
            f"{guard.describe()}\n\n"
            "چرخش آزاد روی «کل نقشه و همه لایه‌ها» اعمال می‌شود و "
            "نمی‌تواند فقط بخش قفل‌نشده را بچرخاند.\n\n"
            "آیا با چرخش کل نقشه موافقید؟",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if ans != QMessageBox.Yes:
            return

    QApplication.setOverrideCursor(Qt.WaitCursor)
    try:
        win.canvas.commit_history(f"چرخش آزاد {angle:g} درجه")

        # همه لایه‌ها با هم می‌چرخند تا روی هم بمانند
        if hasattr(model, "layers") and model.layers is not None:
            for i, layer in enumerate(model.layers):
                # لایه پایه گوشه‌هایش با رنگ انتخابی پر می‌شود،
                # لایه‌های بالایی گوشه‌هایشان خالی می‌ماند تا شفاف بمانند.
                layer.matrix = rotate_free(layer.matrix, angle,
                                           fill_id=fill_id, expand=expand)
                m = rotate_free(layer.mask.astype(np.uint8), angle,
                                fill_id=(1 if i == 0 else 0), expand=expand)
                layer.mask = m.astype(bool)
                if getattr(layer, "work_area", None) is not None:
                    wa = rotate_free(layer.work_area.astype(np.uint8), angle,
                                     fill_id=0, expand=expand)
                    layer.work_area = wa.astype(bool)
            # ابعاد از ماتریس لایه فعال خوانده می‌شود؛ ترکیب را به ماتریس
            # لایه فعال assign نکن، چون لایه‌ها را عملاً تخت می‌کند.
        else:
            model.matrix = rotate_free(model.matrix, angle,
                                       fill_id=fill_id, expand=expand)

        h, w = model.matrix.shape
        model.height, model.width = int(h), int(w)
        model.on_layers_changed()

        # چرخش ممکن است ابعاد بوم را عوض کند؛ پاک‌سازی انتخاب باید
        # هم وضعیت بصری و هم ماسک انتخاب ذخیره‌شده در EditMaskGuard را پاک کند.
        win.canvas.clear_selection()
        win.canvas.invalidate_cache()
        win.canvas.update()
        if hasattr(win, "refresh_layers_dock"):
            win.refresh_layers_dock()
        if hasattr(win, "refresh_color_table"):
            win.refresh_color_table()
        if hasattr(win, "update_status_info"):
            win.update_status_info()
        win.statusBar().showMessage(
            f"نقشه {angle:g} درجه چرخید — ابعاد جدید: {w} × {h} گره", 8000)
    finally:
        QApplication.restoreOverrideCursor()


def open_image_to_layer(win):
    model = win.canvas.model
    dlg = ImageToLayerDialog(model, win)
    if dlg.exec() != QDialog.DialogCode.Accepted:
        return

    block, mask = dlg.result_matrix, dlg.result_mask
    x0, y0 = dlg.pos_x, dlg.pos_y

    # اگر قفل رنگی روشن باشد، عکس روی لایه تازه می‌نشیند و لایه تازه
    # خالی است، پس قفل رنگی عملاً همه چیز را مسدود می‌کند. به کاربر
    # توضیح می‌دهیم که این عملیات روی لایه جدید انجام می‌شود.
    guard = getattr(model, "guard", None)
    if guard is not None and getattr(guard, "lock_to_checked_colors", False):
        QMessageBox.information(
            win, "توجه به قفل رنگی",
            "قفل «فقط روی رنگ‌های تیک‌خورده» روشن است.\n\n"
            "عکس روی یک لایه کاملاً تازه درج می‌شود، بنابراین این قفل "
            "روی درج عکس اثری ندارد و کل عکس گذاشته خواهد شد.")

    win.canvas.commit_history("درج عکس روی لایه جدید")
    try:
        idx = model.layer_add("عکس درج‌شده")
    except Exception as e:
        QMessageBox.warning(win, "لایه جدید ساخته نشد", str(e))
        return

    layer = model.layers.active
    H, W = layer.matrix.shape
    bh, bw = block.shape
    ys, xs = max(0, y0), max(0, x0)
    ye, xe = min(H, y0 + bh), min(W, x0 + bw)
    if ye <= ys or xe <= xs:
        QMessageBox.warning(win, "خارج از نقشه",
                            "محل انتخابی کاملاً بیرون نقشه است.")
        return

    sub_b = block[0:ye - ys, 0:xe - xs]
    sub_m = mask[0:ye - ys, 0:xe - xs]
    model.guard.write_region(
        x0, y0, block, mask, respect_color=False, respect_selection=False)
    if layer.mask is not None:
        layer.mask[ys:ye, xs:xe][sub_m] = True

    # ماتریس لایه فعال را با composite جایگزین نکن؛ composite فقط برای نمایش است.
    win.canvas.invalidate_cache()
    win.canvas.update()
    if hasattr(win, "refresh_layers_dock"):
        win.refresh_layers_dock()
    if hasattr(win, "refresh_color_table"):
        win.refresh_color_table()
    win.statusBar().showMessage(
        f"{int(sub_m.sum()):,} گره از عکس روی لایه «عکس درج‌شده» گذاشته شد.", 8000)
