# -*- coding: utf-8 -*-
"""
بررسی سلامت و یکپارچگی CarpetStudio
=======================================
این فایل را در پوشه اصلی برنامه (کنار main.py) بگذارید و اجرا کنید:

    python بررسی_سلامت.py

هر بند گزارش مدیر پروژه را به‌صورت واقعی تست می‌کند و
می‌گوید کدام درست است و کدام نه.
"""
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# پوشه موقت مخصوص هر سیستم‌عامل.
# قبلاً مسیر ثابت "/tmp/_chk" نوشته شده بود که روی ویندوز وجود ندارد و
# باعث می‌شد بند ۳۳ با پیام «ذخیره ناموفق» رد شود. این ایراد خودِ همین
# اسکریپت بررسی بود، نه برنامه.
import tempfile
TMP = os.path.join(tempfile.gettempdir(), "carpetstudio_check")
# به برنامه بگو در حالت بررسی خودکار هیچ پنجره‌ای که منتظر کلیک بماند باز نکند
os.environ["CARPETSTUDIO_NO_DIALOGS"] = "1"

OK, FAIL = "✅", "❌"
results = []


_KEEP = []          # نگه‌داشتن پنجره‌ها تا پایان اجرا (جلوگیری از نابودی زودرس)


def check(title, fn):
    try:
        detail = fn()
        results.append((True, title, detail))
        print(f"{OK} {title}\n      {detail}")
    except BaseException as e:
        tb = traceback.extract_tb(sys.exc_info()[2])
        where = ""
        if tb:
            last = tb[-1]
            where = f"\n      محل خطا: {os.path.basename(last.filename)} خط {last.lineno}  ←  {last.line}"
        results.append((False, title, f"{type(e).__name__}: {e}{where}"))
        print(f"{FAIL} {title}\n      {type(e).__name__}: {e}{where}")


def _silence_dialogs():
    """هیچ پنجره پیامی نباید اجرای بررسی را متوقف کند.

    بعضی پنجره‌ها (مثل «بازیابی اضطراری») منتظر کلیک کاربر می‌مانند و
    چون اینجا کسی کلیک نمی‌کند، اجرا برای همیشه قفل می‌شد. دقیقاً به
    همین دلیل بود که گزارش قبلی بعد از بند ۱۶ نصفه می‌ماند.
    """
    from PySide6.QtWidgets import QMessageBox, QDialog

    QMessageBox.question = staticmethod(
        lambda *a, **k: QMessageBox.StandardButton.No)
    QMessageBox.information = staticmethod(lambda *a, **k: None)
    QMessageBox.warning = staticmethod(lambda *a, **k: None)
    QMessageBox.critical = staticmethod(lambda *a, **k: None)
    QMessageBox.about = staticmethod(lambda *a, **k: None)
    QMessageBox.exec = lambda self, *a, **k: 0
    QMessageBox.exec_ = lambda self, *a, **k: 0
    QDialog.exec = lambda self, *a, **k: 0
    QDialog.exec_ = lambda self, *a, **k: 0


def main():
    import numpy as np
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    _silence_dialogs()

    from core.carpet_model import CarpetModel
    from core import project_io

    import PySide6
    print("=" * 62)
    print("  بررسی یکپارچگی CarpetStudio")
    print("=" * 62)
    print(f"  Python  : {sys.version.split()[0]}")
    print(f"  PySide6 : {PySide6.__version__}")
    print(f"  سیستم   : {sys.platform}")
    print("-" * 62)

    # ---- بند ۲ و ۴: Layer در مدل ----
    def c_layers():
        m = CarpetModel(40, 40)
        assert hasattr(m, "layers"), "CarpetModel.layers وجود ندارد"
        return f"CarpetModel.layers = {type(m.layers).__name__}"
    check("بند ۲ — Layer واقعاً داخل CarpetModel هست", c_layers)

    def c_api():
        m = CarpetModel(40, 40)
        need = ["layer_add", "layer_duplicate", "layer_remove", "layer_move",
                "layer_merge_down", "layer_flatten", "layer_set_active",
                "layer_rename"]
        missing = [n for n in need if not callable(getattr(m, n, None))]
        assert not missing, f"این متدها نیستند: {missing}"
        return f"هر {len(need)} متد لایه موجود است"
    check("بند ۳ — متدهای layer_* در مدل", c_api)

    def c_comp():
        m = CarpetModel(40, 40)
        assert hasattr(m, "composite_matrix")
        return f"composite_matrix.shape = {m.composite_matrix.shape}"
    check("بند ۴ — composite_matrix", c_comp)

    # ---- بند ۷ و ۸: باگ‌های ذخیره ----
    def c_suffix():
        p = project_io.ensure_suffix(os.path.join(TMP, "x"), ".cstudio")
        p2 = project_io.ensure_suffix(os.path.join(TMP, "y"))
        return f"دو حالته کار کرد: {os.path.basename(p)} , {os.path.basename(p2)}"
    check("بند ۸ — ensure_suffix با دو ورودی", c_suffix)

    def c_save():
        m = CarpetModel(30, 30)
        p = project_io.save_project(m, os.path.join(TMP, "t.cstudio"), is_autosave=False)
        return f"ذخیره شد ({os.path.getsize(p):,} بایت)"
    check("بند ۷ — save_project با is_autosave", c_save)

    # ---- بند ۹: ذخیره لایه‌ها ----
    def c_persist():
        m = CarpetModel(60, 60)
        m.matrix[:, :] = 2
        m.layers.layers[0].matrix[:, :] = 2
        m.layer_add("حاشیه")
        L = m.layers.active
        L.matrix[5:20, 5:20] = 4
        L.mask[5:20, 5:20] = True
        L.opacity = 0.5
        L.locked = True
        m.on_layers_changed()
        comp = m.composite_matrix.copy()
        p = project_io.save_project(m, os.path.join(TMP, "layers.cstudio"))
        r = project_io.load_project(p)
        r = r[0] if isinstance(r, tuple) else r
        assert len(r.layers) == 2, f"تعداد لایه {len(r.layers)} شد نه ۲"
        assert np.array_equal(r.composite_matrix, comp), "تصویر یکسان نیست"
        assert abs(r.layers[1].opacity - 0.5) < 1e-6, "opacity حفظ نشد"
        assert r.layers[1].locked, "locked حفظ نشد"
        return ("۲ لایه + ماسک + opacity=0.5 + locked "
                "بعد از باز کردن سالم بودند")
    check("بند ۹ — لایه‌ها در فایل پروژه ذخیره می‌شوند", c_persist)

    # ---- بند ۱۲: memory_report ----
    def c_mem():
        m = CarpetModel(30, 30)
        return m.history.memory_report()
    check("بند ۱۲ — HistoryManager.memory_report", c_mem)

    # ---- بند ۱۰: History لایه‌آگاه ----
    def c_hist():
        m = CarpetModel(50, 50)
        m.layers.layers[0].matrix[:, :] = 1
        m.on_layers_changed()
        m.layer_add("L2")
        L = m.layers.active
        m.save_undo_state("تست")
        before = m.composite_matrix.copy()
        L.matrix[10:20, 10:20] = 3
        L.mask[10:20, 10:20] = True
        m.on_layers_changed()
        assert not np.array_equal(m.composite_matrix, before)
        m.history.undo(m)
        assert np.array_equal(m.composite_matrix, before), "undo برنگرداند"
        assert len(m.layers) == 2, "لایه‌ها بعد از undo خراب شدند"
        return "undo روی لایه‌ها درست کار کرد و ساختار لایه سالم ماند"
    check("بند ۱۰ — History لایه‌ها را می‌شناسد", c_hist)

    # ---- بند ۵: نصب فاز ۶ ----
    def c_p6():
        from ui.main_window import MainWindow
        w = MainWindow()
        _KEEP.append(w)
        need = ["act_area_report", "act_compare", "act_rot_free",
                "act_similar_colors", "act_img_to_layer", "act_shortcuts",
                "shortcut_manager"]
        missing = [n for n in need if not hasattr(w, n)]
        assert not missing, f"نصب نشده: {missing}"
        return f"هر {len(need)} قابلیت فاز ۶ روی پنجره اصلی نصب است"
    check("بند ۵ — install_phase6 واقعاً اجرا می‌شود", c_p6)

    # ---- بند ۱۶: قفل رنگی روی عملیات ----
    def c_mask():
        m = CarpetModel(80, 80)
        m.matrix[:, :] = 0
        m.matrix[0:40, :] = 1
        m.layers.layers[0].matrix = m.matrix.copy()
        m.on_layers_changed()
        for p in m.palette:
            p["checked"] = (int(p["id"]) == 1)
        m.guard.lock_to_checked_colors = True
        allowed = m.guard.allowed_knot_count()
        proposed = np.full(m.composite_matrix.shape, 3, dtype=np.uint8)
        aff = m.guard.preview_affected(proposed)
        assert aff == allowed, f"{aff} != {allowed}"
        m.guard.apply_matrix(proposed)
        untouched = int((m.composite_matrix == 0).sum())
        assert untouched > 0, "رنگ تیک‌نخورده هم عوض شد"
        return (f"قفل رنگی رعایت شد: فقط {aff:,} گره تغییر کرد و "
                f"{untouched:,} گره تیک‌نخورده دست‌نخورده ماند")
    check("بند ۱۶ — قفل رنگی روی اعمال ماتریس", c_mask)

    # ---- بند ۳۳: سناریوی کامل ----
    def c_flow():
        from ui.main_window import MainWindow
        w = MainWindow()
        _KEEP.append(w)
        m = w.canvas.model
        m.layers.layers[0].matrix[:, :] = 2
        m.on_layers_changed()
        m.layer_add("حاشیه")
        L = m.layers.active
        L.matrix[5:25, 5:25] = 4
        L.mask[5:25, 5:25] = True
        m.on_layers_changed()
        comp = m.composite_matrix.copy()
        flow = os.path.join(TMP, "flow.cstudio")
        if not w._save_to_path(flow):
            # علت واقعی را بیرون بکش تا پیام مبهم «ذخیره ناموفق» نگیریم
            try:
                project_io.save_project(m, flow, is_autosave=False)
            except Exception as ex:
                raise AssertionError(f"ذخیره ناموفق — علت: {type(ex).__name__}: {ex}")
            raise AssertionError("ذخیره ناموفق بدون خطای مشخص")
        r = project_io.load_project(os.path.join(TMP, "flow.cstudio"))
        r = r[0] if isinstance(r, tuple) else r
        assert np.array_equal(r.composite_matrix, comp)
        return (f"New→Draw→Layer→Save→Open سالم | "
                f"{len(r.layers)} لایه بازیابی شد")
    check("بند ۳۳ — سناریوی کامل New→Save→Open", c_flow)

    # ---- تست تازه: پنجره بازیابی نباید اجرا را قفل کند ----
    def c_nodialog():
        from core import project_io
        from core.carpet_model import CarpetModel
        from ui.main_window import MainWindow
        # عمداً فایل ذخیره خودکار بساز تا شرط باز شدن پنجره فراهم شود
        ap = project_io.get_autosave_path()
        project_io.save_project(CarpetModel(20, 20), ap, is_autosave=True)
        assert os.path.exists(ap)
        opened = {"n": 0}
        from PySide6.QtWidgets import QMessageBox
        prev = QMessageBox.question

        def spy(*a, **k):
            opened["n"] += 1
            return QMessageBox.StandardButton.No
        QMessageBox.question = staticmethod(spy)
        try:
            w = MainWindow()
            _KEEP.append(w)
            app.processEvents()
            import time
            t0 = time.time()
            while time.time() - t0 < 1.0:
                app.processEvents()
        finally:
            QMessageBox.question = prev
        assert opened["n"] == 0, "پنجره بازیابی باز شد و می‌توانست اجرا را قفل کند"
        try:
            os.remove(ap)
        except OSError:
            pass
        return "با وجود فایل ذخیره خودکار، هیچ پنجره مسدودکننده‌ای باز نشد"
    check("پنجره بازیابی اضطراری اجرا را قفل نمی‌کند", c_nodialog)

    # ---- بند ۱۸ مدیر: پیش‌نمایش قبل از جایگزینی رنگ ----
    def c_replace_preview():
        from core.carpet_model import CarpetModel
        from ui.dialogs.edit_color_dialog import ReplaceColorDialog
        m = CarpetModel(80, 60)
        m.add_color((220, 30, 40), "قرمز", "پشم")
        m.add_color((30, 60, 200), "آبی", "پشم")
        red, blue = m.palette[-2]["id"], m.palette[-1]["id"]
        m.matrix[:30, :] = red
        m.matrix[30:, :] = blue

        d = ReplaceColorDialog(m.palette, red, model=m)
        d.combo_target.setCurrentIndex(d.combo_target.findData(blue))
        d.update_preview()
        pb, pa = d.lbl_before.pixmap(), d.lbl_after.pixmap()
        assert pb is not None and not pb.isNull(), "تصویر «قبل» ساخته نشد"
        assert pa is not None and not pa.isNull(), "تصویر «بعد» ساخته نشد"
        assert pb.toImage() != pa.toImage(), "تصویر قبل و بعد یکسان است"
        assert "2,400" in d.lbl_stats.text(), "تعداد گره متأثر درست نیست"

        # رنگ بی‌استفاده باید دکمه را غیرفعال کند
        m.add_color((5, 200, 5), "سبز", "پشم")
        d2 = ReplaceColorDialog(m.palette, m.palette[-1]["id"], model=m)
        d2.update_preview()
        assert not d2.btn_replace.isEnabled(), \
            "برای رنگ بی‌استفاده دکمه باید غیرفعال شود"

        # حالت محدوده: رنگ نباید از پالت حذف شود
        sel = np.zeros(m.matrix.shape, dtype=bool)
        sel[:20, :] = True
        m.guard.set_region_mask(sel)
        d3 = ReplaceColorDialog(m.palette, red, model=m)
        d3.rb_sel.setChecked(True)
        assert not d3.chk_delete_palette.isChecked(), \
            "در حالت محدوده نباید حذف از پالت تیک بخورد"
        changed = m.replace_color_masked(red, blue)
        assert changed == 1600, f"انتظار 1600 گره، شد {changed}"
        assert m.get_color_by_id(red) is not None, "رنگ نباید حذف می‌شد"

        # سازگاری عقب‌رو: بدون model هم نباید خطا بدهد
        d4 = ReplaceColorDialog(m.palette, red)
        assert not d4.box_prev.isVisible()
        return "پیش‌نمایش قبل/بعد، آمار گره، حالت محدوده و قفل حذف — همه درست"
    check("بند ۱۸ — پیش‌نمایش قبل از جایگزینی رنگ", c_replace_preview)

    # ---- QA: ماسک لایه از اولین گره ثبت شود (باگ کشف‌شده) ----
    def c_layer_mask_first_edit():
        from core.carpet_model import CarpetModel
        m = CarpetModel(40, 30)
        m.add_color((200, 20, 20), "قرمز", "پشم")
        cid = m.palette[-1]["id"]
        m.layer_add("لایه ۲")
        # بدون begin_layer_edit دستی — دقیقاً مثل کاربر واقعی
        m.matrix[5:10, 5:15] = cid
        m.sync_active_mask()
        own = int(m.layers.active.mask.sum())
        assert own == 50, f"اولین نقاشی روی لایه نو گم شد: {own} به‌جای ۵۰"
        c = m.composite_matrix
        assert int((c == cid).sum()) == 50, "در composite دیده نشد"
        # تعویض لایه هم نباید تغییرات بعدی را گم کند
        m.layer_set_active(0)
        m.matrix[20:25, 5:15] = cid
        m.sync_active_mask()
        assert int(m.layers.layers[0].mask.sum()) >= 50
        return "اولین ویرایش روی لایه تازه و بعد از تعویض لایه ثبت می‌شود"
    check("QA — ثبت اولین ویرایش روی لایه", c_layer_mask_first_edit)

    # ---- QA: زنجیره لایه/تاریخچه مدیر پروژه ----
    def c_layer_history_chain():
        from core.carpet_model import CarpetModel
        m = CarpetModel(40, 30)
        for rgb, nm in [((200, 0, 0), "ق"), ((0, 0, 200), "آ"), ((0, 200, 0), "س")]:
            m.add_color(rgb, nm, "پشم")
        A, B, C = [p["id"] for p in m.palette[-3:]]
        m.begin_layer_edit()
        m.matrix[2:10, 2:20] = A
        m.sync_active_mask()
        m.layer_add("L2")
        m.matrix[12:20, 2:20] = B
        m.sync_active_mask()
        s2 = m.composite_matrix.copy()
        m.layer_add("L3")
        m.matrix[22:28, 2:20] = C
        m.sync_active_mask()
        s3 = m.composite_matrix.copy()
        m.layer_merge_down()
        m.history.undo(m)
        m.history.undo(m)
        assert np.array_equal(m.composite_matrix, s2), "Undo دوبار به وضعیت درست برنگشت"
        m.history.redo(m)
        assert np.array_equal(m.composite_matrix, s3), "Redo درست کار نکرد"
        return "Paint→Layer→Merge→Undo×2→Redo دقیقاً بازمی‌گردد"
    check("QA — زنجیره لایه و تاریخچه", c_layer_history_chain)

    # ---- QA: Selection + Color Mask همزمان (بند ۲۸ مدیر) ----
    def c_sel_plus_colormask():
        from core.carpet_model import CarpetModel
        m = CarpetModel(40, 30)
        for i in range(4):
            m.add_color((50 * i + 30, 20, 20), f"رنگ{i}", "پشم")
        ids = [p["id"] for p in m.palette[-4:]]
        c2, c4, c7, other = ids
        m.begin_layer_edit()
        m.matrix[:, :] = other
        m.matrix[5:15, 5:15] = c2
        m.matrix[5:15, 15:25] = c4
        m.matrix[15:25, 5:15] = c7
        m.sync_active_mask()
        before_other = int((m.matrix == other).sum())
        reg = np.zeros(m.matrix.shape, dtype=bool)
        reg[8:20, 8:20] = True
        m.guard.set_region_mask(reg)
        for p in m.palette:
            p["checked"] = p["id"] in (c2, c4, c7)
        m.guard.lock_to_checked_colors = True
        changed = m.guard.apply_matrix(
            np.full(m.matrix.shape, m.palette[0]["id"], dtype=np.uint8))
        m.guard.lock_to_checked_colors = False
        m.guard.set_region_mask(None)
        assert int((m.matrix == other).sum()) == before_other, \
            "رنگ قفل‌نشده نباید تغییر می‌کرد"
        assert 0 < changed <= int(reg.sum()), \
            f"تغییر باید فقط داخل محدوده باشد: {changed}"
        return f"فقط رنگ‌های تیک‌خورده داخل محدوده تغییر کردند ({changed} گره)"
    check("QA — انتخاب + قفل رنگ همزمان", c_sel_plus_colormask)

    # ---- QA: هیچ گزینه منویی نباید با کلیک خطا بدهد ----
    def c_all_menu_actions():
        """هر گزینه منو را واقعاً trigger می‌کند.

        تست‌های قبلی فقط «وجود» گزینه را چک می‌کردند و یک دکمه مرده هم
        از آن‌ها رد می‌شد. این بند واقعاً روی همه کلیک می‌کند.
        """
        from PySide6.QtWidgets import QDialog, QFileDialog, QDockWidget
        from ui.main_window import MainWindow

        prev_exec = QDialog.exec
        prev_open = QFileDialog.getOpenFileName
        prev_save = QFileDialog.getSaveFileName
        QDialog.exec = lambda self, *a, **k: 0
        QDialog.exec_ = QDialog.exec
        QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: ("", ""))
        QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: ("", ""))
        try:
            w = MainWindow()
            _KEEP.append(w)
            mm = w.canvas.model
            mm.add_color((200, 20, 20), "لاکی", "پشم")
            if hasattr(mm, "begin_layer_edit"):
                mm.begin_layer_edit()
            mm.matrix[5:20, 5:25] = mm.palette[-1]["id"]
            if hasattr(mm, "sync_active_mask"):
                mm.sync_active_mask()

            acts = []

            def walk(menu, path):
                for a in menu.actions():
                    if a.isSeparator():
                        continue
                    sub = a.menu()
                    if sub is not None:
                        walk(sub, path + " ▸ " + a.text())
                    else:
                        acts.append((path + " ▸ " + a.text(), a))
            for top in w.menuBar().actions():
                if top.menu() is not None:
                    walk(top.menu(), top.text())

            assert len(acts) >= 40, f"فقط {len(acts)} گزینه پیدا شد"
            # Qt استثناهای داخل اسلات‌ها را می‌بلعد و فقط چاپشان می‌کند.
            # پس sys.excepthook را موقتاً می‌گیریم تا واقعاً ببینیمشان.
            errs = []
            caught = []
            prev_hook = sys.excepthook

            def hook(t, v, tb):
                caught.append(f"{t.__name__}: {v}")
            sys.excepthook = hook
            try:
                import shiboken6
                for label, a in acts:
                    if "خروج" in label:
                        continue          # بستن برنامه وسط تست
                    # بعضی اکشن‌ها منوی خودشان را بازسازی می‌کنند (مثل
                    # «پروژه‌های اخیر»). در آن حالت اکشن‌های خواهرِ همان
                    # منو نابود می‌شوند. این رفتار طبیعی Qt است، نه باگ
                    # برنامه — پس قبل از کلیک بررسی می‌کنیم شیء زنده باشد.
                    try:
                        if not shiboken6.isValid(a):
                            continue
                    except Exception:
                        pass
                    caught.clear()
                    try:
                        a.trigger()
                        app.processEvents()
                    except RuntimeError as e:
                        if "already deleted" in str(e):
                            continue      # همان حالت بالا
                        errs.append(f"{label}: RuntimeError: {e}")
                    except Exception as e:
                        errs.append(f"{label}: {type(e).__name__}: {e}")
                    if caught:
                        real = [c for c in caught if "already deleted" not in c]
                        if real:
                            errs.append(f"{label}: {real[0]}")
            finally:
                sys.excepthook = prev_hook
            assert not errs, "گزینه‌های خطادار:\n  " + "\n  ".join(errs)

            # منوی پنل‌ها نباید خالی باشد
            pm = getattr(w, "menu_panels", None)
            assert pm is not None, "منوی پنل‌ها وجود ندارد"
            npanels = len([x for x in pm.actions() if not x.isSeparator()])
            ndocks = len(w.findChildren(QDockWidget))
            assert npanels >= ndocks, \
                f"منوی پنل‌ها ناقص است: {npanels} گزینه برای {ndocks} داک"
            return f"{len(acts)} گزینه کلیک شد، بدون خطا | منوی پنل‌ها {npanels} گزینه"
        finally:
            QDialog.exec = prev_exec
            QDialog.exec_ = prev_exec
            QFileDialog.getOpenFileName = prev_open
            QFileDialog.getSaveFileName = prev_save
    check("QA — کلیک واقعی روی همه گزینه‌های منو", c_all_menu_actions)

    # ---- QA: ابزار درج متن واقعاً متن می‌سازد ----
    def c_text_tool():
        from ui.dialogs.text_tool_dialog import TextToolDialog
        d = TextToolDialog()
        got = {}
        d.text_rendered.connect(lambda mk, t: got.update(mask=mk, txt=t))
        d.edit_text.setText("آزمایش")
        d.rasterize_text()
        mk = got.get("mask")
        assert mk is not None, "سیگنال متن اصلاً صادر نشد"
        assert mk.ndim == 2, f"شکل ماسک غلط: {mk.shape}"
        assert int(mk.sum()) > 0, "ماسک متن خالی است — متن درج نمی‌شود"
        return f"ماسک متن {mk.shape} با {int(mk.sum())} پیکسل ساخته شد"
    check("QA — ابزار درج متن", c_text_tool)

    # ---- برش نقشه ----
    def c_crop():
        from core import crop_tools as CT
        from core.carpet_model import CarpetModel
        m = CarpetModel(80, 100)
        m.matrix[:, :] = 0
        m.matrix[30:70, 20:60] = 1
        box = CT.auto_crop_bounds(m.matrix, 0)
        assert box == (20, 30, 59, 69), f"برش هوشمند غلط: {box}"
        assert CT.knots_lost(m.matrix, box, 0) == 0, "نباید گره‌ای گم شود"
        dl, dt, dr, db = CT.crop_deltas(m.width, m.height, box)
        m.resize_canvas(dl, dt, dr, db)
        assert (m.width, m.height) == (40, 40), f"ابعاد: {m.width}x{m.height}"
        assert int((m.matrix == 1).sum()) == 1600, "طرح حفظ نشد"

        # حاشیه یک‌رنگ
        m2 = CarpetModel(50, 60)
        m2.matrix[:, :] = 7
        m2.matrix[20:40, 10:30] = 3
        assert CT.uniform_border_bounds(m2.matrix) == (10, 20, 29, 39)

        # نقشه خالی نباید حذف شود
        m3 = CarpetModel(20, 20)
        assert CT.auto_crop_bounds(m3.matrix, 0) == (0, 0, 19, 19)

        # تلورانس گره پرت
        m4 = np.zeros((100, 80), np.uint8)
        m4[40:60, 30:50] = 2
        m4[5, 5] = 9
        assert CT.auto_crop_bounds(m4, 0, 0.02) == (30, 40, 49, 59)
        return "برش هوشمند، حاشیه یک‌رنگ، تلورانس و محافظ نقشه خالی — همه درست"
    check("برش نقشه (Crop)", c_crop)

    # ---- لایه جدید با محدوده کاری ----
    def c_new_layer():
        from ui.dialogs.new_layer_dialog import NewLayerDialog
        from core.layers import Layer
        d = NewLayerDialog(120, 90, "لایه ۲", has_selection=False)
        assert not d.rb_sel.isEnabled(), "بدون انتخاب نباید فعال باشد"
        d.rb_custom.setChecked(True)
        d.sp_w.setValue(60)
        d.sp_h.setValue(40)
        d.sp_x.setValue(10)
        d.sp_y.setValue(5)
        r = d.result_data()
        assert r["box"] == (10, 5, 69, 44), f"محدوده غلط: {r['box']}"
        assert r["box"][2] < 120 and r["box"][3] < 90, "محدوده از بوم بیرون زد"
        # work_area نباید clone را بشکند
        L = Layer.empty("x", 10, 10)
        L.work_area = np.ones((10, 10), dtype=bool)
        assert L.clone() is not None
        return "پرسش ابعاد لایه، محدود ماندن داخل بوم و سازگاری clone — درست"
    check("لایه جدید با پرسش ابعاد", c_new_layer)

    # ---- پالت مرجع ۲۵۶ رنگ ----
    def c_master_palette():
        from core import master_palette as MP
        pal = MP.load_master_palette()
        assert len(pal) == 256, f"پالت باید ۲۵۶ رنگ باشد، شد {len(pal)}"
        codes = [c["code"] for c in pal]
        assert codes == list(range(256)), "کدهای رنگ پشت‌سرهم نیستند"
        # هر رنگ پالت باید دقیقاً به خودش نگاشت شود
        arr = np.array([c["rgb"] for c in pal], dtype=np.uint8)
        idx = MP.map_rgb_to_palette(arr, pal)
        assert (idx == np.arange(256)).all(), "نگاشت رنگ‌های پالت به خودشان غلط است"
        # تصویر تخت باید بدون خطا تبدیل شود
        flat = np.zeros((60, 60, 3), np.uint8)
        flat[:30] = pal[0]["rgb"]
        flat[30:] = pal[6]["rgb"]
        conv, ix, used = MP.convert_image_to_master(flat, pal)
        rep = MP.conversion_report(flat, conv)
        assert rep["mean_delta_e"] < 0.5, f"تبدیل رنگ دقیق نیست: {rep}"
        # کاهش رنگ
        out, keep, _ = MP.reduce_palette(ix, pal, 1)
        assert len(keep) == 1, "کاهش رنگ کار نکرد"
        return (f"۲۵۶ رنگ سالم | نگاشت دقیق | ΔE تصویر تخت="
                f"{rep['mean_delta_e']:.2f}")
    check("پالت مرجع ۲۵۶ رنگ و موتور تبدیل", c_master_palette)

    # ---- گزارش هشدارهای فاز ۶ (اگر منویی مشکل داشت) ----
    def c_p6warn():
        from ui.main_window import MainWindow
        w = MainWindow()
        _KEEP.append(w)
        errs = getattr(w, "_phase6_errors", None)
        assert not errs, "؛ ".join(errs)
        # همه گزینه‌ها واقعاً در یک منو دیده می‌شوند؟
        seen = set()
        for t, m in getattr(w, "_menus", {}).items():
            try:
                for a in m.actions():
                    seen.add(a.text())
            except RuntimeError:
                pass
        need = ["🧩 درج عکس در نقشه فعلی (لایه جدید)...",
                "🔍 مقایسه چند نقشه و کارت رنگ...",
                "🔄 چرخش آزاد با زاویه دلخواه...",
                "🎯 انتخاب رنگ‌های مشابه (ΔE)...",
                "⌨ مدیریت کلیدهای میانبر..."]
        missing = [n for n in need if n not in seen]
        assert not missing, f"در هیچ منویی دیده نشد: {missing}"
        return "بدون هشدار؛ همه گزینه‌های فاز ۶ داخل منوها دیده می‌شوند"
    check("هشدارهای فاز ۶ و حضور گزینه‌ها در منو", c_p6warn)

    # ---- تست تازه: عمر منوها (باگ ویندوز) ----
    def c_menulife():
        from ui.main_window import MainWindow
        w = MainWindow()
        _KEEP.append(w)
        kept = len(getattr(w, "_menus", {}))
        assert kept >= 6, f"فقط {kept} منو نگه داشته شده"
        # اگر منویی مرده باشد، دقیقاً بگو کدام و در چه سطحی، تا
        # بتوانیم علت را روی همان سیستم پیدا کنیم.
        alive, dead = 0, []
        for t, m in list(w._menus.items()):
            try:
                m.actions()
                alive += 1
            except RuntimeError:
                dead.append(t)
        if dead:
            # گزارش کامل برای عیب‌یابی روی سیستم کاربر
            lines = ["منوهای نابودشده: " + "، ".join(dead)]
            try:
                bar = []
                for a in w.menuBar().actions():
                    try:
                        bar.append(a.text())
                    except RuntimeError:
                        bar.append("<نابود>")
                lines.append("نوار منو: " + " | ".join(bar))
            except Exception:
                pass
            # آیا با وجود مرگ منو، گزینه‌ها هنوز در نوار منو دیده می‌شوند؟
            seen = set()
            for a in w.menuBar().actions():
                try:
                    sub = a.menu()
                    if sub is None:
                        continue
                    for x in sub.actions():
                        seen.add(x.text())
                except RuntimeError:
                    continue
            lines.append(f"گزینه‌های قابل‌مشاهده در منوها: {len(seen)}")
            raise AssertionError(" ؛ ".join(lines))
        errs = getattr(w, "_phase6_errors", None)
        assert not errs, f"خطاهای فاز ۶: {errs}"
        return f"{alive} منو زنده و سالم نگه داشته شد"
    check("عمر منوها — رفع باگ QMenu already deleted", c_menulife)

    # ---- P0-03: scope boundary regression checks ----
    def c_scope_cleanup():
        from openpyxl import load_workbook
        from core.export_engine import ExportEngine
        from core.area_report import build_area_report
        from core.customer_report import build_summary
        from core.print_layout import PrintSettings
        from ui.main_window import MainWindow

        model = CarpetModel(8, 6)
        area = build_area_report(model)
        assert "cost" not in area["totals"]
        assert all("weight_kg" not in row and "length_m" not in row
                   for row in area["rows"])

        summary = build_summary(model, {
            "order_code": "OUT-OF-SCOPE",
            "workshop": "OUT-OF-SCOPE",
        })
        assert "order_code" not in summary and "workshop" not in summary
        assert not hasattr(PrintSettings(), "ad_text")

        xlsx_path = os.path.join(TMP, "scope-cleanup.xlsx")
        ExportEngine.export_color_knot_report(model, xlsx_path)
        workbook = load_workbook(xlsx_path, data_only=True)
        headers = [cell.value for cell in workbook.active[7]]
        assert headers == ["کد رنگ", "نام رنگ", "نمونه رنگ", "RGB",
                           "تعداد گره", "درصد نقشه"]
        assert not any("هزینه" in str(value) for value in headers)

        window = MainWindow()
        _KEEP.append(window)
        assert not hasattr(window, "act_textile_report")
        assert "صوت" not in window.act_reverse_coding.text()
        return "گزارش‌های طراحی بدون هزینه/مواد/سفارش/کارگاه و بدون برچسب صوتی"

    check("P0-03 — مرز محدوده محصول", c_scope_cleanup)

    print("=" * 62)
    good = sum(1 for ok, _, _ in results if ok)
    print(f"  نتیجه: {good} از {len(results)} بررسی موفق")


    print("=" * 62)
    if good < len(results):
        print("\nموارد ناموفق:")
        for ok, t, d in results:
            if not ok:
                print(f"  {FAIL} {t}\n       {d}")
        return 1
    print("\nهمه بررسی‌ها موفق بودند.")
    return 0


if __name__ == "__main__":
    os.makedirs(TMP, exist_ok=True)
    try:
        sys.exit(main())
    except Exception:
        traceback.print_exc()
        sys.exit(2)
