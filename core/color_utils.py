# -*- coding: utf-8 -*-
"""
ابزارهای تبدیل و تحلیل رنگ (Color Utilities) — فاز ۱
"""
import colorsys
import math


# ---------------------------------------------------------------------------
# تبدیل فضاهای رنگی
# ---------------------------------------------------------------------------

def rgb_to_hsl(rgb) -> tuple:
    """تبدیل (R, G, B) در بازه ۰ تا ۲۵۵ به (H, S, L)."""
    r, g, b = (max(0, min(255, int(v))) / 255.0 for v in rgb)
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    return (int(round(h * 360)) % 360, int(round(s * 100)), int(round(l * 100)))


def hsl_to_rgb(h: float, s: float, l: float) -> tuple:
    """عکس تابع بالا: (H درجه، S درصد، L درصد) به (R, G, B)."""
    h = (float(h) % 360) / 360.0
    s = max(0.0, min(100.0, float(s))) / 100.0
    l = max(0.0, min(100.0, float(l))) / 100.0
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    return (int(round(r * 255)), int(round(g * 255)), int(round(b * 255)))


def rgb_to_cmyk(rgb) -> tuple:
    """تبدیل (R, G, B) به (C, M, Y, K) — هر چهار مقدار ۰ تا ۱۰۰ درصد."""
    r, g, b = (max(0, min(255, int(v))) / 255.0 for v in rgb)
    k = 1.0 - max(r, g, b)
    if k >= 1.0 - 1e-9:            # مشکی کامل
        return (0, 0, 0, 100)
    c = (1.0 - r - k) / (1.0 - k)
    m = (1.0 - g - k) / (1.0 - k)
    y = (1.0 - b - k) / (1.0 - k)
    return (int(round(c * 100)), int(round(m * 100)),
            int(round(y * 100)), int(round(k * 100)))


def rgb_to_hex(rgb) -> str:
    """تبدیل (R, G, B) به رشته هگز مثل #1E3D59."""
    r, g, b = (max(0, min(255, int(v))) for v in rgb)
    return f"#{r:02X}{g:02X}{b:02X}"


# ---------------------------------------------------------------------------
# روشنایی و تشخیص رنگ متن مناسب
# ---------------------------------------------------------------------------

def luminance(rgb) -> float:
    """روشنایی ادراکی رنگ در بازه ۰ (سیاه) تا ۲۵۵ (سفید)."""
    r, g, b = (max(0, min(255, int(v))) for v in rgb)
    return 0.299 * r + 0.587 * g + 0.114 * b


def readable_text_color(rgb) -> str:
    """رنگ متن مناسب (سفید یا مشکی) برای نوشتن روی یک پس‌زمینه رنگی."""
    return "#FFFFFF" if luminance(rgb) < 130 else "#000000"


# ---------------------------------------------------------------------------
# فاصله دیداری رنگ‌ها در فضای CIELAB
# ---------------------------------------------------------------------------

def _srgb_to_linear(channel: float) -> float:
    """حذف گاما از یک کانال sRGB (ورودی ۰ تا ۱)."""
    if channel <= 0.04045:
        return channel / 12.92
    return ((channel + 0.055) / 1.055) ** 2.4


def rgb_to_lab(rgb) -> tuple:
    """تبدیل (R, G, B) به (L*, a*, b*) در فضای CIELAB با نقطه سفید D65."""
    r, g, b = (max(0, min(255, int(v))) / 255.0 for v in rgb)
    r, g, b = _srgb_to_linear(r), _srgb_to_linear(g), _srgb_to_linear(b)

    # ماتریس تبدیل sRGB به XYZ (D65)
    x = r * 0.4124564 + g * 0.3575761 + b * 0.1804375
    y = r * 0.2126729 + g * 0.7151522 + b * 0.0721750
    z = r * 0.0193339 + g * 0.1191920 + b * 0.9503041

    # نرمال‌سازی با نقطه سفید D65
    x /= 0.95047
    y /= 1.00000
    z /= 1.08883

    def f(t):
        return t ** (1.0 / 3.0) if t > 0.008856 else (7.787 * t) + (16.0 / 116.0)

    fx, fy, fz = f(x), f(y), f(z)
    return (116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz))


def delta_e(rgb1, rgb2) -> float:
    """فاصله دیداری دو رنگ (CIE76 ΔE).

    زیر ۱   : چشم انسان تفاوت را تشخیص نمی‌دهد
    ۱ تا ۲  : تفاوت فقط با نگاه دقیق دیده می‌شود
    ۲ تا ۱۰ : تفاوت در یک نگاه دیده می‌شود
    بالای ۵۰: رنگ‌ها کاملاً متفاوت‌اند
    """
    l1, a1, b1 = rgb_to_lab(rgb1)
    l2, a2, b2 = rgb_to_lab(rgb2)
    return math.sqrt((l1 - l2) ** 2 + (a1 - a2) ** 2 + (b1 - b2) ** 2)


def find_similar_colors(palette: list, target_rgb, threshold: float = 12.0,
                        exclude_id: int = None) -> list:
    """فهرست رنگ‌های پالت که از نظر دیداری به target_rgb نزدیک‌اند."""
    result = []
    for p in palette:
        if exclude_id is not None and p["id"] == exclude_id:
            continue
        d = delta_e(p["rgb"], target_rgb)
        if d <= threshold:
            result.append((p["id"], round(d, 2)))
    result.sort(key=lambda t: t[1])
    return result


# ---------------------------------------------------------------------------
# مرتب‌سازی پالت
# ---------------------------------------------------------------------------

SORT_MODES = {
    "id":        "کد رنگ",
    "name":      "نام رنگ",
    "usage":     "تعداد گره (پرمصرف‌ترین اول)",
    "luminance": "روشنایی (تیره به روشن)",
    "hue":       "طیف رنگی (قرمز، زرد، سبز، آبی...)",
    "thread":    "جنس نخ",
}


def sort_palette(palette: list, mode: str = "id", counts: dict = None,
                 reverse: bool = False, keep_background_first: bool = True) -> list:
    """یک نسخه مرتب‌شده از پالت برمی‌گرداند (خود پالت دست نمی‌خورد).

    نکته مهم: این تابع فقط «ترتیب نمایش» را عوض می‌کند و شناسه رنگ‌ها
    (فیلد id) را تغییر نمی‌دهد، بنابراین ماتریس نقشه سالم می‌ماند.
    """
    counts = counts or {}
    items = list(palette)

    background = None
    if keep_background_first:
        for p in items:
            if p["id"] == 0:
                background = p
                break
        if background is not None:
            items = [p for p in items if p["id"] != 0]

    if mode == "name":
        items.sort(key=lambda p: str(p.get("name", "")), reverse=reverse)
    elif mode == "usage":
        items.sort(key=lambda p: counts.get(p["id"], 0), reverse=not reverse)
    elif mode == "luminance":
        items.sort(key=lambda p: luminance(p["rgb"]), reverse=reverse)
    elif mode == "hue":
        # مرتب‌سازی سه‌مرحله‌ای: رنگ‌های خاکستری آخر فهرست می‌آیند
        def hue_key(p):
            h, s, l = rgb_to_hsl(p["rgb"])
            is_gray = 1 if s < 10 else 0
            return (is_gray, h, l)
        items.sort(key=hue_key, reverse=reverse)
    elif mode == "thread":
        items.sort(key=lambda p: (str(p.get("thread", "")), p["id"]), reverse=reverse)
    else:  # 'id'
        items.sort(key=lambda p: p["id"], reverse=reverse)

    if background is not None:
        items.insert(0, background)
    return items


def unused_color_ids(palette: list, counts: dict) -> list:
    """شناسه رنگ‌هایی که در هیچ گره‌ای از نقشه استفاده نشده‌اند.

    رنگ زمینه (کد ۰) هرگز در این فهرست نمی‌آید چون قابل حذف نیست.
    """
    return [p["id"] for p in palette
            if p["id"] != 0 and counts.get(p["id"], 0) == 0]