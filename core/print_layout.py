# -*- coding: utf-8 -*-
"""
موتور چیدمان چاپ حرفه‌ای (Professional Print Layout) — فاز ۴
==============================================================
این ماژول جای `export_checkered_pdf` قدیمی را می‌گیرد و همه چیزهایی را
که یک چاپخانه واقعی لازم دارد قابل تنظیم می‌کند:

    * اندازه کاغذ (A5 تا A0، Letter، Legal، Tabloid یا سفارشی)
    * جهت کاغذ (ایستاده / خوابیده)
    * حاشیه چهارطرف به میلی‌متر
    * DPI خروجی
    * سربرگ و پابرگ کامل با لوگو و متن تبلیغاتی
    * خانه‌بندی ۵ و ۱۰ با ضخامت و رنگ قابل تنظیم
    * شماره‌گذاری رج و گره در چهار طرف
    * حالت «اندازه واقعی گره» یا «جا شدن در صفحه»
    * علامت‌های برش و همپوشانی صفحات برای چسباندن نقشه‌های بزرگ

تمام تنظیمات در یک شیء PrintSettings جمع شده تا هم ذخیره‌شدنی باشد
و هم پیش‌نمایش و خروجی نهایی دقیقاً از یک مسیر عبور کنند.
"""
import os

import numpy as np

from reportlab.lib.pagesizes import (
    A0, A1, A2, A3, A4, A5, LETTER, LEGAL, TABLOID, portrait, landscape
)
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas as rl_canvas

from core.export_engine import ensure_persian_font


# ===========================================================================
# اندازه‌های استاندارد کاغذ
# ===========================================================================
PAPER_SIZES = {
    "A5":      ("A5 (۱۴۸×۲۱۰ میلی‌متر)", A5),
    "A4":      ("A4 (۲۱۰×۲۹۷ میلی‌متر) — رایج‌ترین", A4),
    "A3":      ("A3 (۲۹۷×۴۲۰ میلی‌متر)", A3),
    "A2":      ("A2 (۴۲۰×۵۹۴ میلی‌متر)", A2),
    "A1":      ("A1 (۵۹۴×۸۴۱ میلی‌متر)", A1),
    "A0":      ("A0 (۸۴۱×۱۱۸۹ میلی‌متر) — پلاتر", A0),
    "LETTER":  ("Letter (۲۱۶×۲۷۹ میلی‌متر)", LETTER),
    "LEGAL":   ("Legal (۲۱۶×۳۵۶ میلی‌متر)", LEGAL),
    "TABLOID": ("Tabloid (۲۷۹×۴۳۲ میلی‌متر)", TABLOID),
    "CUSTOM":  ("سفارشی (اندازه دلخواه)", None),
}


class PrintSettings:
    """همه تنظیمات چاپ در یک جا.

    مقادیر پیش‌فرض طوری انتخاب شده‌اند که بدون دست زدن به هیچ گزینه‌ای،
    خروجی قابل قبولی روی A4 بگیرید.
    """

    def __init__(self):
        # --- کاغذ ---
        self.paper = "A4"
        self.landscape_mode = False
        self.custom_w_mm = 210.0
        self.custom_h_mm = 297.0

        # --- حاشیه (میلی‌متر) ---
        self.margin_top = 15.0
        self.margin_bottom = 15.0
        self.margin_left = 12.0
        self.margin_right = 12.0

        # --- تقسیم نقشه ---
        # اگر fit_to_page روشن باشد، تعداد گره هر صفحه خودکار حساب می‌شود
        # تا بیشترین استفاده از کاغذ بشود.
        self.fit_to_page = True
        self.knots_per_page_x = 50
        self.knots_per_page_y = 70
        self.cell_size_mm = 4.0          # وقتی fit_to_page خاموش است
        self.page_overlap = 0            # همپوشانی صفحات برای چسباندن

        # --- بازه رج ---
        self.start_raj = 1
        self.end_raj = None              # None یعنی تا آخر

        # --- خانه‌بندی ---
        self.grid_1 = True
        self.grid_5 = True
        self.grid_10 = True
        self.color_grid_1 = "#A8A8A8"
        self.color_grid_5 = "#404040"
        self.color_grid_10 = "#000000"
        self.width_grid_1 = 0.25
        self.width_grid_5 = 0.8
        self.width_grid_10 = 1.5

        # --- شماره‌گذاری ---
        self.show_numbers = True
        self.number_step_knot = 10
        self.number_step_raj = 5
        self.numbers_both_sides = True

        # --- سربرگ و پابرگ ---
        self.show_header = True
        self.title_text = ""             # خالی = نام طرح
        self.show_specs = True
        self.logo_path = ""
        self.show_footer = True
        self.footer_text = ""
        self.ad_text = ""                # متن تبلیغاتی کارگاه
        self.show_page_numbers = True
        self.font_size_title = 11
        self.font_size_small = 8

        # --- علامت‌های برش ---
        self.crop_marks = False

        # --- کیفیت ---
        self.dpi = 300

    # -------------------------------------------------------------
    def page_size_pt(self):
        """اندازه نهایی کاغذ بر حسب point با اعمال جهت."""
        if self.paper == "CUSTOM":
            base = (self.custom_w_mm * mm, self.custom_h_mm * mm)
        else:
            base = PAPER_SIZES.get(self.paper, ("", A4))[1]
        return landscape(base) if self.landscape_mode else portrait(base)

    def to_dict(self) -> dict:
        return dict(self.__dict__)

    @classmethod
    def from_dict(cls, data: dict):
        s = cls()
        for k, v in (data or {}).items():
            if hasattr(s, k):
                setattr(s, k, v)
        return s


# ===========================================================================
# موتور رسم
# ===========================================================================
class PrintLayoutEngine:
    """تولید PDF نقشه شطرنجی بر اساس PrintSettings."""

    def __init__(self, model, settings: PrintSettings = None):
        self.model = model
        self.s = settings or PrintSettings()

    # -------------------------------------------------------------
    def _geometry(self):
        """محاسبه هندسه صفحه: ناحیه قابل چاپ و اندازه هر خانه گره."""
        s = self.s
        page_w, page_h = s.page_size_pt()

        ml, mr = s.margin_left * mm, s.margin_right * mm
        mt, mb = s.margin_top * mm, s.margin_bottom * mm

        header_h = 34 if s.show_header else 0
        footer_h = 26 if s.show_footer else 0

        area_w = page_w - ml - mr
        area_h = page_h - mt - mb - header_h - footer_h

        # حداقل ۲۵ میلی‌متر فضای مفید لازم است وگرنه نقشه خوانا نیست
        min_area = 25 * mm
        if area_w < min_area or area_h < min_area:
            raise ValueError(
                f"با این تنظیمات فقط {area_w / mm:.0f}×{area_h / mm:.0f} "
                "میلی‌متر فضا برای نقشه می‌ماند که خیلی کم است.\n"
                "حاشیه‌ها را کم کنید یا کاغذ بزرگ‌تری انتخاب کنید."
            )

        if s.fit_to_page:
            kx = max(5, int(s.knots_per_page_x))
            ky = max(5, int(s.knots_per_page_y))
            cell = min(area_w / kx, area_h / ky)
        else:
            cell = s.cell_size_mm * mm
            kx = max(5, int(area_w // cell))
            ky = max(5, int(area_h // cell))

        return {
            "page_w": page_w, "page_h": page_h,
            "ml": ml, "mr": mr, "mt": mt, "mb": mb,
            "header_h": header_h, "footer_h": footer_h,
            "area_w": area_w, "area_h": area_h,
            "cell": cell, "kx": kx, "ky": ky,
        }

    def plan(self) -> dict:
        """محاسبه نقشه صفحه‌بندی بدون تولید فایل.

        برای نمایش به کاربر پیش از خروجی گرفتن: چند صفحه می‌شود،
        هر گره روی کاغذ چند میلی‌متر است و مقیاس چاپ چقدر است.
        """
        s = self.s
        g = self._geometry()

        end_raj = s.end_raj or self.model.height
        end_raj = min(self.model.height, max(1, int(end_raj)))
        start_raj = max(1, min(int(s.start_raj), end_raj))
        rows = end_raj - start_raj + 1

        step_x = max(1, g["kx"] - int(s.page_overlap))
        step_y = max(1, g["ky"] - int(s.page_overlap))

        cols_blocks = int(np.ceil(self.model.width / step_x))
        rows_blocks = int(np.ceil(rows / step_y))

        cell_mm = g["cell"] / mm
        # مقیاس چاپ: اندازه گره روی کاغذ نسبت به اندازه واقعی گره در فرش
        real_knot_mm = (self.model.width_cm * 10.0) / max(1, self.model.width)

        return {
            "pages": cols_blocks * rows_blocks,
            "cols_blocks": cols_blocks,
            "rows_blocks": rows_blocks,
            "knots_x": g["kx"],
            "knots_y": g["ky"],
            "cell_mm": cell_mm,
            "real_knot_mm": real_knot_mm,
            "scale_percent": (cell_mm / real_knot_mm * 100.0)
                             if real_knot_mm > 0 else 0.0,
            "start_raj": start_raj,
            "end_raj": end_raj,
            "page_w_mm": g["page_w"] / mm,
            "page_h_mm": g["page_h"] / mm,
        }

    # -------------------------------------------------------------
    def _draw_header(self, c, g, font, info: dict):
        s = self.s
        if not s.show_header:
            return
        page_h, ml, mr = g["page_h"], g["ml"], g["mr"]
        top = page_h - s.margin_top * mm

        title = s.title_text or self.model.name

        # لوگو (اگر داده شده و فایلش موجود باشد)
        text_x = ml
        if s.logo_path and os.path.isfile(s.logo_path):
            try:
                from reportlab.lib.utils import ImageReader
                img = ImageReader(s.logo_path)
                iw, ih = img.getSize()
                lh = 26.0
                lw = lh * (iw / float(ih))
                c.drawImage(img, ml, top - lh, width=lw, height=lh,
                            mask="auto")
                text_x = ml + lw + 8
            except Exception:
                pass

        c.setFillColor(colors.black)
        c.setFont(font, s.font_size_title)
        c.drawString(text_x, top - 11, str(title))

        if s.show_specs:
            m = self.model
            c.setFont(font, s.font_size_small)
            c.setFillColor(colors.HexColor("#555555"))
            c.drawString(
                text_x, top - 23,
                f"{m.width}x{m.height} knots | Rajshmar {m.rajshmar} | "
                f"{m.width_cm:.0f}x{m.height_cm:.0f} cm | "
                f"{m.total_knots:,} knots | {m.total_maghat:.2f} maghat"
            )

        # سمت چپ سربرگ: موقعیت این صفحه از نقشه
        c.setFont(font, s.font_size_small)
        c.setFillColor(colors.black)
        c.drawRightString(
            g["page_w"] - mr, top - 11,
            f"Raj {info['r0']}-{info['r1']} | Knot {info['k0']}-{info['k1']}"
        )
        if s.show_page_numbers:
            c.setFillColor(colors.HexColor("#555555"))
            c.drawRightString(
                g["page_w"] - mr, top - 23,
                f"Page {info['page_no']} / {info['total_pages']}"
            )

        # خط جداکننده
        c.setStrokeColor(colors.HexColor("#CCCCCC"))
        c.setLineWidth(0.6)
        c.line(ml, top - 29, g["page_w"] - mr, top - 29)

    def _draw_footer(self, c, g, font, info: dict):
        s = self.s
        if not s.show_footer:
            return
        ml, mr = g["ml"], g["mr"]
        base = s.margin_bottom * mm

        c.setStrokeColor(colors.HexColor("#CCCCCC"))
        c.setLineWidth(0.6)
        c.line(ml, base + 18, g["page_w"] - mr, base + 18)

        c.setFont(font, s.font_size_small)
        c.setFillColor(colors.HexColor("#666666"))

        if s.footer_text:
            c.drawString(ml, base + 6, s.footer_text)
        if s.ad_text:
            c.drawCentredString(g["page_w"] / 2.0, base + 6, s.ad_text)
        if s.show_page_numbers:
            c.drawRightString(g["page_w"] - mr, base + 6,
                              f"{info['page_no']} / {info['total_pages']}")

    def _draw_crop_marks(self, c, g):
        if not self.s.crop_marks:
            return
        L = 12.0
        pw, ph = g["page_w"], g["page_h"]
        ml, mr = g["ml"], g["mr"]
        mt, mb = g["mt"], g["mb"]
        c.setStrokeColor(colors.black)
        c.setLineWidth(0.4)
        for x, y in ((ml, mb), (pw - mr, mb), (ml, ph - mt), (pw - mr, ph - mt)):
            c.line(x - L, y, x - 2, y)
            c.line(x + 2, y, x + L, y)
            c.line(x, y - L, x, y - 2)
            c.line(x, y + 2, x, y + L)

    # -------------------------------------------------------------
    def export(self, file_path: str, progress_cb=None) -> str:
        """تولید فایل PDF نهایی.

        progress_cb اگر داده شود با (صفحه فعلی، کل صفحات) صدا زده می‌شود
        تا نوار پیشرفت پر شود.
        """
        s = self.s
        m = self.model
        g = self._geometry()
        p = self.plan()

        font = ensure_persian_font()
        c = rl_canvas.Canvas(file_path, pagesize=(g["page_w"], g["page_h"]))

        palette_map = {
            col["id"]: (col["rgb"][0] / 255.0,
                        col["rgb"][1] / 255.0,
                        col["rgb"][2] / 255.0)
            for col in m.palette
        }

        cell = g["cell"]
        kx, ky = g["kx"], g["ky"]
        step_x = max(1, kx - int(s.page_overlap))
        step_y = max(1, ky - int(s.page_overlap))

        total_pages = p["pages"]
        page_no = 0

        for rb in range(p["rows_blocks"]):
            r0 = p["start_raj"] + rb * step_y
            r1 = min(p["end_raj"], r0 + ky - 1)
            if r1 < r0:
                continue
            ph_rows = r1 - r0 + 1

            for cb in range(p["cols_blocks"]):
                k0 = cb * step_x
                k1 = min(m.width, k0 + kx) - 1
                if k1 < k0:
                    continue
                pw_cols = k1 - k0 + 1

                page_no += 1
                if progress_cb:
                    progress_cb(page_no, total_pages)

                grid_w = pw_cols * cell
                grid_h = ph_rows * cell
                ox = g["ml"] + (g["area_w"] - grid_w) / 2.0
                oy = g["mb"] + g["footer_h"] + (g["area_h"] - grid_h) / 2.0

                info = {
                    "page_no": page_no, "total_pages": total_pages,
                    "r0": r0, "r1": r1, "k0": k0 + 1, "k1": k1 + 1,
                }

                self._draw_header(c, g, font, info)
                self._draw_crop_marks(c, g)

                # ---------- خانه‌های گره ----------
                # بازه‌های هم‌رنگ در یک مستطیل ادغام می‌شوند تا حجم فایل
                # PDF چند برابر کوچک‌تر شود.
                sub = m.matrix[r0 - 1:r1, k0:k1 + 1]
                for r in range(ph_rows):
                    y = oy + (ph_rows - 1 - r) * cell
                    row_vals = sub[r]
                    run = 0
                    for k in range(1, pw_cols + 1):
                        if k == pw_cols or row_vals[k] != row_vals[run]:
                            rgb = palette_map.get(int(row_vals[run]),
                                                  (1.0, 1.0, 1.0))
                            c.setFillColorRGB(*rgb)
                            c.rect(ox + run * cell, y,
                                   (k - run) * cell, cell,
                                   fill=1, stroke=0)
                            run = k

                # ---------- خانه‌بندی ----------
                def grid(step, lw, hexcol):
                    c.setLineWidth(lw)
                    c.setStrokeColor(colors.HexColor(hexcol))
                    for gx in range(0, pw_cols + 1, step):
                        x = ox + gx * cell
                        c.line(x, oy, x, oy + grid_h)
                    for gy in range(0, ph_rows + 1, step):
                        y = oy + gy * cell
                        c.line(ox, y, ox + grid_w, y)

                if s.grid_1 and cell >= 2.2:
                    grid(1, s.width_grid_1, s.color_grid_1)
                if s.grid_5:
                    grid(5, s.width_grid_5, s.color_grid_5)
                if s.grid_10:
                    grid(10, s.width_grid_10, s.color_grid_10)

                # ---------- شماره‌گذاری ----------
                if s.show_numbers:
                    fs = max(4.5, min(9.0, cell * 0.62))
                    c.setFont(font, fs)
                    c.setFillColor(colors.black)

                    stepk = max(1, int(s.number_step_knot))
                    for gx in range(0, pw_cols + 1, stepk):
                        abs_k = k0 + gx
                        if abs_k <= 0:
                            continue
                        x = ox + gx * cell
                        c.drawCentredString(x, oy - 9, str(abs_k))
                        if s.numbers_both_sides:
                            c.drawCentredString(x, oy + grid_h + 3, str(abs_k))

                    stepr = max(1, int(s.number_step_raj))
                    for r in range(ph_rows):
                        raj = r0 + r
                        if raj % stepr:
                            continue
                        y = oy + (ph_rows - 1 - r) * cell + cell * 0.28
                        c.drawRightString(ox - 4, y, str(raj))
                        if s.numbers_both_sides:
                            c.drawString(ox + grid_w + 4, y, str(raj))

                self._draw_footer(c, g, font, info)
                c.showPage()

        c.save()
        return file_path

    # -------------------------------------------------------------
    def export_preview_page(self, file_path: str, page_index: int = 0) -> str:
        """تولید فقط یک صفحه برای پیش‌نمایش سریع.

        بدون این، پیش‌نمایش نقشه‌های بزرگ که ۴۰ صفحه می‌شوند
        چند ثانیه طول می‌کشید.
        """
        p = self.plan()
        total = max(1, p["pages"])
        page_index = max(0, min(int(page_index), total - 1))

        rb = page_index // max(1, p["cols_blocks"])
        cb = page_index % max(1, p["cols_blocks"])

        g = self._geometry()
        step_x = max(1, g["kx"] - int(self.s.page_overlap))
        step_y = max(1, g["ky"] - int(self.s.page_overlap))

        # یک نسخه موقت از تنظیمات که فقط همان یک صفحه را می‌سازد
        import copy
        sub_engine = PrintLayoutEngine(self.model, copy.copy(self.s))
        sub_engine.s.start_raj = p["start_raj"] + rb * step_y
        sub_engine.s.end_raj = min(p["end_raj"],
                                   sub_engine.s.start_raj + g["ky"] - 1)

        # برای محدود کردن ستون‌ها از یک مدل سبک استفاده می‌کنیم
        k0 = cb * step_x
        k1 = min(self.model.width, k0 + g["kx"])
        sub_engine.model = _ColumnView(self.model, k0, k1)
        return sub_engine.export(file_path)


class _ColumnView:
    """نمای فقط-خواندنی از بخشی از ستون‌های نقشه — برای پیش‌نمایش تک‌صفحه.

    به‌جای کپی کردن کل مدل، فقط ماتریس برش‌خورده را نگه می‌دارد و بقیه
    مشخصات را از مدل اصلی می‌خواند.
    """

    def __init__(self, model, k0: int, k1: int):
        self._m = model
        self.matrix = model.matrix[:, k0:k1]
        self.width = self.matrix.shape[1]
        self.height = self.matrix.shape[0]
        self.palette = model.palette
        self.name = model.name
        self.rajshmar = model.rajshmar
        self.width_cm = model.width_cm * (self.width / max(1, model.width))
        self.height_cm = model.height_cm
        self.total_knots = int(self.matrix.size)
        self.total_maghat = model.total_maghat