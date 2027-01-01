"""
مدل داده اصلی فرش (Carpet Model)
نگهداری ماتریس گره‌ها، پالت پیشرفته، تاریخچه نام‌دار عملیات، آمار گره‌ها و متادیتا
"""
import numpy as np
from collections import deque

from core.edit_mask import EditMaskGuard
from core.history_manager import HistoryManager
from core.layers import Layer, LayerStack

class CarpetModel:
    def __init__(self, width: int = 200, height: int = 300, rajshmar: int = 50, knot_per_maghat: int = 12000):
        self.width = max(1, int(width))
        self.height = max(1, int(height))
        self.rajshmar = max(1, int(rajshmar))
        self.knot_per_maghat = max(1, int(knot_per_maghat))

        self.name = "طرح جدید"
        self.latin_name = "NewCarpet"

        # پالت رنگی پیشرفته
        self.palette = [
            {"id": 0, "rgb": (255, 255, 255), "name": "سفید زمینه", "thread": "معمولی", "checked": True},
            {"id": 1, "rgb": (180, 20, 20), "name": "لاکی (قرمز)", "thread": "معمولی", "checked": True},
            {"id": 2, "rgb": (20, 40, 140), "name": "سرمه‌ای", "thread": "معمولی", "checked": True},
            {"id": 3, "rgb": (210, 170, 50), "name": "کرم طلایی", "thread": "ابریشم", "checked": True},
            {"id": 4, "rgb": (30, 120, 50), "name": "سبز یشمی", "thread": "معمولی", "checked": True},
            {"id": 5, "rgb": (40, 40, 40), "name": "مشکی خطوط", "thread": "معمولی", "checked": True},
        ]

        # --- فاز ۵: سیستم لایه‌ها ---
        # نقشه دیگر یک ماتریس تنها نیست، یک پشته لایه است.
        # ولی خاصیت matrix همچنان وجود دارد و به «لایه فعال» اشاره می‌کند،
        # پس تمام کدهای قدیمی برنامه بدون تغییر کار می‌کنند.
        self.layers = LayerStack(self.height, self.width)
        self._mask_shadow = None

        # سیستم تاریخچه نام‌دار عملیات (فاز ۲) — جایگزین استک‌های خام قبلی
        self.history = HistoryManager(max_entries=self._history_capacity())

        # --- فاز ۲: نگهبان ماسک ویرایش ---
        # همه نوشتن‌ها روی نقشه از این نگهبان رد می‌شوند تا قفل رنگ و
        # قفل محدوده انتخابی رعایت شود.
        self.guard = EditMaskGuard(self)
        self.history.reset(self, "ایجاد طرح")

    def _history_capacity(self) -> int:
        """سقف تعداد قدم‌های تاریخچه متناسب با حجم نقشه (مدیریت حافظه)."""
        knots = self.width * self.height
        if knots <= 1_000_000:
            return 40
        if knots <= 4_000_000:
            return 20
        return 10

    # =================================================================
    # فاز ۵: پل سازگاری لایه‌ها
    # =================================================================
    @property
    def matrix(self):
        """ماتریس گره‌های «لایه فعال».

        هر جای برنامه که تا امروز model.matrix را می‌خواند یا می‌نوشت،
        حالا خودکار روی لایه فعال کار می‌کند. به همین دلیل هیچ‌کدام از
        ابزارها، فیلترها و خروجی‌ها نیاز به بازنویسی نداشتند.
        """
        return self.layers.active.matrix

    @matrix.setter
    def matrix(self, value):
        arr = np.asarray(value, dtype=np.uint8)
        layer = self.layers.active
        if arr.shape == layer.matrix.shape:
            layer.matrix = arr
            layer.mask = np.ones(arr.shape, dtype=bool)
        else:
            # تغییر ابعاد: همه لایه‌ها باید هم‌اندازه بمانند
            layer.matrix = arr
            layer.mask = np.ones(arr.shape, dtype=bool)
        self._mask_shadow = None

    @property
    def composite_matrix(self):
        """ماتریس نهاییِ دیده‌شده (ترکیب همه لایه‌های روشن)."""
        self.sync_active_mask()
        return self.layers.composite()

    def sync_active_mask(self):
        """هر گره‌ای که روی لایه فعال دست‌کاری شده را «مالِ آن لایه» می‌کند.

        چرا لازم است؟ ده‌ها ابزار برنامه مستقیماً روی آرایه می‌نویسند و
        خبر ندارند لایه چیست. این تابع تغییرات را می‌گیرد و ماسک مالکیت
        لایه را خودش به‌روز می‌کند، بدون آن‌که آن ابزارها تغییر کنند.
        """
        layer = self.layers.active
        if layer.mask.all():
            self._mask_shadow = None
            return
        shadow = self._mask_shadow
        if shadow is None or shadow.shape != layer.matrix.shape:
            # ایراد قبلی: وقتی shadow نبود، فقط عکس گرفته می‌شد و تغییرات
            # همان دور کاملاً نادیده می‌ماند. نتیجه: اولین نقاشی روی هر
            # لایه تازه در ماسک ثبت نمی‌شد و در composite دیده نمی‌شد.
            # حالا هر گره ناصفر به‌عنوان محتوای لایه پذیرفته می‌شود.
            if shadow is None and not layer.mask.any():
                nonzero = layer.matrix != 0
                if nonzero.any():
                    layer.mask |= nonzero
            self._mask_shadow = layer.matrix.copy()
            return
        changed = (layer.matrix != shadow)
        if changed.any():
            layer.mask |= changed
        self._mask_shadow = layer.matrix.copy()

    def begin_layer_edit(self):
        """قبل از شروع یک ویرایش، عکس مرجع لایه فعال گرفته می‌شود."""
        layer = self.layers.active
        self._mask_shadow = None if layer.mask.all() else layer.matrix.copy()

    def on_layers_changed(self):
        # پس از تغییر ساختار/لایه فعال، مبنای مقایسه را از ماتریس فعلی بگیر.
        # اگر shadow خالی بماند، اولین نقاشی روی لایه نیمه‌شفاف/ماسک‌دار
        # شناسایی نمی‌شود و گره جدید وارد composite نخواهد شد.
        self.begin_layer_edit()

    @property
    def active_layer(self):
        return self.layers.active

    def layer_is_locked(self) -> bool:
        return bool(self.layers.active.locked)

    @property
    def total_knots(self) -> int:
        return self.width * self.height

    @property
    def total_maghat(self) -> float:
        return round(self.total_knots / self.knot_per_maghat, 2)

    @property
    def width_cm(self) -> float:
        return round((self.width / self.rajshmar) * 7.0, 1)

    @property
    def height_cm(self) -> float:
        return round((self.height / self.rajshmar) * 7.0, 1)

    def save_undo_state(self, label: str = "ویرایش"):
        """ثبت قدم نام‌دار در تاریخچه — باید دقیقاً قبل از اعمال تغییر صدا زده شود."""
        self.history.do(self, label)

    def undo(self) -> bool:
        return self.history.undo(self)

    def redo(self) -> bool:
        return self.history.redo(self)

    def set_knot(self, x: int, y: int, color_id: int, respect_guard: bool = True):
        """نوشتن یک گره. — فاز ۲: به‌صورت پیش‌فرض قفل ویرایش را رعایت می‌کند.

        respect_guard=False فقط برای عملیات داخلی (چسباندن، واگرد، بارگذاری
        فایل) استفاده می‌شود که نباید قفل بخورند.

        خروجی: True اگر گره واقعاً نوشته شد.
        """
        if not (0 <= x < self.width and 0 <= y < self.height):
            return False
        if respect_guard and not self.guard.allows(x, y):
            return False
        self.matrix[y, x] = color_id
        return True

    def set_knots_bulk(self, points, color_id: int, respect_guard: bool = True) -> int:
        """نوشتن گروهی چند گره یکجا — بسیار سریع‌تر از حلقه set_knot.

        points یک فهرست از (x, y) است. خروجی: تعداد گره‌های نوشته‌شده.
        """
        if not points:
            return 0
        pts = np.asarray(points, dtype=np.int64)
        xs, ys = pts[:, 0], pts[:, 1]

        inside = (xs >= 0) & (xs < self.width) & (ys >= 0) & (ys < self.height)
        xs, ys = xs[inside], ys[inside]
        if xs.size == 0:
            return 0

        if respect_guard:
            m = self.guard.active_mask()
            if m is not None:
                ok = m[ys, xs]
                xs, ys = xs[ok], ys[ok]
                if xs.size == 0:
                    return 0

        self.matrix[ys, xs] = color_id
        return int(xs.size)

    def get_knot(self, x: int, y: int) -> int:
        if 0 <= x < self.width and 0 <= y < self.height:
            return int(self.matrix[y, x])
        return 0

    def get_rgb_image(self) -> np.ndarray:
        """تصویر رنگی نقشه — فاز ۵: ترکیب همه لایه‌های روشن."""
        mat = self.composite_matrix
        lut = np.zeros((256, 3), dtype=np.uint8)
        lut[:] = 255
        for p in self.palette:
            lut[int(p["id"])] = p["rgb"]
        return lut[mat]

    def get_display_rgb(self) -> np.ndarray:
        """تصویر نمایشی روی بوم — با اعمال شفافیت لایه‌ها (opacity)."""
        self.sync_active_mask()
        lut = np.zeros((256, 3), dtype=np.uint8)
        lut[:] = 255
        for p in self.palette:
            lut[int(p["id"])] = p["rgb"]
        return self.layers.composite_rgb(lut)

    def get_color_knot_counts(self) -> dict:
        """شمارش تعداد گره‌های استفاده‌شده از هر رنگ در نقشه"""
        unique, counts = np.unique(self.composite_matrix, return_counts=True)
        counts_dict = dict(zip(unique, counts))
        result = {}
        for p in self.palette:
            result[p["id"]] = counts_dict.get(p["id"], 0)
        return result

    def get_color_by_id(self, color_id: int):
        for p in self.palette:
            if p["id"] == color_id:
                return p
        return None

    # سقف تعداد رنگ‌های پالت: شناسه‌ها ۰ تا ۲۵۵ (ماتریس گره‌ها uint8 است)
    MAX_PALETTE_COLORS = 256

    def add_color(self, rgb: tuple, name: str, thread: str = "معمولی"):
        """افزودن رنگ جدید؛ اگر پالت پر باشد None برمی‌گرداند."""
        existing_ids = {p["id"] for p in self.palette}
        new_id = 0
        while new_id in existing_ids:
            new_id += 1
        if new_id >= self.MAX_PALETTE_COLORS:
            return None

        self.palette.append({
            "id": new_id,
            "rgb": rgb,
            "name": name,
            "thread": thread,
            "checked": True
        })
        return new_id

    def update_color(self, color_id: int, rgb: tuple, name: str, thread: str):
        for p in self.palette:
            if p["id"] == color_id:
                p["rgb"] = rgb
                p["name"] = name
                p["thread"] = thread
                break

    def set_color_checked(self, color_id: int, checked: bool):
        for p in self.palette:
            if p["id"] == color_id:
                p["checked"] = checked
                break

    def get_checked_color_ids(self) -> set:
        return {p["id"] for p in self.palette if p.get("checked", True)}

    def replace_color(self, old_color_id: int, new_color_id: int,
                      delete_from_palette: bool = False) -> bool:
        """جایگزینی رنگ با رعایت قفل‌ها؛ رنگ زمینه (کد ۰) محافظت می‌شود."""
        if old_color_id == 0 or old_color_id == new_color_id:
            return False
        if self.get_color_by_id(new_color_id) is None:
            return False

        target = self.matrix == old_color_id
        changed = self.guard.preview_write_mask(target, new_color_id)
        if changed <= 0:
            return False

        self.save_undo_state("جایگزینی رنگ")
        self.guard.write_masked(target, new_color_id)

        if delete_from_palette:
            if self.layers is not None:
                still_used = any(
                    bool(np.any((layer.matrix == old_color_id) & layer.mask))
                    for layer in self.layers.layers
                )
            else:
                still_used = bool(np.any(self.matrix == old_color_id))
            if not still_used:
                self.palette = [p for p in self.palette
                                if p["id"] != old_color_id]
        return True

    def merge_palette_colors(self, colors: list) -> tuple:
        """افزودن رنگ‌های تازه پالت به انتهای پالت فعلی (RGB تکراری رد می‌شود).
        برمی‌گرداند (added, skipped, full). ثبت تاریخچه با صداکننده است."""
        added, skipped, full = 0, 0, False
        have = {tuple(int(v) for v in p["rgb"]) for p in self.palette}
        rest = list(colors)
        for c in rest:
            rgb = tuple(int(v) for v in c["rgb"])
            if rgb in have:
                skipped += 1
                continue
            nid = self.add_color(rgb, str(c.get("name", "بدون نام")), str(c.get("thread", "معمولی")))
            if nid is None:
                full = True
                skipped += len(rest) - added - skipped
                break
            have.add(rgb)
            added += 1
        return (added, skipped, full)

    def apply_palette_definitions(self, colors: list) -> int:
        """جایگزینی کامل تعاریف پالت (شناسه‌ها ۰ تا n-۱ به ترتیب فهرست).
        ماتریس دست نمی‌خورد؛ یعنی رنگ کل نقشه با همان شناسه‌ها عوض می‌شود.
        ثبت تاریخچه با صداکننده است. خطا: ValueError."""
        if not colors:
            raise ValueError("پالت خالی است.")
        if len(colors) > 256:
            raise ValueError("حداکثر ۲۵۶ رنگ.")
        new_pal = []
        for i, c in enumerate(colors):
            rgb = tuple(int(v) for v in c["rgb"])
            if len(rgb) != 3 or not all(0 <= v <= 255 for v in rgb):
                raise ValueError("کد RGB نامعتبر است.")
            new_pal.append({
                "id": i,
                "rgb": rgb,
                "name": str(c.get("name", f"رنگ {i}")),
                "thread": str(c.get("thread", "معمولی")),
                "checked": bool(c.get("checked", True)),
            })
        self.palette = new_pal
        return len(new_pal)

    def resize_canvas(self, d_left: int, d_top: int, d_right: int, d_bottom: int) -> tuple:
        """تغییر ابعاد بوم؛ مثبت=افزودن گره خالی، منفی=بریدن.

        فاز ۵: همه لایه‌ها با هم تغییر اندازه می‌دهند تا هم‌اندازه بمانند.
        ثبت تاریخچه با صداکننده است.
        """
        d_left, d_top, d_right, d_bottom = (int(d_left), int(d_top), int(d_right), int(d_bottom))
        new_w = self.width + d_left + d_right
        new_h = self.height + d_top + d_bottom
        if new_w < 1 or new_h < 1:
            raise ValueError("ابعاد جدید باید حداقل ۱ گره باشد.")
        self.layers.resize_all(d_left, d_top, d_right, d_bottom, fill_id=0)
        self.width, self.height = new_w, new_h
        self._mask_shadow = None
        self.history.max_entries = self._history_capacity()
        return (new_w, new_h)

    def rotate_canvas(self, clockwise: bool = True):
        """چرخش کل نقشه ۹۰ درجه (همه لایه‌ها با هم). ثبت تاریخچه با صداکننده است."""
        self.layers.transform_all("rot90cw" if clockwise else "rot90ccw")
        self.width, self.height = self.height, self.width
        self._mask_shadow = None
        self.history.max_entries = self._history_capacity()

    def rotate_canvas_180(self):
        """چرخش کل نقشه ۱۸۰ درجه؛ ابعاد تغییر نمی‌کند. — فاز ۱/۵"""
        self.layers.transform_all("rot180")
        self._mask_shadow = None

    def flip_canvas(self, horizontal: bool = True):
        """آینه‌کردن کل نقشه (همه لایه‌ها). — فاز ۱/۵

        horizontal=True یعنی چپ و راست جابه‌جا شوند.
        horizontal=False یعنی بالا و پایین جابه‌جا شوند.
        """
        self.layers.transform_all("fliph" if horizontal else "flipv")
        self._mask_shadow = None

    def count_color_usage(self, color_id: int) -> int:
        """تعداد گره‌هایی از نقشه که هم‌اکنون از این رنگ استفاده می‌کنند."""
        return int(np.count_nonzero(self.composite_matrix == color_id))

    def remove_color(self, color_id: int):
        """حذف مستقیم رنگ از پالت.
        برمی‌گرداند (ok، reason، count) که reason یکی از این‌هاست:
        'protected' (کد ۰ یا ناموجود)، 'in_use' (در نقشه به کار رفته)، '' (حذف موفق).
        توجه: ثبت تاریخچه با صداکننده است (قبل از فراخوانی، history.do کنید)."""
        if color_id == 0 or self.get_color_by_id(color_id) is None:
            return (False, "protected", 0)
        used = self.count_color_usage(color_id)
        if used > 0:
            return (False, "in_use", used)
        self.palette = [p for p in self.palette if p["id"] != color_id]
        return (True, "", 0)

    # =================================================================
    # فاز ۵: عملیات لایه‌ها (همه با ثبت خودکار تاریخچه)
    # =================================================================
    def layer_add(self, name=None) -> int:
        self.sync_active_mask()
        self.save_undo_state("لایه جدید")
        idx = self.layers.add_layer(name)
        self.on_layers_changed()
        self.begin_layer_edit()   # از همان اولین گره، تغییرات ثبت شود
        return idx

    def layer_duplicate(self, index=None) -> int:
        self.sync_active_mask()
        self.save_undo_state("تکثیر لایه")
        idx = self.layers.duplicate_layer(index)
        self.on_layers_changed()
        return idx

    def layer_remove(self, index=None) -> bool:
        self.sync_active_mask()
        self.save_undo_state("حذف لایه")
        ok = self.layers.remove_layer(index)
        self.on_layers_changed()
        return ok

    def layer_move(self, index: int, delta: int) -> int:
        self.sync_active_mask()
        self.save_undo_state("جابه‌جایی لایه")
        i = self.layers.move_layer(index, delta)
        self.on_layers_changed()
        return i

    def layer_merge_down(self, index=None) -> int:
        # اعتبارسنجی قبل از ایجاد ورودی تاریخچه؛ خطای ادغام نباید یک
        # عملیات نیمه‌تمام در صف Undo باقی بگذارد.
        idx = self.layers.active_index if index is None else int(index)
        if not (1 <= idx < len(self.layers)):
            raise ValueError("برای ادغام، یک لایه بالای لایه دیگری انتخاب کنید.")
        if self.layers[idx].visible != self.layers[idx - 1].visible:
            raise ValueError(
                "نمایش دو لایه یکسان نیست. برای ادغام، ابتدا هر دو لایه را "
                "نمایان یا هر دو را مخفی کنید."
            )
        self.sync_active_mask()
        self.save_undo_state("ادغام لایه با زیرین")
        i = self.layers.merge_down(idx)
        self.on_layers_changed()
        return i

    def layer_flatten(self) -> int:
        self.sync_active_mask()
        self.save_undo_state("یکی‌کردن همه لایه‌ها")
        i = self.layers.flatten()
        self.on_layers_changed()
        return i

    def layer_rename(self, index: int, name: str):
        if 0 <= index < len(self.layers):
            self.layers[index].name = str(name).strip() or self.layers[index].name

    def layer_set_active(self, index: int) -> bool:
        self.sync_active_mask()
        ok = self.layers.set_active(index)
        self.on_layers_changed()
        # عکس مرجع لایه تازه‌فعال‌شده گرفته شود تا تغییرات بعدی گم نشوند
        self.begin_layer_edit()
        return ok

    def layer_region_to_new(self, region_mask, name=None, cut=True) -> int:
        """انتقال (یا کپی) محدوده انتخابی به یک لایه تازه."""
        self.sync_active_mask()
        self.save_undo_state("انتقال محدوده به لایه جدید")
        idx = self.layers.region_to_new_layer(region_mask, name, cut)
        self.on_layers_changed()
        return idx

    def flood_fill(self, start_x: int, start_y: int, new_color_id: int):
        """الگوریتم رنگ‌پاش (سطل رنگ / Flood Fill) روی گره‌های هم‌رنگ متصل"""
        if not (0 <= start_x < self.width and 0 <= start_y < self.height):
            return

        target_color = self.get_knot(start_x, start_y)
        if target_color == new_color_id:
            return

        # --- فاز ۲: سطل رنگ از مرز ماسک فعال بیرون نمی‌زند ---
        allow = self.guard.active_mask()
        if allow is not None and not allow[start_y, start_x]:
            # نقطه شروع خودش قفل است
            return 0

        self.save_undo_state("سطل رنگ")

        h, w = self.matrix.shape
        visited = np.zeros((h, w), dtype=bool)
        queue = deque([(start_x, start_y)])
        visited[start_y, start_x] = True
        filled = 0

        while queue:
            cx, cy = queue.popleft()
            self.matrix[cy, cx] = new_color_id
            filled += 1

            for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                nx, ny = cx + dx, cy + dy
                if 0 <= nx < w and 0 <= ny < h:
                    if visited[ny, nx]:
                        continue
                    if self.matrix[ny, nx] != target_color:
                        continue
                    # مرز ماسک مثل دیوار عمل می‌کند
                    if allow is not None and not allow[ny, nx]:
                        continue
                    visited[ny, nx] = True
                    queue.append((nx, ny))

        return filled

    # =================================================================
    # فاز ۲: عملیات گروهی با رعایت ماسک فعال
    # =================================================================
    def fill_masked(self, color_id: int) -> int:
        """پر کردن همه گره‌های مجاز با یک رنگ.

        اگر هیچ قفلی فعال نباشد، کل نقشه پر می‌شود.
        خروجی: تعداد گره‌های تغییرکرده.
        """
        m = self.guard.active_mask()
        if m is None:
            changed = int(np.count_nonzero(self.matrix != color_id))
            self.matrix[:, :] = color_id
            return changed
        target = m & (self.matrix != color_id)
        changed = int(np.count_nonzero(target))
        self.matrix[target] = color_id
        return changed

    def replace_color_masked(self, old_color_id: int, new_color_id: int,
                             selection_only: bool = False) -> int:
        """تبدیل رنگ به رنگ، فقط در گره‌های مجاز.

        قفل لایه، محدوده کاری و قفل رنگ رعایت می‌شوند. با
        selection_only=True خود انتخاب حتی در صورت خاموش بودن قفل سراسری
        انتخاب نیز اجباری می‌شود. رنگ از پالت حذف نمی‌شود.
        """
        if old_color_id == new_color_id:
            return 0
        target = (self.matrix == old_color_id)
        allowed = self.guard.active_mask(force_selection=selection_only)
        if allowed is not None:
            target &= allowed
        changed = self.guard.preview_write_mask(target, new_color_id)
        if changed <= 0:
            return 0
        self.save_undo_state("جایگزینی رنگ در محدوده")
        return self.guard.write_masked(target, new_color_id)

    def masked_color_counts(self) -> dict:
        """شمارش مصرف رنگ‌ها فقط داخل ناحیه مجاز فعلی."""
        m = self.guard.active_mask()
        region = self.matrix if m is None else self.matrix[m]
        if region.size == 0:
            return {p["id"]: 0 for p in self.palette}
        unique, counts = np.unique(region, return_counts=True)
        d = dict(zip(unique, counts))
        return {p["id"]: int(d.get(p["id"], 0)) for p in self.palette}
