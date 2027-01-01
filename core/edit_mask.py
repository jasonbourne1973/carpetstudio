# -*- coding: utf-8 -*-
"""
نگهبان ویرایش / ماسک فعال (Edit Mask Guard) — فاز ۲
======================================================
مسئله‌ای که حل می‌کند:
    تا پیش از فاز ۲، تیک‌های کارت رنگ فقط برای «کم‌رنگ نشان دادن» بودند و
    هیچ عملیاتی به آن‌ها اهمیت نمی‌داد. همچنین قلم و سطل رنگ از مرز محدوده
    انتخابی بیرون می‌زدند.

راه‌حل:
    یک ماسک بولین هم‌اندازه نقشه ساخته می‌شود که می‌گوید «اجازه نوشتن روی
    کدام گره‌ها را داریم». این ماسک از اشتراک (AND) دو شرط ساخته می‌شود:

        ۱) قفل رنگ    : گره‌ای که رنگ فعلی‌اش در کارت رنگ تیک دارد
        ۲) قفل محدوده : گره‌ای که داخل محدوده انتخابی است
        ۳) محدوده کاری لایه : گره‌ای که در ناحیه مجاز همان لایه قرار دارد

    اگر هر دو خاموش باشند، ماسک None برمی‌گردد یعنی «همه‌جا آزاد است»
    و برنامه دقیقاً مثل قبل رفتار می‌کند (سازگاری کامل با نسخه قدیمی).
"""
import numpy as np


class EditMaskGuard:
    """نگهبان ماسک ویرایش که به یک CarpetModel وصل می‌شود."""

    def __init__(self, model):
        self.model = model

        # آیا عملیات فقط روی رنگ‌های تیک‌خورده اعمال شود؟
        self.lock_to_checked_colors = False

        # آیا عملیات فقط داخل محدوده انتخابی اعمال شود؟
        self.lock_to_selection = True

        # ماسک محدوده انتخابی؛ توسط بوم (canvas) پر می‌شود
        self._region_mask = None

    # =====================================================================
    # ماسک محدوده انتخابی
    # =====================================================================
    def set_region_mask(self, mask):
        """ثبت ماسک محدوده انتخابی."""
        if mask is None:
            self._region_mask = None
            return
        arr = np.asarray(mask, dtype=bool)
        if arr.shape != self.model.matrix.shape:
            # اگر ابعاد نخواند (مثلاً بعد از چرخش نقشه) ماسک را دور می‌ریزیم
            self._region_mask = None
            return
        self._region_mask = arr

    def set_region_rect(self, x0: int, y0: int, x1: int, y1: int):
        """ساخت ماسک محدوده از روی یک مستطیل (مختصات شامل مرزها)."""
        m = np.zeros(self.model.matrix.shape, dtype=bool)
        h, w = m.shape
        x0 = max(0, min(w - 1, int(x0)))
        x1 = max(0, min(w - 1, int(x1)))
        y0 = max(0, min(h - 1, int(y0)))
        y1 = max(0, min(h - 1, int(y1)))
        m[min(y0, y1):max(y0, y1) + 1, min(x0, x1):max(x0, x1) + 1] = True
        self._region_mask = m

    def clear_region(self):
        """پاک کردن ماسک محدوده انتخابی."""
        self._region_mask = None

    def has_region(self) -> bool:
        return self._region_mask is not None

    # =====================================================================
    # ماسک رنگ
    # =====================================================================
    def color_mask(self):
        """ماسک گره‌هایی که رنگشان در کارت رنگ تیک خورده است."""
        checked = self.model.get_checked_color_ids()
        all_ids = {p["id"] for p in self.model.palette}
        if checked >= all_ids:
            return None            # همه تیک دارند = بدون محدودیت

        if not checked:
            # هیچ رنگی تیک ندارد = هیچ گره‌ای قابل ویرایش نیست
            return np.zeros(self.model.matrix.shape, dtype=bool)

        # np.isin سریع‌ترین راه برای ساخت ماسک چندرنگی است
        return np.isin(self.model.matrix, list(checked))

    def checked_color_count(self) -> int:
        return len(self.model.get_checked_color_ids())

    # =====================================================================
    # ماسک نهایی
    # =====================================================================
    def layer_locked(self) -> bool:
        """آیا لایه فعال قفل است؟ — فاز ۵"""
        stack = getattr(self.model, "layers", None)
        if stack is None:
            return False
        return bool(stack.active.locked)

    def active_mask(self, respect_color: bool = True,
                    respect_selection: bool = True,
                    respect_work_area: bool = True,
                    force_selection: bool = False):
        """ماسک نهایی اجازه نوشتن؛ None یعنی هیچ محدودیتی فعال نیست.

        قفل لایه، محدوده کاری لایه، قفل رنگ و قفل انتخاب همگی در یک
        مسیر مرکزی ترکیب می‌شوند تا ابزارهای مختلف نتوانند محدودیت‌ها
        را با نوشتن مستقیم روی ماتریس دور بزنند.
        """
        if self.layer_locked():
            return np.zeros(self.model.matrix.shape, dtype=bool)

        parts = []
        stack = getattr(self.model, "layers", None)
        if respect_work_area and stack is not None:
            work_area = getattr(stack.active, "work_area", None)
            if work_area is not None:
                work_area = np.asarray(work_area, dtype=bool)
                if work_area.shape != self.model.matrix.shape:
                    return np.zeros(self.model.matrix.shape, dtype=bool)
                parts.append(work_area)

        if respect_color and self.lock_to_checked_colors:
            cm = self.color_mask()
            if cm is not None:
                parts.append(cm)

        if (respect_selection and (self.lock_to_selection or force_selection)
                and self._region_mask is not None):
            if self._region_mask.shape != self.model.matrix.shape:
                return np.zeros(self.model.matrix.shape, dtype=bool)
            parts.append(self._region_mask)

        if not parts:
            return None
        result = parts[0]
        for extra in parts[1:]:
            result = result & extra
        return result

    def allows_mask(self, mask) -> bool:
        """آیا تمام گره‌های ماسک‌شده مجاز به تغییر هستند؟"""
        target = np.asarray(mask, dtype=bool)
        if target.shape != self.model.matrix.shape:
            raise ValueError("ابعاد ماسک عملیات با نقشه یکی نیست.")
        if not target.any():
            return True
        allowed = self.active_mask()
        return allowed is None or bool(np.all(allowed[target]))

    def preview_write_mask(self, mask, values) -> int:
        """تعداد گره‌هایی که یک نوشتن ماسک‌دار واقعاً تغییر می‌دهد؛ بدون اعمال."""
        target = np.asarray(mask, dtype=bool)
        if target.shape != self.model.matrix.shape:
            raise ValueError("ابعاد ماسک عملیات با نقشه یکی نیست.")
        allowed = self.active_mask()
        if allowed is not None:
            target = target & allowed
        if not target.any():
            return 0

        values = np.asarray(values, dtype=self.model.matrix.dtype)
        if values.ndim == 0:
            changed = target & (self.model.matrix != values.item())
        else:
            if values.shape != self.model.matrix.shape:
                raise ValueError("ماتریس مقادیر جدید با نقشه هم‌اندازه نیست.")
            changed = target & (self.model.matrix != values)
        return int(np.count_nonzero(changed))

    def write_masked(self, mask, values) -> int:
        """نوشتن مقدار یا ماتریس فقط در گره‌های مجاز."""
        target = np.asarray(mask, dtype=bool)
        if target.shape != self.model.matrix.shape:
            raise ValueError("ابعاد ماسک عملیات با نقشه یکی نیست.")
        allowed = self.active_mask()
        if allowed is not None:
            target = target & allowed
        if not target.any():
            return 0

        values = np.asarray(values, dtype=self.model.matrix.dtype)
        if values.ndim == 0:
            changed = target & (self.model.matrix != values.item())
            self.model.matrix[changed] = values.item()
        else:
            if values.shape != self.model.matrix.shape:
                raise ValueError("ماتریس مقادیر جدید با نقشه هم‌اندازه نیست.")
            changed = target & (self.model.matrix != values)
            self.model.matrix[changed] = values[changed]
        return int(np.count_nonzero(changed))

    def preview_write_region(self, x: int, y: int, values, mask=None,
                            respect_color: bool = True,
                            respect_selection: bool = True) -> int:
        """تعداد تغییرات بافر محلی بدون اعمال آن."""
        values = np.asarray(values, dtype=self.model.matrix.dtype)
        if values.ndim != 2:
            raise ValueError("بافر نوشتن باید دوبعدی باشد.")
        bh, bw = values.shape
        local_mask = (np.ones((bh, bw), dtype=bool) if mask is None
                      else np.asarray(mask, dtype=bool))
        if local_mask.shape != values.shape:
            raise ValueError("ابعاد ماسک بافر با خود بافر یکی نیست.")

        x, y = int(x), int(y)
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.model.width, x + bw), min(self.model.height, y + bh)
        if x1 <= x0 or y1 <= y0:
            return 0
        sx0, sy0 = x0 - x, y0 - y
        sx1, sy1 = sx0 + (x1 - x0), sy0 + (y1 - y0)
        local_mask = local_mask[sy0:sy1, sx0:sx1]
        src = values[sy0:sy1, sx0:sx1]
        current = self.model.matrix[y0:y1, x0:x1]
        allowed = self.active_mask(respect_color=respect_color,
                                   respect_selection=respect_selection)
        if allowed is not None:
            local_mask = local_mask & allowed[y0:y1, x0:x1]
        return int(np.count_nonzero(local_mask & (current != src)))

    def write_region(self, x: int, y: int, values, mask=None,
                     respect_color: bool = True,
                     respect_selection: bool = True) -> int:
        """نوشتن بافر دوبعدی در مختصات بوم با رعایت همه محدودیت‌ها."""
        values = np.asarray(values, dtype=self.model.matrix.dtype)
        if values.ndim != 2:
            raise ValueError("بافر نوشتن باید دوبعدی باشد.")
        bh, bw = values.shape
        if mask is None:
            local_mask = np.ones((bh, bw), dtype=bool)
        else:
            local_mask = np.asarray(mask, dtype=bool)
            if local_mask.shape != values.shape:
                raise ValueError("ابعاد ماسک بافر با خود بافر یکی نیست.")

        x, y = int(x), int(y)
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.model.width, x + bw), min(self.model.height, y + bh)
        if x1 <= x0 or y1 <= y0:
            return 0

        sx0, sy0 = x0 - x, y0 - y
        sx1, sy1 = sx0 + (x1 - x0), sy0 + (y1 - y0)
        local_mask = local_mask[sy0:sy1, sx0:sx1]
        src = values[sy0:sy1, sx0:sx1]
        current = self.model.matrix[y0:y1, x0:x1]

        allowed = self.active_mask(respect_color=respect_color,
                                   respect_selection=respect_selection)
        if allowed is not None:
            local_mask = local_mask & allowed[y0:y1, x0:x1]
        if not local_mask.any():
            return 0

        changed = local_mask & (current != src)
        current[changed] = src[changed]
        return int(np.count_nonzero(changed))

    def is_restricted(self) -> bool:
        """آیا در حال حاضر محدودیتی فعال است؟"""
        mask = self.active_mask()
        return mask is not None and not bool(np.all(mask))

    def allows(self, x: int, y: int) -> bool:
        """آیا نوشتن روی گره (x, y) مجاز است؟"""
        m = self.active_mask()
        if m is None:
            return True
        h, w = m.shape
        if not (0 <= x < w and 0 <= y < h):
            return False
        return bool(m[y, x])

    def allowed_knot_count(self) -> int:
        """تعداد گره‌هایی که هم‌اکنون قابل ویرایش‌اند."""
        m = self.active_mask()
        if m is None:
            return int(self.model.matrix.size)
        return int(np.count_nonzero(m))

    # =====================================================================
    # اعمال یک ماتریس جدید با رعایت ماسک
    # =====================================================================
    def apply_matrix(self, new_matrix) -> int:
        """جایگزینی ماتریس نقشه فقط در گره‌های مجاز.

        عملیات سنگین (گرادیان، حذف نقطه‌های پرت، کوانتیزه، فیلترها) نتیجه
        خودشان را به‌صورت یک ماتریس کامل تحویل می‌دهند؛ این تابع آن ماتریس
        را فقط جایی می‌نشاند که ماسک اجازه می‌دهد.

        خروجی: تعداد گره‌هایی که واقعاً تغییر کردند.
        """
        new_matrix = np.asarray(new_matrix, dtype=self.model.matrix.dtype)
        if new_matrix.shape != self.model.matrix.shape:
            raise ValueError(
                "ابعاد ماتریس جدید با نقشه فعلی یکی نیست: "
                f"{new_matrix.shape} در برابر {self.model.matrix.shape}"
            )

        allowed = self.active_mask()
        changed_mask = (new_matrix != self.model.matrix)
        if allowed is not None:
            changed_mask &= allowed
        changed = int(np.count_nonzero(changed_mask))
        if changed:
            # ماتریس فعال را درجا به‌روزرسانی کن؛ setter مدل ماسک مالکیت
            # لایه را به all-True تبدیل می‌کند و شفافیت لایه را از بین می‌برد.
            self.model.matrix[changed_mask] = new_matrix[changed_mask]
            if hasattr(self.model, "sync_active_mask"):
                self.model.sync_active_mask()
        return changed

    def preview_affected(self, new_matrix) -> int:
        """تعداد گره‌هایی که با apply_matrix تغییر می‌کنند — بدون اعمال واقعی."""
        new_matrix = np.asarray(new_matrix, dtype=self.model.matrix.dtype)
        if new_matrix.shape != self.model.matrix.shape:
            return 0
        diff = (new_matrix != self.model.matrix)
        m = self.active_mask()
        if m is not None:
            diff = diff & m
        return int(np.count_nonzero(diff))

    # =====================================================================
    # توضیح وضعیت برای نمایش به کاربر
    # =====================================================================
    def describe(self) -> str:
        """یک جمله فارسی که وضعیت فعلی قفل‌ها را توضیح می‌دهد."""
        bits = []
        if self.layer_locked():
            name = self.model.layers.active.name
            return f"🔒 لایه «{name}» قفل است — ابتدا قفلش را باز کنید"
        if self.lock_to_checked_colors:
            n = self.checked_color_count()
            total = len(self.model.palette)
            bits.append(f"فقط {n} رنگ از {total} رنگ")
        if self.lock_to_selection and self._region_mask is not None:
            bits.append("فقط داخل محدوده انتخابی")
        stack = getattr(self.model, "layers", None)
        work_area = getattr(stack.active, "work_area", None) if stack is not None else None
        if work_area is not None and not np.asarray(work_area, dtype=bool).all():
            bits.append("فقط داخل محدوده کاری لایه")

        if not bits:
            return "🔓 بدون محدودیت — ویرایش روی کل نقشه"

        allowed = self.allowed_knot_count()
        total_knots = int(self.model.matrix.size)
        pct = allowed / max(1, total_knots) * 100.0
        return (f"🔒 قفل ویرایش: {' و '.join(bits)}  "
                f"({allowed:,} گره = {pct:.1f}٪ از نقشه)")