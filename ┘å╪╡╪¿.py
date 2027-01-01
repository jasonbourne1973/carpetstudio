# -*- coding: utf-8 -*-
"""نصب‌کننده خودکار قابلیت‌های جدید استودیو فرش.

این فایل را کنار main.py بگذارید و اجرا کنید:

    python نصب.py

خودش همه فایل‌ها را در جای درست کپی می‌کند، پوشه‌های لازم را
می‌سازد و از فایل‌های قبلی نسخه پشتیبان می‌گیرد.
"""
import os
import shutil
import sys
import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "فایل‌ها")


def main():
    print("=" * 64)
    print("  نصب‌کننده قابلیت‌های جدید استودیو فرش")
    print("=" * 64)

    if not os.path.isdir(SRC):
        print(f"\n  ❌ پوشه «فایل‌ها» پیدا نشد.")
        print(f"     انتظار می‌رفت اینجا باشد: {SRC}")
        print("     کل پوشه «نصب_کامل» را از زیپ بیرون بکشید، نه فقط این فایل را.")
        return 1

    # پوشه مقصد = جایی که main.py هست
    dest = HERE
    if not os.path.exists(os.path.join(dest, "main.py")):
        print(f"\n  ⚠ فایل main.py در این پوشه نیست:")
        print(f"     {dest}")
        print("\n  این نصب‌کننده باید کنار main.py باشد.")
        ans = input("  با این حال ادامه بدهم؟ (y/n): ").strip().lower()
        if ans != "y":
            return 1

    # فایل‌های منبع
    files = []
    for root, _, names in os.walk(SRC):
        for n in names:
            full = os.path.join(root, n)
            rel = os.path.relpath(full, SRC)
            files.append(rel)
    files.sort()

    print(f"\n  پوشه مقصد: {dest}")
    print(f"  تعداد فایل: {len(files)}\n")

    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = os.path.join(dest, f"پشتیبان_قبل_از_نصب_{stamp}")
    made_backup = False
    copied, created_dirs = 0, []

    for rel in files:
        s = os.path.join(SRC, rel)
        d = os.path.join(dest, rel)
        folder = os.path.dirname(d)
        if folder and not os.path.isdir(folder):
            os.makedirs(folder, exist_ok=True)
            created_dirs.append(os.path.relpath(folder, dest))

        # پشتیبان از فایل قبلی
        if os.path.exists(d):
            b = os.path.join(backup, rel)
            os.makedirs(os.path.dirname(b), exist_ok=True)
            shutil.copy2(d, b)
            made_backup = True
            tag = "به‌روزرسانی"
        else:
            tag = "جدید      "

        shutil.copy2(s, d)
        copied += 1
        print(f"  ✅ {tag}  {rel}")

    print("\n" + "-" * 64)
    print(f"  {copied} فایل کپی شد.")
    if created_dirs:
        uniq = sorted(set(created_dirs))
        print(f"  پوشه ساخته‌شده: {'، '.join(uniq)}")
    if made_backup:
        print(f"  پشتیبان فایل‌های قبلی: {os.path.basename(backup)}")
    print("-" * 64)

    # تست فوری
    print("\n  حالا تست می‌کنیم:\n")
    sys.path.insert(0, dest)
    ok = True

    try:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        os.environ["CARPETSTUDIO_NO_DIALOGS"] = "1"
        from PySide6.QtWidgets import (QApplication, QDockWidget, QDialog,
                                       QMessageBox, QFileDialog)
        app = QApplication.instance() or QApplication([])
        QDialog.exec = lambda self, *a, **k: 0
        QMessageBox.question = staticmethod(
            lambda *a, **k: QMessageBox.StandardButton.No)
        for _n in ("information", "warning", "critical", "about"):
            setattr(QMessageBox, _n, staticmethod(lambda *a, **k: None))
        QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: ("", ""))
        QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: ("", ""))
        from ui.main_window import MainWindow
        w = MainWindow()

        pm = getattr(w, "menu_panels", None)
        n = len([x for x in pm.actions() if not x.isSeparator()]) if pm else 0
        d = len(w.findChildren(QDockWidget))
        if n >= d and n > 0:
            print(f"  OK  منوی پنل‌ها: {n} گزینه برای {d} داک")
        else:
            print(f"  خطا  منوی پنل‌ها خالی: {n} گزینه برای {d} داک")
            ok = False

        # فهرست «پروژه‌های اخیر» نباید گزینه تکراری بسازد
        import tempfile
        from core import project_io
        from core.carpet_model import CarpetModel
        cfgp = os.path.join(project_io.get_autosave_dir(), "recent_files.txt")
        bak = None
        if os.path.exists(cfgp):
            bak = open(cfgp, encoding="utf-8").read()
            os.remove(cfgp)
        td = tempfile.mkdtemp()
        pth = os.path.join(td, "t.cstudio")
        project_io.save_project(CarpetModel(20, 20), pth)
        w2 = MainWindow()
        for _ in range(5):
            w2._push_recent(pth)
        nrec = len(w2.menu_recent.actions())
        if nrec == 1:
            print("  OK  فهرست اخیر بدون تکرار")
        else:
            print(f"  خطا  فهرست اخیر {nrec} گزینه تکراری دارد")
            ok = False
        if bak is not None:
            open(cfgp, "w", encoding="utf-8").write(bak)
    except Exception as e:
        print(f"  خطا  {type(e).__name__}: {e}")
        ok = False

    print("\n" + "=" * 64)
    if ok:
        print("  ✅ نصب کامل و موفق بود.")
        print()
        print("  حالا اجرا کنید:")
        print("      python بررسی_سلامت.py        (انتظار: ۲۳ از ۲۳)")
        print("      python تست_زنجیره_کامل.py    (انتظار: ۲۰ از ۲۰)")
        print()
        print("  اصلاح‌شده در این بسته:")
        print("      • فهرست «پروژه‌های اخیر» — خطای QAction deleted")
        print("      • حذف گزینه‌های تکراری از فهرست اخیر")
    else:
        print("  ❌ نصب انجام شد ولی تست رد شد. متن بالا را بفرستید.")
    print("=" * 64)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
