# -*- coding: utf-8 -*-
"""
سیستم لایه‌ها (Layer System) — فاز ۵
=======================================
هر لایه مثل یک «کاغذ پوستی» روی نقشه است:

    * ماتریس گره‌ها (matrix)  : چه رنگی روی هر گره است
    * ماسک مالکیت (mask)      : این لایه اصلاً روی کدام گره‌ها «چیزی دارد»
    * visible                 : دیده شود یا نه
    * opacity                 : میزان کدر بودن (فقط برای نمایش روی بوم)
    * locked                  : قفل ویرایش

نکته مهم درباره ماسک مالکیت:
    در نقشه فرش، هر گره یا یک رنگ دارد یا هیچ. مفهوم «نیمه‌شفاف» در بافت
    وجود ندارد. پس هر لایه فقط بخشی از گره‌ها را «در اختیار» دارد و بقیه
    گره‌هایش خالی است تا لایه‌های زیرین از آن‌ها دیده شوند.
    لایه پایه (Background) در ابتدا مالک تمام گره‌هاست، پس رفتار برنامه
    دقیقاً مثل نسخه‌های قبل می‌ماند.

opacity چه کار می‌کند؟
    فقط روی «نمایش داخل برنامه» اثر دارد، مثل کاغذ پوستی که از زیرش
    پیداست تا بتوانید طرح را با زیرش تطبیق بدهید. در خروجی PDF و اکسل و
    گزارش‌ها، هر گره یک رنگ قطعی دارد و opacity نادیده گرفته می‌شود.
"""
import copy

import numpy as np


class Layer:
    """یک لایه از نقشه."""

    # work_area: ناحیه مجاز نقاشی روی این لایه (اختیاری).
    # لایه همیشه هم‌اندازه بوم است؛ این فقط تعیین می‌کند کجا قابل
    # ویرایش باشد. None یعنی کل لایه آزاد است.
    __slots__ = ("name", "matrix", "mask", "visible", "opacity", "locked",
                 "work_area")

    def __init__(self, name, matrix, mask=None, visible=True,
                 opacity=1.0, locked=False, work_area=None):
        self.name = str(name)
        self.matrix = np.asarray(matrix, dtype=np.uint8)
        if mask is None:
            mask = np.ones(self.matrix.shape, dtype=bool)
        self.mask = np.asarray(mask, dtype=bool)
        if self.mask.shape != self.matrix.shape:
            self.mask = np.ones(self.matrix.shape, dtype=bool)
        self.visible = bool(visible)
        self.opacity = float(min(1.0, max(0.0, opacity)))
        self.locked = bool(locked)
        if work_area is None:
            self.work_area = None
        else:
            work_area = np.asarray(work_area, dtype=bool)
            if work_area.shape != self.matrix.shape:
                raise ValueError("ابعاد محدوده کاری لایه با ماتریس لایه یکی نیست.")
            self.work_area = work_area.copy()

    # ------------------------------------------------------------------
    @classmethod
    def empty(cls, name, height, width):
        """لایه کاملاً خالی (هیچ گره‌ای مال آن نیست)."""
        return cls(
            name,
            np.zeros((height, width), dtype=np.uint8),
            np.zeros((height, width), dtype=bool),
        )

    @property
    def shape(self):
        return self.matrix.shape

    def knot_count(self) -> int:
        """چند گره واقعاً روی این لایه رنگ دارد."""
        return int(np.count_nonzero(self.mask))

    def is_empty(self) -> bool:
        return not self.mask.any()

    def clone(self, new_name=None):
        return Layer(
            new_name or (self.name + " (کپی)"),
            self.matrix.copy(),
            self.mask.copy(),
            self.visible,
            self.opacity,
            self.locked,
            None if self.work_area is None else self.work_area.copy(),
        )

    # ------------------------------------------------------------------
    def resize(self, d_left, d_top, d_right, d_bottom, fill_id=0):
        """تغییر ابعاد لایه هم‌گام با تغییر ابعاد بوم."""
        h, w = self.matrix.shape
        nh = h + d_top + d_bottom
        nw = w + d_left + d_right
        if nh < 1 or nw < 1:
            raise ValueError("ابعاد جدید بوم نامعتبر است.")

        new_m = np.full((nh, nw), fill_id, dtype=np.uint8)
        new_k = np.zeros((nh, nw), dtype=bool)
        new_work_area = (None if self.work_area is None
                         else np.zeros((nh, nw), dtype=bool))

        # ناحیه مشترک قدیم و جدید
        src_y0 = max(0, -d_top)
        src_x0 = max(0, -d_left)
        src_y1 = min(h, h + d_bottom) if d_bottom < 0 else h
        src_x1 = min(w, w + d_right) if d_right < 0 else w

        dst_y0 = max(0, d_top)
        dst_x0 = max(0, d_left)
        ch = min(src_y1 - src_y0, nh - dst_y0)
        cw = min(src_x1 - src_x0, nw - dst_x0)
        if ch > 0 and cw > 0:
            new_m[dst_y0:dst_y0 + ch, dst_x0:dst_x0 + cw] = \
                self.matrix[src_y0:src_y0 + ch, src_x0:src_x0 + cw]
            new_k[dst_y0:dst_y0 + ch, dst_x0:dst_x0 + cw] = \
                self.mask[src_y0:src_y0 + ch, src_x0:src_x0 + cw]
            if new_work_area is not None:
                new_work_area[dst_y0:dst_y0 + ch, dst_x0:dst_x0 + cw] = self.work_area[src_y0:src_y0 + ch, src_x0:src_x0 + cw]

        self.matrix = new_m
        self.mask = new_k
        self.work_area = new_work_area

    def transform(self, kind: str):
        """چرخش و آینه‌کردن لایه (هم‌گام با کل بوم)."""
        if kind == "rot90cw":
            self.matrix = np.rot90(self.matrix, k=-1).copy()
            self.mask = np.rot90(self.mask, k=-1).copy()
            if self.work_area is not None:
                self.work_area = np.rot90(self.work_area, k=-1).copy()
        elif kind == "rot90ccw":
            self.matrix = np.rot90(self.matrix, k=1).copy()
            self.mask = np.rot90(self.mask, k=1).copy()
            if self.work_area is not None:
                self.work_area = np.rot90(self.work_area, k=1).copy()
        elif kind == "rot180":
            self.matrix = np.rot90(self.matrix, k=2).copy()
            self.mask = np.rot90(self.mask, k=2).copy()
            if self.work_area is not None:
                self.work_area = np.rot90(self.work_area, k=2).copy()
        elif kind == "fliph":
            self.matrix = np.fliplr(self.matrix).copy()
            self.mask = np.fliplr(self.mask).copy()
            if self.work_area is not None:
                self.work_area = np.fliplr(self.work_area).copy()
        elif kind == "flipv":
            self.matrix = np.flipud(self.matrix).copy()
            self.mask = np.flipud(self.mask).copy()
            if self.work_area is not None:
                self.work_area = np.flipud(self.work_area).copy()
        else:
            raise ValueError(f"نوع تبدیل ناشناخته: {kind}")

    # ------------------------------------------------------------------
    def meta(self) -> dict:
        """اطلاعات متنی لایه برای ذخیره در فایل پروژه."""
        return {
            "name": self.name,
            "visible": self.visible,
            "opacity": self.opacity,
            "locked": self.locked,
            "has_work_area": self.work_area is not None,
        }


class LayerStack:
    """پشته لایه‌ها؛ ایندکس ۰ = پایین‌ترین لایه، آخرین = بالاترین."""

    MAX_LAYERS = 32

    def __init__(self, height: int, width: int, base_matrix=None):
        if base_matrix is None:
            base_matrix = np.zeros((height, width), dtype=np.uint8)
        base = Layer("لایه پایه", base_matrix,
                     np.ones((height, width), dtype=bool))
        self.layers = [base]
        self.active_index = 0

    # ---------------- دسترسی ----------------
    def __len__(self):
        return len(self.layers)

    def __iter__(self):
        return iter(self.layers)

    def __getitem__(self, i):
        return self.layers[i]

    @property
    def shape(self):
        return self.layers[0].matrix.shape

    @property
    def active(self) -> Layer:
        self.active_index = max(0, min(self.active_index, len(self.layers) - 1))
        return self.layers[self.active_index]

    def set_active(self, index: int) -> bool:
        if 0 <= index < len(self.layers):
            self.active_index = index
            return True
        return False

    def index_of(self, layer) -> int:
        for i, l in enumerate(self.layers):
            if l is layer:
                return i
        return -1

    # ---------------- مدیریت ----------------
    def add_layer(self, name=None, index=None) -> int:
        """افزودن لایه خالی جدید بالای لایه فعال. خروجی: ایندکس لایه جدید."""
        if len(self.layers) >= self.MAX_LAYERS:
            raise ValueError(
                f"حداکثر {self.MAX_LAYERS} لایه مجاز است. "
                "چند لایه را با هم ادغام کنید."
            )
        h, w = self.shape
        name = name or f"لایه {len(self.layers) + 1}"
        layer = Layer.empty(name, h, w)
        if index is None:
            index = self.active_index + 1
        index = max(0, min(index, len(self.layers)))
        self.layers.insert(index, layer)
        self.active_index = index
        return index

    def duplicate_layer(self, index=None) -> int:
        if len(self.layers) >= self.MAX_LAYERS:
            raise ValueError(f"حداکثر {self.MAX_LAYERS} لایه مجاز است.")
        index = self.active_index if index is None else index
        if not (0 <= index < len(self.layers)):
            raise ValueError("لایه‌ای برای تکثیر انتخاب نشده است.")
        clone = self.layers[index].clone()
        self.layers.insert(index + 1, clone)
        self.active_index = index + 1
        return self.active_index

    def remove_layer(self, index=None) -> bool:
        index = self.active_index if index is None else index
        if len(self.layers) <= 1:
            raise ValueError("نقشه باید حداقل یک لایه داشته باشد.")
        if not (0 <= index < len(self.layers)):
            return False
        del self.layers[index]
        self.active_index = max(0, min(self.active_index, len(self.layers) - 1))
        return True

    def move_layer(self, index: int, delta: int) -> int:
        """جابه‌جایی لایه بالا (+1) یا پایین (-1). خروجی: ایندکس جدید."""
        new_i = index + delta
        if not (0 <= index < len(self.layers)) or not (0 <= new_i < len(self.layers)):
            return index
        self.layers[index], self.layers[new_i] = \
            self.layers[new_i], self.layers[index]
        if self.active_index == index:
            self.active_index = new_i
        elif self.active_index == new_i:
            self.active_index = index
        return new_i

    def merge_down(self, index=None) -> int:
        """ادغام لایه با لایه بلافاصله زیرش. خروجی: ایندکس لایه حاصل."""
        index = self.active_index if index is None else int(index)
        if not (1 <= index < len(self.layers)):
            raise ValueError("برای ادغام، یک لایه بالای لایه دیگری انتخاب کنید.")
        top = self.layers[index]
        bottom = self.layers[index - 1]
        # یک لایه واحد نمی‌تواند وضعیت نمایش دو لایه با visibility متفاوت
        # را بدون از دست دادن محتوای پنهان یا تغییر خروجی بصری بازنمایی کند.
        if top.visible != bottom.visible:
            raise ValueError(
                "نمایش دو لایه یکسان نیست. برای ادغام، ابتدا هر دو لایه را "
                "نمایان یا هر دو را مخفی کنید."
            )
        # گره‌های لایه بالایی روی لایه پایینی می‌نشینند
        bottom.matrix[top.mask] = top.matrix[top.mask]
        bottom.mask |= top.mask
        if bottom.work_area is None or top.work_area is None:
            bottom.work_area = None
        else:
            bottom.work_area |= top.work_area
        del self.layers[index]
        self.active_index = index - 1
        return self.active_index

    def flatten(self) -> int:
        """ادغام همه لایه‌ها در یک لایه واحد."""
        comp, own = self.composite(with_mask=True)
        visible_layers = [layer for layer in self.layers if layer.visible]
        if not visible_layers or any(
                layer.work_area is None for layer in visible_layers):
            merged_work_area = None
        else:
            merged_work_area = np.logical_or.reduce(
                [layer.work_area for layer in visible_layers])
        base = Layer("لایه پایه", comp, np.ones(comp.shape, dtype=bool),
                     work_area=merged_work_area)
        self.layers = [base]
        self.active_index = 0
        return 0

    # ---------------- ترکیب ----------------
    def composite(self, with_mask=False, ignore_visibility=False):
        """ترکیب همه لایه‌های قابل مشاهده در یک ماتریس گره.

        از پایین به بالا: هر لایه گره‌های خودش را روی نتیجه می‌نشاند.
        """
        h, w = self.shape
        result = np.zeros((h, w), dtype=np.uint8)
        owned = np.zeros((h, w), dtype=bool)
        for layer in self.layers:
            if not ignore_visibility and not layer.visible:
                continue
            m = layer.mask
            if not m.any():
                continue
            result[m] = layer.matrix[m]
            owned |= m
        if with_mask:
            return result, owned
        return result

    def composite_rgb(self, palette_lut):
        """ترکیب برای نمایش روی بوم، با اعمال شفافیت (opacity).

        palette_lut یک آرایه ۲۵۶×۳ است که هر شناسه رنگ را به RGB می‌برد.
        """
        h, w = self.shape
        out = np.zeros((h, w, 3), dtype=np.float32)
        out[:] = 255.0                       # زمینه سفید زیر همه لایه‌ها
        for layer in self.layers:
            if not layer.visible or layer.opacity <= 0.001:
                continue
            m = layer.mask
            if not m.any():
                continue
            src = palette_lut[layer.matrix[m]].astype(np.float32)
            a = layer.opacity
            if a >= 0.999:
                out[m] = src
            else:
                out[m] = out[m] * (1.0 - a) + src * a
        return np.clip(out, 0, 255).astype(np.uint8)

    # ---------------- عملیات هم‌گام روی همه لایه‌ها ----------------
    def resize_all(self, d_left, d_top, d_right, d_bottom, fill_id=0):
        for l in self.layers:
            l.resize(d_left, d_top, d_right, d_bottom, fill_id)

    def transform_all(self, kind: str):
        for l in self.layers:
            l.transform(kind)

    # ---------------- انتقال محدوده به لایه جدید ----------------
    def region_to_new_layer(self, region_mask, name=None, cut=True) -> int:
        """بردن گره‌های یک محدوده از لایه فعال به یک لایه تازه.

        cut=True یعنی گره‌ها از لایه قبلی برداشته شوند (Cut)،
        cut=False یعنی فقط کپی شوند.
        """
        region = np.asarray(region_mask, dtype=bool)
        if region.shape != self.shape:
            raise ValueError("ابعاد محدوده انتخابی با نقشه یکی نیست.")
        src = self.active
        take = region & src.mask
        if not take.any():
            raise ValueError("در محدوده انتخابی، روی لایه فعال هیچ گره‌ای نیست.")

        idx = self.add_layer(name or f"محدوده {len(self.layers) + 1}")
        new = self.layers[idx]
        new.work_area = (None if src.work_area is None
                         else src.work_area.copy())
        new.matrix[take] = src.matrix[take]
        new.mask[take] = True
        if cut:
            src.mask[take] = False
        return idx

    # ---------------- ذخیره / بازیابی ----------------
    def meta_list(self) -> list:
        return [l.meta() for l in self.layers]

    def snapshot(self):
        """کپی کامل (برای تاریخچه ساختاری)."""
        return (
            [(l.name, l.matrix.copy(), l.mask.copy(),
              l.visible, l.opacity, l.locked,
              None if l.work_area is None else l.work_area.copy())
             for l in self.layers],
            self.active_index,
        )

    def restore(self, snap):
        data, active = snap
        restored = []
        for item in data:
            n, m, k, v, o, lk = item[:6]
            work_area = item[6] if len(item) > 6 else None
            restored.append(Layer(
                n, m.copy(), k.copy(), v, o, lk,
                None if work_area is None else work_area.copy()))
        self.layers = restored
        self.active_index = max(0, min(active, len(self.layers) - 1))