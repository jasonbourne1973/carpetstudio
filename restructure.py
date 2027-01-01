# -*- coding: utf-8 -*-
"""
اسکریپت بازسازی معماری پروژه — فاز ۵ (یک‌بار مصرف)
=====================================================
این فایل را کنار main.py بگذارید و **یک بار** اجرا کنید:

        python restructure.py

چه کاری می‌کند؟
    ۱) از کل پروژه یک نسخه پشتیبان کامل می‌گیرد (پوشه backup_before_restructure)
    ۲) پوشه شلوغ core/ را به شش پوشه معنادار تقسیم می‌کند:

           core/model/     → مدل داده، لایه‌ها، ماسک ویرایش
           core/image/     → کوانتیزه‌سازی رنگ، فیلترها، پرسپکتیو
           core/history/   → تاریخچه تفاضلی
           core/project/   → ذخیره/بازکردن پروژه، کتابخانه نقش و پالت
           core/export/    → خروجی PDF/اکسل/گزارش، چیدمان چاپ
           core/tools/     → تعریف ابزارها

    ۳) تمام دستورهای import را در همه فایل‌های پروژه خودکار اصلاح می‌کند
    ۴) ترفند قدیمی CarpetStudioModuleResolver را از main.py حذف می‌کند
    ۵) گزارش می‌دهد چند فایل جابه‌جا و چند خط اصلاح شد

اگر بعد از اجرا مشکلی پیش آمد، کافی است محتویات پوشه
backup_before_restructure را برگردانید — هیچ چیز از دست نمی‌رود.
"""
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
BACKUP = os.path.join(ROOT, "backup_before_restructure")

# نگاشت: نام ماژول قدیمی → زیرپوشه جدید
MAPPING = {
    "carpet_model":     "model",
    "layers":           "model",
    "edit_mask":        "model",

    "color_quantizer":  "image",
    "image_filters":    "image",
    "perspective_engine": "image",
    "color_utils":      "image",

    "history_manager":  "history",

    "project_io":       "project",
    "motif_library":    "project",
    "palette_library":  "project",

    "export_engine":    "export",
    "print_layout":     "export",
    "customer_report":  "export",

    "tools":            "tools",
}

PACKAGE_DOC = {
    "model":   "مدل داده نقشه: ماتریس گره، پالت، لایه‌ها و ماسک ویرایش",
    "image":   "پردازش تصویر: کوانتیزه‌سازی رنگ، فیلترها، اصلاح پرسپکتیو",
    "history": "سیستم تاریخچه تفاضلی (واگرد و ازنو)",
    "project": "ذخیره و بازکردن پروژه، کتابخانه نقش‌مایه و پالت",
    "export":  "خروجی‌ها: PDF، اکسل، گزارش مشتری، چیدمان چاپ",
    "tools":   "تعریف ابزارهای ترسیم",
}


def log(msg):
    print(msg, flush=True)


def make_backup():
    if os.path.isdir(BACKUP):
        log("⚠ پوشه پشتیبان از قبل وجود دارد — یعنی این اسکریپت قبلاً اجرا شده.")
        ans = input("باز هم ادامه بدهم؟ (y/n): ").strip().lower()
        if ans != "y":
            sys.exit(0)
        return
    os.makedirs(BACKUP)
    count = 0
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames
                       if d not in ("__pycache__", "backup_before_restructure",
                                    ".git", ".venv")]
        for fn in filenames:
            if not fn.endswith((".py", ".txt", ".json", ".qss")):
                continue
            src = os.path.join(dirpath, fn)
            rel = os.path.relpath(src, ROOT)
            dst = os.path.join(BACKUP, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            count += 1
    log(f"✔ نسخه پشتیبان از {count} فایل در پوشه backup_before_restructure ساخته شد.")


def move_files():
    core = os.path.join(ROOT, "core")
    if not os.path.isdir(core):
        log("✖ پوشه core پیدا نشد. اسکریپت را کنار main.py بگذارید.")
        sys.exit(1)

    moved = 0
    for module, sub in MAPPING.items():
        src = os.path.join(core, module + ".py")
        if not os.path.isfile(src):
            continue
        subdir = os.path.join(core, sub)
        os.makedirs(subdir, exist_ok=True)
        init = os.path.join(subdir, "__init__.py")
        if not os.path.isfile(init):
            with open(init, "w", encoding="utf-8") as f:
                f.write("# -*- coding: utf-8 -*-\n"
                        f'"""{PACKAGE_DOC.get(sub, sub)}"""\n')
        shutil.move(src, os.path.join(subdir, module + ".py"))
        moved += 1
        log(f"  → core/{module}.py  به  core/{sub}/{module}.py")

    init_core = os.path.join(core, "__init__.py")
    if not os.path.isfile(init_core):
        open(init_core, "w", encoding="utf-8").write("# -*- coding: utf-8 -*-\n")
    log(f"✔ {moved} فایل جابه‌جا شد.")
    return moved


def fix_imports():
    """اصلاح خودکار همه دستورهای import در کل پروژه."""
    patterns = []
    for module, sub in MAPPING.items():
        patterns.append((
            re.compile(r"\bfrom\s+core\.%s\b" % re.escape(module)),
            "from core.%s.%s" % (sub, module),
        ))
        patterns.append((
            re.compile(r"\bimport\s+core\.%s\b" % re.escape(module)),
            "import core.%s.%s" % (sub, module),
        ))
        patterns.append((
            re.compile(r"\bfrom\s+core\s+import\s+%s\b" % re.escape(module)),
            "from core.%s import %s" % (sub, module),
        ))

    files_changed = 0
    lines_changed = 0
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames
                       if d not in ("__pycache__", "backup_before_restructure",
                                    ".git", ".venv")]
        for fn in filenames:
            if not fn.endswith(".py") or fn == "restructure.py":
                continue
            path = os.path.join(dirpath, fn)
            with open(path, encoding="utf-8") as f:
                text = f.read()
            original = text
            hits = 0
            for rx, repl in patterns:
                text, n = rx.subn(repl, text)
                hits += n
            if text != original:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(text)
                files_changed += 1
                lines_changed += hits
                log(f"  ✎ {os.path.relpath(path, ROOT)}  ({hits} import اصلاح شد)")
    log(f"✔ {lines_changed} دستور import در {files_changed} فایل اصلاح شد.")


def clean_main():
    """حذف ترفند CarpetStudioModuleResolver از main.py."""
    path = os.path.join(ROOT, "main.py")
    if not os.path.isfile(path):
        return
    with open(path, encoding="utf-8") as f:
        text = f.read()
    if "CarpetStudioModuleResolver" not in text:
        log("• main.py از قبل تمیز بود.")
        return

    new_main = '''# -*- coding: utf-8 -*-
"""
نقطه شروع برنامه CarpetStudio
================================
فاز ۵: ترفند قدیمی CarpetStudioModuleResolver حذف شد.
حالا پوشه‌های core و ui بسته‌های واقعی پایتون هستند و import ساده کار می‌کند.
"""
import os
import sys

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
if CURRENT_DIR not in sys.path:
    sys.path.insert(0, CURRENT_DIR)

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt

from ui.main_window import MainWindow


def main():
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName("CarpetStudio")
    app.setOrganizationName("CarpetStudioTeam")
    app.setApplicationVersion("2.0.0")
    app.setLayoutDirection(Qt.RightToLeft)   # راست‌به‌چپ سراسری

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
'''
    with open(path, "w", encoding="utf-8") as f:
        f.write(new_main)
    log("✔ main.py بازنویسی و ترفند قدیمی حذف شد.")


def ensure_init(*rel_dirs):
    for rel in rel_dirs:
        d = os.path.join(ROOT, rel)
        if os.path.isdir(d):
            p = os.path.join(d, "__init__.py")
            if not os.path.isfile(p):
                open(p, "w", encoding="utf-8").write("# -*- coding: utf-8 -*-\n")


def verify():
    """تست نهایی: آیا همه ماژول‌ها هنوز import می‌شوند؟"""
    sys.path.insert(0, ROOT)
    ok = True
    for module, sub in MAPPING.items():
        name = f"core.{sub}.{module}"
        if not os.path.isfile(os.path.join(ROOT, "core", sub, module + ".py")):
            continue
        try:
            __import__(name)
        except Exception as e:
            log(f"  ✖ {name}: {e}")
            ok = False
    return ok


def main():
    log("=" * 62)
    log("بازسازی معماری پروژه CarpetStudio — فاز ۵")
    log("=" * 62)
    make_backup()
    log("\n[۱/۴] جابه‌جایی فایل‌ها...")
    move_files()
    log("\n[۲/۴] اصلاح دستورهای import...")
    fix_imports()
    ensure_init("core", "ui", "ui/dialogs")
    log("\n[۳/۴] تمیز کردن main.py...")
    clean_main()
    log("\n[۴/۴] بررسی نهایی...")
    if verify():
        log("\n✅ همه ماژول‌ها سالم بارگذاری شدند.")
    else:
        log("\n⚠ بعضی ماژول‌ها خطا دادند — پوشه backup_before_restructure را برگردانید.")
    log("\nتمام شد. حالا برنامه را با  python main.py  اجرا کنید.")


if __name__ == "__main__":
    main()