# -*- coding: utf-8 -*-
"""
مدیر کلیدهای میانبر (Shortcut Manager) — فاز ۶
=================================================
تا امروز کلیدهای میانبر داخل کد سفت‌وسخت نوشته شده بودند و کاربر
نمی‌توانست عوضشان کند. این ماژول:

    * همه اکشن‌های برنامه را خودکار پیدا می‌کند
    * میانبر دلخواه کاربر را در QSettings ذخیره می‌کند
    * هنگام اجرای بعدی برنامه، آن‌ها را دوباره اعمال می‌کند
    * تداخل (دو کار با یک کلید) را تشخیص می‌دهد
    * دکمه «بازگشت به حالت کارخانه» دارد

نکته: این ماژول عمداً هیچ پنجره‌ای نمی‌سازد؛ فقط منطق را دارد تا
مستقل قابل تست باشد. پنجره‌اش در ui/dialogs/shortcut_dialog.py است.
"""
from PySide6.QtCore import QSettings
from PySide6.QtGui import QKeySequence


# نام فارسی گروه‌ها بر اساس پیشوند نام اکشن
GROUPS = [
    ("act_layer",   "لایه‌ها"),
    ("act_export",  "خروجی‌ها"),
    ("act_print",   "خروجی‌ها"),
    ("act_zoom",    "نمایش و بزرگ‌نمایی"),
    ("act_fit",     "نمایش و بزرگ‌نمایی"),
    ("act_toggle",  "نمایش و بزرگ‌نمایی"),
    ("act_rot",     "چرخش و آینه"),
    ("act_flip",    "چرخش و آینه"),
    ("act_ws",      "میزکار"),
    ("act_undo",    "ویرایش"),
    ("act_redo",    "ویرایش"),
    ("act_fill",    "ویرایش"),
    ("act_lock",    "ویرایش"),
]
DEFAULT_GROUP = "عمومی"


class ShortcutManager:
    """جمع‌آوری، ذخیره و اعمال کلیدهای میانبر."""

    SETTINGS_KEY = "shortcuts/map"

    def __init__(self, window):
        self.window = window
        self._settings = QSettings("CarpetStudioTeam", "CarpetStudio")
        # میانبرهای کارخانه‌ای (اولین بار که برنامه بالا می‌آید ثبت می‌شوند)
        self._factory = {}
        self._capture_factory()

    # =================================================================
    def _capture_factory(self):
        for name, action in self.iter_actions():
            self._factory[name] = action.shortcut().toString()

    def iter_actions(self):
        """همه اکشن‌های نام‌دار پنجره اصلی را برمی‌گرداند.

        فقط ویژگی‌هایی که با act_ شروع می‌شوند و QAction هستند.
        """
        from PySide6.QtGui import QAction
        for name in sorted(dir(self.window)):
            if not name.startswith("act_"):
                continue
            try:
                obj = getattr(self.window, name)
            except Exception:
                continue
            if isinstance(obj, QAction):
                yield name, obj

    @staticmethod
    def group_of(action_name: str) -> str:
        for prefix, title in GROUPS:
            if action_name.startswith(prefix):
                return title
        return DEFAULT_GROUP

    # =================================================================
    def factory_shortcut(self, name: str) -> str:
        return self._factory.get(name, "")

    def current_map(self) -> dict:
        """میانبرهای فعلیِ در حال استفاده."""
        return {name: a.shortcut().toString()
                for name, a in self.iter_actions()}

    def saved_map(self) -> dict:
        raw = self._settings.value(self.SETTINGS_KEY)
        return raw if isinstance(raw, dict) else {}

    # =================================================================
    def apply_saved(self) -> int:
        """اعمال میانبرهای ذخیره‌شده کاربر. خروجی: تعداد اعمال‌شده."""
        saved = self.saved_map()
        if not saved:
            return 0
        n = 0
        for name, action in self.iter_actions():
            if name in saved:
                action.setShortcut(QKeySequence(saved[name]))
                n += 1
        return n

    def apply_map(self, mapping: dict, save: bool = True) -> int:
        n = 0
        for name, action in self.iter_actions():
            if name in mapping:
                action.setShortcut(QKeySequence(mapping[name]))
                n += 1
        if save:
            self._settings.setValue(self.SETTINGS_KEY, dict(mapping))
        return n

    def reset_to_factory(self) -> int:
        n = self.apply_map(dict(self._factory), save=False)
        self._settings.remove(self.SETTINGS_KEY)
        return n

    # =================================================================
    def find_conflicts(self, mapping: dict = None) -> dict:
        """پیدا کردن کلیدهایی که به بیش از یک کار نسبت داده شده‌اند.

        خروجی: {کلید: [نام اکشن‌ها]} فقط برای موارد تکراری.
        """
        if mapping is None:
            mapping = self.current_map()
        seen = {}
        for name, seq in mapping.items():
            if not seq:
                continue
            key = QKeySequence(seq).toString()
            seen.setdefault(key, []).append(name)
        return {k: v for k, v in seen.items() if len(v) > 1}
