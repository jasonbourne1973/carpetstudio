"""
CarpetStudio - نقطه ورود اصلی برنامه (Main Application Entry Point)
"""
import sys
import os
import importlib.machinery
import importlib.util

# ۱. افزودن خودکار پوشه ریشه پروژه به مسیر جستجوی پایتون
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
if CURRENT_DIR not in sys.path:
    sys.path.insert(0, CURRENT_DIR)

# ۲. پل هوشمند حل خطای ایمپورت (Universal Import Resolver)
# این بخش باعث می‌شود حتی اگر در هر فایلی CarpetStudio.core یا CarpetStudio.ui باشد، پایتون بدون خطا اجرا شود.
class CarpetStudioModuleResolver:
    def find_spec(self, fullname, path, target=None):
        if fullname == "CarpetStudio":
            spec = importlib.machinery.ModuleSpec("CarpetStudio", None, is_package=True)
            spec.submodule_search_locations = [CURRENT_DIR]
            return spec
        if fullname.startswith("CarpetStudio."):
            subname = fullname.replace("CarpetStudio.", "", 1)
            try:
                mod = importlib.import_module(subname)
                sys.modules[fullname] = mod
                return getattr(mod, "__spec__", None)
            except Exception:
                return None
        return None

sys.meta_path.insert(0, CarpetStudioModuleResolver())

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