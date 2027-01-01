# -*- coding: utf-8 -*-
"""پالت مرجع ۲۵۶ رنگ و موتور تبدیل هوشمند به آن.

این ماژول سه کار انجام می‌دهد:

۱) پالت مرجع ۲۵۶ رنگی را از فایل JSON می‌خواند.
۲) هر تصویر یا نقشه‌ای را به نزدیک‌ترین رنگ‌های همین پالت تبدیل می‌کند.
   «نزدیک‌ترین» بر اساس فاصله در فضای CIELAB سنجیده می‌شود، نه RGB.
   دلیلش این است که فاصله در RGB با آنچه چشم انسان می‌بیند جور نیست؛
   CIELAB مخصوص همین ساخته شده و نتیجه‌اش منطقی است نه الکی.
۳) اجازه می‌دهد همان پالت به تعداد کمتری رنگ کاهش پیدا کند (مثلاً ۶۰
   یا ۵۰ رنگ) — آن هم به‌صورت هوشمند: رنگ‌هایی که واقعاً در نقشه
   بیشتر استفاده شده‌اند باقی می‌مانند.
"""
from __future__ import annotations

import json
import os

import numpy as np

try:
    import cv2
except Exception:      # pragma: no cover
    cv2 = None


# --------------------------------------------------------------------
# مسیر فایل پالت
# --------------------------------------------------------------------
def _candidate_paths() -> list:
    """همه جاهایی که ممکن است فایل پالت آنجا باشد.

    قبلاً فقط یک مسیر بررسی می‌شد و اگر کاربر پوشه assets را نساخته
    بود، خطای گنگ می‌گرفت. حالا چند محل متداول جست‌وجو می‌شود.
    """
    core_dir = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(core_dir)
    name = "palette_master_256.json"
    return [
        os.path.join(root, "assets", name),   # حالت درست و توصیه‌شده
        os.path.join(root, name),             # کنار main.py
        os.path.join(core_dir, name),         # داخل پوشه core
        os.path.join(core_dir, "assets", name),
        os.path.join(os.getcwd(), "assets", name),
        os.path.join(os.getcwd(), name),
    ]


def master_palette_path() -> str:
    """مسیر فایل پالت. اگر پیدا نشود، مسیر توصیه‌شده برگردانده می‌شود."""
    for p in _candidate_paths():
        if os.path.exists(p):
            return p
    return _candidate_paths()[0]


_CACHE = None


def load_master_palette(path: str | None = None) -> list:
    """خواندن پالت مرجع. خروجی: لیستی از dict با کلیدهای code/rgb/name/thread."""
    global _CACHE
    if _CACHE is not None and path is None:
        return _CACHE
    p = path or master_palette_path()
    if not os.path.exists(p):
        tried = "\n".join("   " + x for x in _candidate_paths())
        raise FileNotFoundError(
            "فایل پالت ۲۵۶ رنگ پیدا نشد.\n\n"
            "فایل «palette_master_256.json» را در این مسیر بگذارید:\n"
            f"   {_candidate_paths()[0]}\n\n"
            "یعنی کنار پوشه core یک پوشه به نام assets بسازید و فایل را\n"
            "داخل آن کپی کنید.\n\n"
            "مسیرهایی که بررسی شد:\n" + tried)
    with open(p, "r", encoding="utf-8") as f:
        data = json.load(f)
    colors = data.get("colors", [])
    for c in colors:
        c["rgb"] = tuple(int(v) for v in c["rgb"])
    if path is None:
        _CACHE = colors
    return colors


# --------------------------------------------------------------------
# تبدیل رنگ‌ها به فضای CIELAB
# --------------------------------------------------------------------
def _to_lab(rgb_array: np.ndarray) -> np.ndarray:
    """آرایه Nx3 از RGB را به Nx3 در فضای LAB تبدیل می‌کند."""
    a = np.asarray(rgb_array, dtype=np.uint8).reshape(-1, 1, 3)
    if cv2 is not None:
        lab = cv2.cvtColor(a, cv2.COLOR_RGB2LAB).reshape(-1, 3).astype(np.float32)
        # OpenCV مقدار L را در بازه ۰ تا ۲۵۵ می‌دهد و a,b را با ۱۲۸ جابه‌جا
        # می‌کند. برای اینکه عدد ΔE با استاندارد واقعی CIELAB بخواند
        # (که در آن L بین ۰ تا ۱۰۰ است) باید مقیاس را برگردانیم.
        lab[:, 0] *= 100.0 / 255.0
        lab[:, 1] -= 128.0
        lab[:, 2] -= 128.0
        return lab
    # پیاده‌سازی پشتیبان بدون OpenCV
    arr = a.reshape(-1, 3).astype(np.float32) / 255.0
    m = arr > 0.04045
    arr[m] = ((arr[m] + 0.055) / 1.055) ** 2.4
    arr[~m] = arr[~m] / 12.92
    mat = np.array([[0.4124, 0.3576, 0.1805],
                    [0.2126, 0.7152, 0.0722],
                    [0.0193, 0.1192, 0.9505]], dtype=np.float32)
    xyz = arr @ mat.T
    white = np.array([0.95047, 1.0, 1.08883], dtype=np.float32)
    xyz = xyz / white
    e = 216.0 / 24389.0
    k = 24389.0 / 27.0
    f = np.where(xyz > e, np.cbrt(xyz), (k * xyz + 16.0) / 116.0)
    L = 116.0 * f[:, 1] - 16.0
    A = 500.0 * (f[:, 0] - f[:, 1])
    B = 200.0 * (f[:, 1] - f[:, 2])
    return np.stack([L, A, B], axis=1)


def palette_lab(palette: list) -> np.ndarray:
    return _to_lab(np.array([c["rgb"] for c in palette], dtype=np.uint8))


# --------------------------------------------------------------------
# نگاشت به نزدیک‌ترین رنگ پالت
# --------------------------------------------------------------------
def map_rgb_to_palette(rgb_pixels: np.ndarray, palette: list,
                       chunk: int = 200_000) -> np.ndarray:
    """برای هر پیکسل، اندیس نزدیک‌ترین رنگ پالت را برمی‌گرداند.

    مقایسه در CIELAB انجام می‌شود تا نتیجه با دید چشم انسان بخواند.
    محاسبه تکه‌تکه انجام می‌شود تا برای تصاویر بزرگ حافظه پر نشود.
    """
    px = np.asarray(rgb_pixels, dtype=np.uint8).reshape(-1, 3)
    plab = palette_lab(palette)
    out = np.empty(px.shape[0], dtype=np.int32)
    for i in range(0, px.shape[0], chunk):
        part = _to_lab(px[i:i + chunk])
        d = ((part[:, None, :] - plab[None, :, :]) ** 2).sum(axis=2)
        out[i:i + chunk] = d.argmin(axis=1)
    return out


def convert_image_to_master(image_rgb: np.ndarray, palette: list | None = None):
    """تبدیل یک تصویر به رنگ‌های پالت مرجع.

    خروجی: (تصویر_تبدیل‌شده، ماتریس_اندیس، لیست_رنگ‌های_استفاده‌شده)
    """
    palette = palette or load_master_palette()
    h, w = image_rgb.shape[:2]
    idx = map_rgb_to_palette(image_rgb, palette).reshape(h, w)
    lut = np.array([c["rgb"] for c in palette], dtype=np.uint8)
    used = sorted(set(int(v) for v in np.unique(idx)))
    return lut[idx], idx, used


# --------------------------------------------------------------------
# کاهش تعداد رنگ داخل همان پالت
# --------------------------------------------------------------------
def reduce_palette(idx_matrix: np.ndarray, palette: list, n_target: int,
                   protect: set | None = None):
    """کاهش تعداد رنگ‌های به‌کاررفته در نقشه به n_target رنگ.

    روش کار — و دلیل اینکه «الکی» نیست:
      ۱) رنگ‌ها بر اساس میزان استفاده در نقشه مرتب می‌شوند.
      ۲) پرکاربردترین‌ها به‌عنوان رنگ‌های «ماندگار» انتخاب می‌شوند.
      ۳) هر رنگ حذف‌شده به نزدیک‌ترین رنگ ماندگار در CIELAB منتقل
         می‌شود — نه به یک رنگ تصادفی.

    یعنی رنگی که فقط ۵ گره دارد در رنگ اصلیِ نزدیک خودش ادغام می‌شود
    و رنگی که هزاران گره دارد دست‌نخورده می‌ماند.

    خروجی: (ماتریس_جدید، لیست_رنگ‌های_باقی‌مانده، نگاشت_قدیم_به_جدید)
    """
    idx_matrix = np.asarray(idx_matrix)
    vals, counts = np.unique(idx_matrix, return_counts=True)
    order = np.argsort(-counts)
    vals = vals[order]
    counts = counts[order]

    protect = set(protect or ())
    keep = [int(v) for v in vals if int(v) in protect]
    for v in vals:
        if len(keep) >= n_target:
            break
        if int(v) not in keep:
            keep.append(int(v))
    if not keep:
        keep = [int(vals[0])]

    plab = palette_lab(palette)
    keep_arr = np.array(keep, dtype=np.int32)
    keep_lab = plab[keep_arr]

    mapping = {}
    for v in vals:
        v = int(v)
        if v in keep:
            mapping[v] = v
            continue
        d = ((plab[v][None, :] - keep_lab) ** 2).sum(axis=1)
        mapping[v] = int(keep_arr[int(d.argmin())])

    out = idx_matrix.copy()
    for src, dst in mapping.items():
        if src != dst:
            out[idx_matrix == src] = dst
    return out, keep, mapping


def palette_subset(palette: list, codes) -> list:
    """برداشتن زیرمجموعه‌ای از پالت با حفظ کد اصلی هر رنگ."""
    want = list(codes)
    by_code = {c["code"]: c for c in palette}
    return [by_code[c] for c in want if c in by_code]


# --------------------------------------------------------------------
# گزارش کیفیت تبدیل
# --------------------------------------------------------------------
def conversion_report(original_rgb: np.ndarray, converted_rgb: np.ndarray) -> dict:
    """سنجش اینکه تبدیل چقدر به تصویر اصلی وفادار مانده است."""
    a = _to_lab(original_rgb.reshape(-1, 3))
    b = _to_lab(converted_rgb.reshape(-1, 3))
    de = np.sqrt(((a - b) ** 2).sum(axis=1))
    return {
        "mean_delta_e": float(de.mean()),
        "max_delta_e": float(de.max()),
        "p95_delta_e": float(np.percentile(de, 95)),
        "excellent_pct": float((de < 2).mean() * 100),
        "good_pct": float((de < 5).mean() * 100),
    }
