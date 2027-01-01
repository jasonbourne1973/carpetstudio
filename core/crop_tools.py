# -*- coding: utf-8 -*-
"""ابزارهای برش (Crop) نقشه فرش.

دو نوع برش:

۱) برش انتخابی: کاربر یک محدوده مستطیلی انتخاب می‌کند و نقشه دقیقاً
   به همان محدوده بریده می‌شود.

۲) برش هوشمند: برنامه خودش حاشیه‌های خالی یا یکنواخت دور نقشه را
   پیدا می‌کند و می‌برد — مثل «trim» در نرم‌افزارهای گرافیکی.
"""
from __future__ import annotations

import numpy as np


def selection_bounds(mask) -> tuple | None:
    """کوچک‌ترین مستطیلی که کل ناحیه انتخاب‌شده را در بر می‌گیرد.

    خروجی: (x0, y0, x1, y1) به‌صورت شامل، یا None اگر انتخابی نباشد.
    """
    if mask is None:
        return None
    m = np.asarray(mask, dtype=bool)
    if not m.any():
        return None
    rows = np.flatnonzero(m.any(axis=1))
    cols = np.flatnonzero(m.any(axis=0))
    return int(cols[0]), int(rows[0]), int(cols[-1]), int(rows[-1])


def auto_crop_bounds(matrix, background_id: int = 0,
                     tolerance: float = 0.0) -> tuple:
    """پیدا کردن محدوده «واقعی» طرح با نادیده گرفتن حاشیه یکنواخت.

    tolerance درصدی است بین ۰ و ۱: اگر ۰.۰۲ بدهید، ردیفی که تا ۲٪ از
    گره‌هایش رنگی است هم «خالی» حساب می‌شود. این برای نقشه‌هایی مفید
    است که چند گره پرت در حاشیه دارند.

    خروجی: (x0, y0, x1, y1) شامل. اگر کل نقشه خالی باشد، کل نقشه
    برگردانده می‌شود تا چیزی از بین نرود.
    """
    mat = np.asarray(matrix)
    h, w = mat.shape
    content = mat != int(background_id)

    if not content.any():
        return 0, 0, w - 1, h - 1

    row_frac = content.sum(axis=1) / float(w)
    col_frac = content.sum(axis=0) / float(h)
    rows = np.flatnonzero(row_frac > tolerance)
    cols = np.flatnonzero(col_frac > tolerance)
    if rows.size == 0 or cols.size == 0:
        return 0, 0, w - 1, h - 1
    return int(cols[0]), int(rows[0]), int(cols[-1]), int(rows[-1])


def uniform_border_bounds(matrix) -> tuple:
    """برش هوشمند بدون دانستن رنگ زمینه.

    رنگ گوشه بالا-چپ را به‌عنوان رنگ حاشیه فرض می‌کند و تا جایی که
    ردیف/ستون کاملاً از همان رنگ است جلو می‌رود. برای نقشه‌هایی که
    زمینه‌شان رنگی است (نه کد صفر) مناسب است.
    """
    mat = np.asarray(matrix)
    h, w = mat.shape
    bg = int(mat[0, 0])

    top = 0
    while top < h - 1 and np.all(mat[top, :] == bg):
        top += 1
    bottom = h - 1
    while bottom > top and np.all(mat[bottom, :] == bg):
        bottom -= 1
    left = 0
    while left < w - 1 and np.all(mat[:, left] == bg):
        left += 1
    right = w - 1
    while right > left and np.all(mat[:, right] == bg):
        right -= 1
    return left, top, right, bottom


def crop_deltas(width: int, height: int, box) -> tuple:
    """تبدیل مختصات جعبه به چهار عدد مورد نیاز resize_canvas.

    resize_canvas با «چقدر از هر طرف اضافه/کم شود» کار می‌کند، پس
    مقادیر منفی یعنی بریدن.
    """
    x0, y0, x1, y1 = box
    d_left = -int(x0)
    d_top = -int(y0)
    d_right = -int(width - 1 - x1)
    d_bottom = -int(height - 1 - y1)
    return d_left, d_top, d_right, d_bottom


def knots_lost(matrix, box, background_id: int = 0) -> int:
    """چند گره رنگی با این برش از بین می‌رود (برای هشدار به کاربر)."""
    mat = np.asarray(matrix)
    x0, y0, x1, y1 = box
    keep = np.zeros(mat.shape, dtype=bool)
    keep[y0:y1 + 1, x0:x1 + 1] = True
    return int(np.count_nonzero((mat != int(background_id)) & ~keep))
