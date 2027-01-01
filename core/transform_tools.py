# -*- coding: utf-8 -*-
"""
ابزارهای تبدیل پیشرفته — فاز ۶
==================================
دو قابلیت که مدیر پروژه خواسته بود:

    ۱) چرخش آزاد با زاویه دلخواه (نه فقط ۹۰ درجه)
    ۲) انتخاب رنگ‌های مشابه بر اساس فاصله ΔE در فضای رنگی LAB

نکته مهم درباره چرخش آزاد:
    نقشه فرش «تصویر» نیست، شبکه گره است. اگر مثل نرم‌افزارهای عکس با
    درون‌یابی نرم (bilinear) بچرخانیم، رنگ‌های جدیدی ساخته می‌شوند که در
    کارت رنگ وجود ندارند و نقشه غیرقابل بافت می‌شود.

    پس عمداً از نزدیک‌ترین همسایه (nearest neighbour) استفاده می‌کنیم:
    هر گره مقصد، رنگ نزدیک‌ترین گره مبدأ را می‌گیرد. نتیجه کمی
    «پله‌پله» است ولی ۱۰۰٪ قابل بافت می‌ماند و هیچ رنگ تازه‌ای
    وارد پالت نمی‌شود.
"""
import numpy as np

from core.color_utils import delta_e


# ===========================================================================
# چرخش آزاد
# ===========================================================================
def rotate_free(matrix, angle_deg: float, fill_id: int = 0,
                expand: bool = True):
    """چرخش ماتریس گره با زاویه دلخواه، بدون ساختن رنگ جدید.

    angle_deg : زاویه بر حسب درجه، مثبت = خلاف عقربه ساعت
    fill_id   : رنگی که گوشه‌های خالی با آن پر می‌شود
    expand    : True یعنی بوم بزرگ شود تا هیچ گوشه‌ای بریده نشود
                False یعنی ابعاد ثابت بماند و گوشه‌ها بریده شوند

    خروجی: ماتریس جدید (ممکن است ابعادش فرق کند)
    """
    src = np.asarray(matrix, dtype=np.uint8)
    h, w = src.shape

    a = float(angle_deg) % 360.0
    # زاویه‌های مضرب ۹۰ را دقیق و بدون درون‌یابی انجام می‌دهیم
    if abs(a) < 1e-9:
        return src.copy()
    if abs(a - 90.0) < 1e-9:
        return np.rot90(src, k=1).copy()
    if abs(a - 180.0) < 1e-9:
        return np.rot90(src, k=2).copy()
    if abs(a - 270.0) < 1e-9:
        return np.rot90(src, k=3).copy()

    th = np.deg2rad(a)
    cos_t, sin_t = np.cos(th), np.sin(th)

    if expand:
        nw = int(np.ceil(abs(w * cos_t) + abs(h * sin_t)))
        nh = int(np.ceil(abs(w * sin_t) + abs(h * cos_t)))
    else:
        nw, nh = w, h
    nw, nh = max(1, nw), max(1, nh)

    # مرکز مبدأ و مقصد
    cx_s, cy_s = (w - 1) / 2.0, (h - 1) / 2.0
    cx_d, cy_d = (nw - 1) / 2.0, (nh - 1) / 2.0

    # نگاشت معکوس: برای هر گره مقصد، بگرد ببین از کجای مبدأ آمده
    yy, xx = np.meshgrid(np.arange(nh), np.arange(nw), indexing="ij")
    dx = xx - cx_d
    dy = yy - cy_d

    sx = cos_t * dx + sin_t * dy + cx_s
    sy = -sin_t * dx + cos_t * dy + cy_s

    # نزدیک‌ترین همسایه — هیچ رنگ جدیدی ساخته نمی‌شود
    sx_i = np.rint(sx).astype(np.int64)
    sy_i = np.rint(sy).astype(np.int64)

    inside = (sx_i >= 0) & (sx_i < w) & (sy_i >= 0) & (sy_i < h)

    out = np.full((nh, nw), int(fill_id), dtype=np.uint8)
    out[inside] = src[sy_i[inside], sx_i[inside]]
    return out


def rotate_free_preview_size(width: int, height: int, angle_deg: float):
    """ابعاد نهایی بعد از چرخش آزاد — برای نمایش به کاربر قبل از اجرا."""
    a = float(angle_deg) % 360.0
    if abs(a) < 1e-9 or abs(a - 180.0) < 1e-9:
        return (int(width), int(height))
    if abs(a - 90.0) < 1e-9 or abs(a - 270.0) < 1e-9:
        return (int(height), int(width))
    th = np.deg2rad(a)
    nw = int(np.ceil(abs(width * np.cos(th)) + abs(height * np.sin(th))))
    nh = int(np.ceil(abs(width * np.sin(th)) + abs(height * np.cos(th))))
    return (max(1, nw), max(1, nh))


# ===========================================================================
# انتخاب رنگ‌های مشابه (ΔE در فضای LAB)
# ===========================================================================
def similar_color_ids(palette, target_rgb, threshold: float = 12.0) -> list:
    """شناسه رنگ‌هایی از پالت که به رنگ هدف نزدیک‌ترند.

    threshold بر حسب ΔE است:
        زیر ۲   : تفاوت با چشم غیرقابل تشخیص
        ۲ تا ۱۰ : تفاوت کم، هم‌خانواده
        ۱۰ تا ۲۵: تفاوت محسوس ولی هنوز هم‌خانواده
        بالای ۵۰: رنگ‌های کاملاً متفاوت
    """
    out = []
    for p in palette:
        d = delta_e(tuple(int(v) for v in p["rgb"]),
                    tuple(int(v) for v in target_rgb))
        if d <= threshold:
            out.append((int(p["id"]), float(d)))
    out.sort(key=lambda t: t[1])
    return out


def similar_color_mask(matrix, palette, target_rgb, threshold: float = 12.0):
    """ماسک بولین همه گره‌هایی که رنگشان به رنگ هدف نزدیک است."""
    ids = [cid for cid, _d in similar_color_ids(palette, target_rgb, threshold)]
    if not ids:
        return np.zeros(np.asarray(matrix).shape, dtype=bool)
    return np.isin(matrix, ids)


def describe_similarity(palette, target_rgb, threshold: float = 12.0) -> str:
    """توضیح فارسی نتیجه جستجو — برای نمایش در پنجره."""
    found = similar_color_ids(palette, target_rgb, threshold)
    if not found:
        return "هیچ رنگی در این محدوده شباهت پیدا نشد."
    names = []
    by_id = {int(p["id"]): p for p in palette}
    for cid, d in found[:6]:
        nm = by_id.get(cid, {}).get("name", f"رنگ {cid}")
        names.append(f"{nm} (ΔE={d:.1f})")
    extra = "" if len(found) <= 6 else f" و {len(found) - 6} رنگ دیگر"
    return f"{len(found)} رنگ مشابه: " + "، ".join(names) + extra
