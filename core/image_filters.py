# -*- coding: utf-8 -*-
"""
استودیوی فیلتر تصویر (Image Filters) — فاز ۳
===============================================
نکته کلیدی که این ماژول را از یک فیلتر عکس معمولی جدا می‌کند:

    نقشه فرش یک «عکس» نیست؛ یک جدول شماره رنگ است که هر شماره‌اش
    معادل یک قلاب نخ واقعی در کارگاه است.

بنابراین اگر ساده‌لوحانه فیلتر Blur را روی نقشه اجرا کنیم، هزاران رنگ
جدید تولید می‌شود که هیچ‌کدام نخ ندارند و نقشه غیرقابل بافت می‌شود.

راه‌حل این ماژول یک زنجیره سه‌مرحله‌ای است:

    ۱) نقشه (شماره رنگ‌ها)  →  تصویر RGB
    ۲) اجرای فیلتر روی تصویر RGB
    ۳) نگاشت هر پیکسل به «نزدیک‌ترین نخ موجود در کارت رنگ»

مرحله ۳ تضمین می‌کند هیچ رنگ جدیدی ساخته نشود و نقشه همیشه قابل بافت
بماند. نگاشت در فضای CIELAB انجام می‌شود تا با چشم انسان هماهنگ باشد.
"""
import numpy as np
import cv2


# ===========================================================================
# بخش ۱ — نگاشت تصویر رنگی به نزدیک‌ترین نخ‌های کارت رنگ
# ===========================================================================

def _rgb_to_lab_array(rgb: np.ndarray) -> np.ndarray:
    """تبدیل آرایه RGB به CIELAB با استفاده از OpenCV (سریع و برداری)."""
    arr = np.asarray(rgb, dtype=np.uint8)
    if arr.ndim == 2:                      # فهرست رنگ‌ها (N, 3)
        arr = arr.reshape((-1, 1, 3))
        lab = cv2.cvtColor(arr, cv2.COLOR_RGB2LAB)
        return lab.reshape((-1, 3)).astype(np.float32)
    lab = cv2.cvtColor(arr, cv2.COLOR_RGB2LAB)
    return lab.astype(np.float32)


def map_to_palette(image_rgb: np.ndarray, palette: list,
                   allowed_ids=None, chunk_rows: int = 64) -> np.ndarray:
    """نگاشت هر پیکسل تصویر به نزدیک‌ترین رنگ کارت رنگ.

    پارامترها:
        image_rgb   : تصویر (H, W, 3) از نوع uint8
        palette     : فهرست رنگ‌های مدل (هر عضو دیکشنری با کلید id و rgb)
        allowed_ids : اگر داده شود، فقط از این نخ‌ها استفاده می‌شود
                      (مثلاً وقتی طراح می‌خواهد فیلتر فقط با ۵ نخ خاص کار کند)
        chunk_rows  : تعداد سطرهایی که هربار پردازش می‌شود — برای اینکه
                      روی نقشه‌های بزرگ حافظه سرریز نکند

    خروجی: ماتریس شماره رنگ (H, W) از نوع uint8
    """
    pool = palette
    if allowed_ids:
        allowed = set(int(i) for i in allowed_ids)
        filtered = [p for p in palette if int(p["id"]) in allowed]
        if filtered:
            pool = filtered

    pal_rgb = np.array([p["rgb"] for p in pool], dtype=np.uint8)
    pal_ids = np.array([p["id"] for p in pool], dtype=np.uint8)
    pal_lab = _rgb_to_lab_array(pal_rgb)               # (N, 3)

    h, w = image_rgb.shape[:2]
    out = np.zeros((h, w), dtype=np.uint8)

    # پردازش تکه‌تکه: ماتریس فاصله برای کل تصویر می‌تواند گیگابایت‌ها شود
    for y0 in range(0, h, chunk_rows):
        y1 = min(h, y0 + chunk_rows)
        band_lab = _rgb_to_lab_array(image_rgb[y0:y1])  # (rows, w, 3)
        flat = band_lab.reshape((-1, 3))                # (rows*w, 3)

        # فاصله اقلیدسی در فضای LAB = همان ΔE استاندارد CIE76
        d = flat[:, None, :] - pal_lab[None, :, :]
        dist = np.einsum("ijk,ijk->ij", d, d)           # سریع‌تر از sum(**2)
        best = np.argmin(dist, axis=1)

        out[y0:y1] = pal_ids[best].reshape((y1 - y0, w))

    return out


# ===========================================================================
# بخش ۲ — فیلترهای عمومی روی تصویر RGB
# ===========================================================================

def f_blur(img: np.ndarray, strength: float) -> np.ndarray:
    """محو کردن (نرم کردن لبه‌ها). شدت ۰ تا ۱۰۰."""
    k = max(1, int(round(strength / 100.0 * 15)) * 2 + 1)
    return cv2.GaussianBlur(img, (k, k), 0)


def f_sharpen(img: np.ndarray, strength: float) -> np.ndarray:
    """تیز کردن لبه‌ها (برجسته‌تر شدن جزئیات طرح)."""
    amount = strength / 100.0 * 2.0
    blurred = cv2.GaussianBlur(img, (0, 0), 3)
    out = cv2.addWeighted(img, 1.0 + amount, blurred, -amount, 0)
    return np.clip(out, 0, 255).astype(np.uint8)


def f_emboss(img: np.ndarray, strength: float) -> np.ndarray:
    """برجسته‌نمایی — طرح شبیه حکاکی روی فلز می‌شود."""
    s = strength / 100.0 * 2.0
    kernel = np.array([[-2, -1, 0],
                       [-1,  1, 1],
                       [0,   1, 2]], dtype=np.float32) * s
    out = cv2.filter2D(img.astype(np.float32), -1, kernel) + 128 * (1 - s) * 0
    return np.clip(out, 0, 255).astype(np.uint8)


def f_edges(img: np.ndarray, strength: float) -> np.ndarray:
    """تشخیص لبه — فقط خطوط طرح باقی می‌ماند (مناسب استخراج نقش)."""
    gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    lo = int(20 + (100 - strength) * 0.8)
    edges = cv2.Canny(gray, lo, lo * 2)
    inv = 255 - edges
    return cv2.cvtColor(inv, cv2.COLOR_GRAY2RGB)


def f_denoise(img: np.ndarray, strength: float) -> np.ndarray:
    """حذف نویز با حفظ لبه‌ها (فیلتر دوطرفه)."""
    d = max(3, int(strength / 100.0 * 12))
    return cv2.bilateralFilter(img, d, 75, 75)


def f_median(img: np.ndarray, strength: float) -> np.ndarray:
    """میانه‌گیری — تک‌گره‌های پرت را پاک می‌کند بدون محو کردن طرح."""
    k = max(1, int(round(strength / 100.0 * 5)) * 2 + 1)
    return cv2.medianBlur(img, k)


def f_brightness(img: np.ndarray, strength: float) -> np.ndarray:
    """روشنایی. شدت ۵۰ یعنی بدون تغییر؛ کمتر تیره‌تر، بیشتر روشن‌تر."""
    delta = (strength - 50.0) / 50.0 * 90.0
    return np.clip(img.astype(np.float32) + delta, 0, 255).astype(np.uint8)


def f_contrast(img: np.ndarray, strength: float) -> np.ndarray:
    """کنتراست. شدت ۵۰ یعنی بدون تغییر."""
    factor = 1.0 + (strength - 50.0) / 50.0
    out = (img.astype(np.float32) - 128.0) * factor + 128.0
    return np.clip(out, 0, 255).astype(np.uint8)


def f_saturation(img: np.ndarray, strength: float) -> np.ndarray:
    """غلظت رنگ. شدت ۰ یعنی سیاه‌وسفید، ۵۰ بدون تغییر، ۱۰۰ خیلی پررنگ."""
    hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV).astype(np.float32)
    hsv[:, :, 1] *= (strength / 50.0)
    hsv[:, :, 1] = np.clip(hsv[:, :, 1], 0, 255)
    return cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2RGB)


def f_hue(img: np.ndarray, strength: float) -> np.ndarray:
    """چرخش طیف رنگی. شدت ۵۰ یعنی بدون تغییر."""
    shift = (strength - 50.0) / 50.0 * 90.0
    hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV).astype(np.float32)
    hsv[:, :, 0] = (hsv[:, :, 0] + shift) % 180
    return cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2RGB)


def f_grayscale(img: np.ndarray, strength: float) -> np.ndarray:
    """تبدیل به خاکستری. شدت میزان اختلاط با رنگ اصلی است."""
    gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    gray3 = cv2.cvtColor(gray, cv2.COLOR_GRAY2RGB)
    a = strength / 100.0
    return cv2.addWeighted(gray3, a, img, 1 - a, 0)


def f_posterize(img: np.ndarray, strength: float) -> np.ndarray:
    """پله‌ای کردن رنگ‌ها — سایه‌های نرم به چند پله ساده تبدیل می‌شوند."""
    levels = max(2, int(2 + (100 - strength) / 100.0 * 14))
    step = 255.0 / (levels - 1)
    return (np.round(img / step) * step).clip(0, 255).astype(np.uint8)


def f_sepia(img: np.ndarray, strength: float) -> np.ndarray:
    """قهوه‌ای قدیمی (سپیا) — حس فرش عتیقه."""
    m = np.array([[0.393, 0.769, 0.189],
                  [0.349, 0.686, 0.168],
                  [0.272, 0.534, 0.131]], dtype=np.float32)
    sep = np.clip(img.astype(np.float32) @ m.T, 0, 255).astype(np.uint8)
    a = strength / 100.0
    return cv2.addWeighted(sep, a, img, 1 - a, 0)


# ===========================================================================
# بخش ۳ — فیلترهای تخصصی فرش
# ===========================================================================

def f_carpet_pile(img: np.ndarray, strength: float) -> np.ndarray:
    """نمای بافت پرز فرش — طرح را طوری نشان می‌دهد که انگار بافته شده.

    با افزودن یک بافت عمودی ریز (شبیه پرز خواب فرش) و کمی نرمی.
    """
    h, w = img.shape[:2]
    a = strength / 100.0

    rng = np.random.default_rng(1404)          # ثابت تا نتیجه تکرارپذیر باشد
    noise = rng.normal(0.0, 10.0 * a, (h, w)).astype(np.float32)
    # کشیدن نویز در جهت عمودی تا شبیه خواب پرز شود
    noise = cv2.GaussianBlur(noise, (1, 5), 0)

    out = img.astype(np.float32) + noise[:, :, None]
    out = np.clip(out, 0, 255).astype(np.uint8)
    return cv2.GaussianBlur(out, (3, 3), 0) if a > 0.5 else out


def f_carpet_aged(img: np.ndarray, strength: float) -> np.ndarray:
    """فرش کهنه — رنگ‌ها کمی می‌پرند و ته‌مایه قهوه‌ای می‌گیرند."""
    a = strength / 100.0

    hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV).astype(np.float32)
    hsv[:, :, 1] *= (1.0 - 0.45 * a)           # کم‌رنگ شدن
    hsv[:, :, 2] = hsv[:, :, 2] * (1.0 - 0.12 * a) + 30 * a
    faded = cv2.cvtColor(np.clip(hsv, 0, 255).astype(np.uint8),
                         cv2.COLOR_HSV2RGB)

    warm = f_sepia(faded, 45 * a)
    return warm


def f_carpet_worn(img: np.ndarray, strength: float) -> np.ndarray:
    """فرش پاخورده — لکه‌های نامنظم ساییدگی روی سطح فرش.

    از نویز نرم‌شده به‌عنوان نقشه ساییدگی استفاده می‌شود، پس لکه‌ها
    طبیعی و نامنظم‌اند نه هندسی.
    """
    h, w = img.shape[:2]
    a = strength / 100.0

    rng = np.random.default_rng(57)
    blob = rng.random((h, w)).astype(np.float32)
    # چند بار محو کردن تا لکه‌های بزرگ و نرم ساخته شود
    blob = cv2.GaussianBlur(blob, (0, 0), max(4, min(h, w) / 22.0))
    blob -= blob.min()
    blob /= max(1e-6, blob.max())

    wear = (blob ** 2) * a                     # توان دو = لکه‌ها متمرکزتر
    wear = wear[:, :, None]

    base = img.astype(np.float32)
    gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY).astype(np.float32)[:, :, None]
    # جاهای ساییده به سمت خاکستری روشن می‌روند
    out = base * (1 - wear) + (gray * 0.6 + 150 * 0.4) * wear
    return np.clip(out, 0, 255).astype(np.uint8)


def f_carpet_shake(img: np.ndarray, strength: float) -> np.ndarray:
    """لرزش بافت — کج‌شدگی خفیف سطرها، شبیه بافت دست‌باف واقعی.

    در فرش دستباف هیچ رجی کاملاً صاف نیست؛ این فیلتر همان بی‌نظمی
    طبیعی را شبیه‌سازی می‌کند.
    """
    h, w = img.shape[:2]
    amp = strength / 100.0 * 3.0
    if amp < 0.05:
        return img.copy()

    rng = np.random.default_rng(88)
    offs = rng.normal(0.0, amp, h).astype(np.float32)
    offs = cv2.GaussianBlur(offs.reshape(-1, 1), (1, 5), 0).ravel()

    xs = np.arange(w, dtype=np.float32)[None, :] + offs[:, None]
    ys = np.repeat(np.arange(h, dtype=np.float32)[:, None], w, axis=1)
    return cv2.remap(img, xs, ys, interpolation=cv2.INTER_NEAREST,
                     borderMode=cv2.BORDER_REPLICATE)


def f_carpet_symmetry_fix(img: np.ndarray, strength: float) -> np.ndarray:
    """تقویت تقارن — میانگین‌گیری طرح با آینه افقی خودش.

    برای مرتب کردن طرح‌های قرینه‌ای که دستی کشیده شده‌اند مفید است.
    """
    a = strength / 100.0
    mirrored = np.fliplr(img)
    return cv2.addWeighted(img, 1 - a * 0.5, mirrored, a * 0.5, 0)


# ===========================================================================
# بخش ۴ — فهرست فیلترها
# ===========================================================================

# ساختار هر عضو:
#   کلید داخلی: (نام فارسی، تابع، شدت پیش‌فرض، توضیح برای کاربر)
FILTERS = {
    # --- عمومی ---
    "blur":       ("محو کردن (Blur)", f_blur, 30,
                   "لبه‌های تند را نرم می‌کند؛ برای هموار کردن سایه‌ها."),
    "sharpen":    ("تیز کردن (Sharpen)", f_sharpen, 40,
                   "جزئیات و خطوط طرح را برجسته‌تر می‌کند."),
    "emboss":     ("برجسته‌نمایی (Emboss)", f_emboss, 50,
                   "طرح را شبیه حکاکی برجسته نشان می‌دهد."),
    "edges":      ("استخراج خطوط (Edge)", f_edges, 50,
                   "فقط خطوط طرح را نگه می‌دارد؛ برای گرفتن نقشه خطی."),
    "denoise":    ("حذف نویز (Denoise)", f_denoise, 40,
                   "نویز را پاک می‌کند ولی لبه‌های طرح را حفظ می‌کند."),
    "median":     ("میانه‌گیری (Median)", f_median, 30,
                   "تک‌گره‌های پرت را بدون محو کردن طرح پاک می‌کند."),
    "brightness": ("روشنایی (Brightness)", f_brightness, 50,
                   "۵۰ یعنی بدون تغییر؛ کمتر تیره‌تر، بیشتر روشن‌تر."),
    "contrast":   ("کنتراست (Contrast)", f_contrast, 50,
                   "۵۰ یعنی بدون تغییر؛ بیشتر یعنی تضاد شدیدتر."),
    "saturation": ("غلظت رنگ (Saturation)", f_saturation, 50,
                   "۰ سیاه‌وسفید، ۵۰ بدون تغییر، ۱۰۰ رنگ‌های پرزور."),
    "hue":        ("چرخش طیف (Hue)", f_hue, 50,
                   "کل رنگ‌ها را روی چرخه رنگ می‌چرخاند."),
    "grayscale":  ("سیاه‌وسفید (Grayscale)", f_grayscale, 100,
                   "طرح را به خاکستری تبدیل می‌کند."),
    "posterize":  ("پله‌ای کردن (Posterize)", f_posterize, 50,
                   "سایه‌های نرم را به چند پله ساده تبدیل می‌کند."),
    "sepia":      ("قهوه‌ای قدیمی (Sepia)", f_sepia, 70,
                   "ته‌مایه قهوه‌ای عتیقه به طرح می‌دهد."),

    # --- تخصصی فرش ---
    "carpet_pile":     ("🧶 نمای پرز فرش", f_carpet_pile, 50,
                        "طرح را طوری نشان می‌دهد که انگار واقعاً بافته شده."),
    "carpet_aged":     ("🏺 فرش کهنه", f_carpet_aged, 55,
                        "رنگ‌ها می‌پرند و حس فرش عتیقه ایجاد می‌شود."),
    "carpet_worn":     ("👣 فرش پاخورده", f_carpet_worn, 50,
                        "لکه‌های نامنظم ساییدگی روی سطح فرش می‌نشاند."),
    "carpet_shake":    ("〰 لرزش بافت دستباف", f_carpet_shake, 35,
                        "بی‌نظمی طبیعی رج‌های فرش دستباف را شبیه‌سازی می‌کند."),
    "carpet_symmetry": ("⚖ تقویت تقارن", f_carpet_symmetry_fix, 50,
                        "طرح را با آینه افقی خودش هماهنگ‌تر می‌کند."),
}

GENERAL_FILTERS = ["blur", "sharpen", "emboss", "edges", "denoise", "median",
                   "brightness", "contrast", "saturation", "hue",
                   "grayscale", "posterize", "sepia"]

CARPET_FILTERS = ["carpet_pile", "carpet_aged", "carpet_worn",
                  "carpet_shake", "carpet_symmetry"]


def filter_title(key: str) -> str:
    return FILTERS[key][0] if key in FILTERS else key


def filter_help(key: str) -> str:
    return FILTERS[key][3] if key in FILTERS else ""


def default_strength(key: str) -> int:
    return FILTERS[key][2] if key in FILTERS else 50


# ===========================================================================
# بخش ۵ — اجرای کامل زنجیره روی نقشه فرش
# ===========================================================================

def apply_filter_to_matrix(model, filter_key: str, strength: float,
                           allowed_ids=None,
                           region=None) -> np.ndarray:
    """اجرای کامل فیلتر روی نقشه و برگرداندن ماتریس پیشنهادی جدید.

    توجه: این تابع چیزی را روی مدل نمی‌نویسد. فقط یک ماتریس پیشنهادی
    برمی‌گرداند تا صداکننده آن را با نگهبان ماسک فاز ۲ اعمال کند.
    این جدایی باعث می‌شود پیش‌نمایش و اعمال واقعی از یک مسیر رد شوند.

    پارامترها:
        filter_key  : کلیدی از دیکشنری FILTERS
        strength    : شدت ۰ تا ۱۰۰
        allowed_ids : محدود کردن نخ‌های قابل استفاده در نتیجه
        region      : تاپل (x0, y0, x1, y1) برای پردازش فقط بخشی از نقشه

    خروجی: ماتریس (H, W) از نوع uint8
    """
    if filter_key not in FILTERS:
        raise ValueError(f"فیلتر ناشناخته: {filter_key}")

    func = FILTERS[filter_key][1]
    full_rgb = palette_lut(model.palette)[model.matrix]
    result = model.matrix.copy()

    if region is not None:
        x0, y0, x1, y1 = region
        x0 = max(0, int(x0)); y0 = max(0, int(y0))
        x1 = min(model.width - 1, int(x1)); y1 = min(model.height - 1, int(y1))
        if x1 < x0 or y1 < y0:
            return result
        patch = full_rgb[y0:y1 + 1, x0:x1 + 1]
    else:
        patch = full_rgb

    filtered = func(patch, float(strength))
    filtered = np.ascontiguousarray(filtered, dtype=np.uint8)

    mapped = map_to_palette(filtered, model.palette, allowed_ids)

    if region is not None:
        result[y0:y1 + 1, x0:x1 + 1] = mapped
    else:
        result = mapped

    return result


def palette_lut(palette: list) -> np.ndarray:
    """جدول تبدیل شماره رنگ به RGB — کلید سرعت در کل این ماژول.

    به‌جای حلقه زدن روی پالت برای هر رنگ (که روی نقشه بزرگ کند است)،
    یک جدول ۲۵۶تایی می‌سازیم و با یک عمل ایندکس‌گذاری نامپای کل نقشه
    را رنگی می‌کنیم.
    """
    lut = np.zeros((256, 3), dtype=np.uint8)
    for p in palette:
        lut[int(p["id"])] = p["rgb"]
    return lut


def preview_rgb(model, filter_key: str, strength: float,
                allowed_ids=None, max_side: int = 320) -> np.ndarray:
    """ساخت تصویر پیش‌نمایش کوچک و سریع برای نمایش در دیالوگ.

    ترتیب کارها عمداً این‌گونه است:
        اول ماتریس کوچک می‌شود، بعد رنگی، بعد فیلتر، بعد نگاشت به پالت.
    اگر اول رنگی می‌کردیم و بعد کوچک، روی نقشه ۱۵۰۰×۱۰۰۰ چند برابر
    کندتر می‌شد و اسلایدر شدت لگ می‌خورد.
    """
    lut = palette_lut(model.palette)

    mat = model.matrix
    h, w = mat.shape[:2]
    if max(h, w) > max_side:
        ratio = max_side / float(max(h, w))
        mat = cv2.resize(mat, (max(1, int(w * ratio)), max(1, int(h * ratio))),
                         interpolation=cv2.INTER_NEAREST)

    small = np.ascontiguousarray(lut[mat])

    func = FILTERS[filter_key][1]
    filtered = np.ascontiguousarray(func(small, float(strength)), dtype=np.uint8)

    # نگاشت به پالت تا پیش‌نمایش دقیقاً همان چیزی باشد که اعمال می‌شود
    idx = map_to_palette(filtered, model.palette, allowed_ids)
    return lut[idx]