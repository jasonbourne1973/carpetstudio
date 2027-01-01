# -*- coding: utf-8 -*-
"""
موتور جامع خروجی‌ها و محاسبات نساجی فرش (Export Engine & Textile Calculations)
تولید نقشه شطرنجی برداری، نقشه کدبندی عددی، کدبندی معکوس، گزارش وزن نخ و خروجی اکسل
"""
import os
import re
import numpy as np
import cv2
from reportlab.lib.pagesizes import A4, portrait
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.pdfgen import canvas
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# ---------------------------------------------------------------------------
# جدول طول نخ مصرفی هر گره به تفکیک جنس نخ (میلی‌متر)
# خواسته مدیر پروژه: طول گره مستقل برای هر جنس نخ (به‌جای یک مقدار سراسری)
# ---------------------------------------------------------------------------
THREAD_KNOT_LENGTH_MM = {
    "معمولی":    40.0,
    "پشم":       40.0,
    "کرک":       38.0,
    "ابریشم":    32.0,
    "گل‌ابریشم": 33.0,
    "مرینوس":    41.0,
    "اکرولیک":   39.0,
}
DEFAULT_KNOT_LENGTH_MM = 40.0

# نمره متریک نخ به تفکیک جنس (متر بر گرم)
THREAD_YARN_COUNT = {
    "معمولی":    20.0,
    "پشم":       20.0,
    "کرک":       24.0,
    "ابریشم":    45.0,
    "گل‌ابریشم": 40.0,
    "مرینوس":    22.0,
    "اکرولیک":   21.0,
}
DEFAULT_YARN_COUNT = 20.0


def get_knot_length_for_thread(thread: str, fallback: float = DEFAULT_KNOT_LENGTH_MM) -> float:
    """طول نخ هر گره بر اساس جنس نخ؛ اگر جنس ناشناخته بود مقدار پیش‌فرض."""
    return THREAD_KNOT_LENGTH_MM.get(str(thread).strip(), fallback)


def get_yarn_count_for_thread(thread: str, fallback: float = DEFAULT_YARN_COUNT) -> float:
    """نمره متریک نخ بر اساس جنس نخ."""
    return THREAD_YARN_COUNT.get(str(thread).strip(), fallback)


_PERSIAN_FONT_READY = None


def ensure_persian_font() -> str:
    """ثبت فونت فارسی در reportlab. نام فونت قابل استفاده را برمی‌گرداند.

    اگر هیچ فونت فارسی پیدا نشد، به Helvetica برمی‌گردد (متن لاتین سالم می‌ماند).
    """
    global _PERSIAN_FONT_READY
    if _PERSIAN_FONT_READY is not None:
        return _PERSIAN_FONT_READY

    candidates = [
        r"C:\Windows\Fonts\tahoma.ttf",
        r"C:\Windows\Fonts\arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/Library/Fonts/Arial Unicode.ttf",
        "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "Vazir.ttf"),
    ]
    for path in candidates:
        try:
            if os.path.isfile(path):
                pdfmetrics.registerFont(TTFont("CarpetFA", path))
                _PERSIAN_FONT_READY = "CarpetFA"
                return _PERSIAN_FONT_READY
        except Exception:
            continue

    _PERSIAN_FONT_READY = "Helvetica"
    return _PERSIAN_FONT_READY


class ExportEngine:
    @staticmethod
    def export_color_knot_report(model, file_path: str) -> str:
        """Export design-oriented knot counts and palette information to XLSX.

        This report deliberately excludes yarn purchasing, production materials,
        warp/weft estimates, pricing and manufacturing costs.
        """
        counts = model.get_color_knot_counts()
        total_knots = int(model.total_knots)
        if total_knots <= 0:
            raise ValueError("نقشه خالی است و گزارش قابل تولید نیست.")

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "آمار گره و رنگ"
        ws.sheet_view.rightToLeft = True

        header_fill = PatternFill(start_color="1E3D59", end_color="1E3D59", fill_type="solid")
        header_font = Font(name="Tahoma", size=11, bold=True, color="FFFFFF")
        bold_font = Font(name="Tahoma", size=10, bold=True)
        normal_font = Font(name="Tahoma", size=10)
        thin_border = Border(
            left=Side(style="thin", color="CCCCCC"),
            right=Side(style="thin", color="CCCCCC"),
            top=Side(style="thin", color="CCCCCC"),
            bottom=Side(style="thin", color="CCCCCC"),
        )

        ws.merge_cells("A1:F1")
        ws["A1"] = f"گزارش آمار گره و رنگ: {model.name}"
        ws["A1"].font = Font(name="Tahoma", size=14, bold=True, color="17252A")
        ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 32

        info = [
            ("ابعاد نقشه (گره):", f"{model.width} × {model.height}",
             "ابعاد واقعی (cm):", f"{model.width_cm:.1f} × {model.height_cm:.1f}"),
            ("رج‌شمار:", str(model.rajshmar),
             "تعداد کل گره‌ها:", f"{total_knots:,}"),
            ("تعداد رنگ‌های پالت:", str(len(model.palette)),
             "رنگ‌های استفاده‌شده:", str(sum(1 for p in model.palette if counts.get(p["id"], 0) > 0))),
        ]
        for row_idx, values in enumerate(info, start=3):
            for col_idx, value in enumerate(values, start=1):
                cell = ws.cell(row=row_idx, column=col_idx, value=value)
                cell.font = bold_font if col_idx in (1, 3) else normal_font
                cell.alignment = Alignment(horizontal="right", vertical="center")

        headers = ["کد رنگ", "نام رنگ", "نمونه رنگ", "RGB", "تعداد گره", "درصد نقشه"]
        start_row = 7
        for col_idx, title in enumerate(headers, start=1):
            cell = ws.cell(row=start_row, column=col_idx, value=title)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = thin_border

        used_palette = [p for p in model.palette if int(counts.get(p["id"], 0)) > 0]
        used_palette.sort(key=lambda p: int(p["id"]))
        for row_idx, color in enumerate(used_palette, start=start_row + 1):
            knot_count = int(counts.get(color["id"], 0))
            rgb = tuple(int(v) for v in color["rgb"])
            values = [int(color["id"]), color.get("name", f"رنگ {color['id']}"),
                      "", "#{:02X}{:02X}{:02X}".format(*rgb),
                      knot_count, knot_count / total_knots]
            for col_idx, value in enumerate(values, start=1):
                cell = ws.cell(row=row_idx, column=col_idx, value=value)
                cell.font = normal_font
                cell.alignment = Alignment(horizontal="center", vertical="center")
                cell.border = thin_border
            hex_color = "{:02X}{:02X}{:02X}".format(*rgb)
            ws.cell(row=row_idx, column=3).fill = PatternFill(
                start_color=hex_color, end_color=hex_color, fill_type="solid")
            ws.cell(row=row_idx, column=5).number_format = "#,##0"
            ws.cell(row=row_idx, column=6).number_format = "0.00%"

        total_row = start_row + len(used_palette) + 1
        ws.cell(row=total_row, column=2, value="جمع کل").font = bold_font
        ws.cell(row=total_row, column=5, value=total_knots).font = bold_font
        ws.cell(row=total_row, column=5).number_format = "#,##0"
        ws.cell(row=total_row, column=6, value=1.0).font = bold_font
        ws.cell(row=total_row, column=6).number_format = "0.00%"
        for col_idx in range(1, 7):
            ws.cell(row=total_row, column=col_idx).border = thin_border
            ws.cell(row=total_row, column=col_idx).fill = PatternFill(
                start_color="EAEAEA", end_color="EAEAEA", fill_type="solid")

        widths = {1: 12, 2: 24, 3: 14, 4: 18, 5: 18, 6: 16}
        for col_idx, width in widths.items():
            ws.column_dimensions[openpyxl.utils.get_column_letter(col_idx)].width = width

        wb.save(file_path)
        return file_path

    @staticmethod
    def generate_coding_text(model) -> str:
        """
        تولید متن استاندارد نقشه کدبندی عددی / کامپیوتری (رج‌به‌رج).
        قالب: رج شماره X: (کد رنگ: بازه یا گره‌ها)
        مثال:
        رج 1: (1: 1-150)
        رج 2: (1: 1-10, 25) (2: 11-24) (1: 26-150)
        """
        lines = []
        lines.append(f"# نقشه کدبندی عددی کامپیوتری فرش: {model.name}")
        lines.append(f"# ابعاد: {model.width} گره در {model.height} رج | رجشمار: {model.rajshmar}")
        lines.append(f"# تعداد کل مقاط: {model.total_maghat:.2f} | تعداد کل گره‌ها: {model.total_knots:,}")
        lines.append("-" * 60)
        lines.append("")

        h, w = model.matrix.shape

        for r in range(h):
            raj_num = r + 1
            row_data = model.matrix[r, :]

            # استخراج بخش‌های پیوسته (Run-Length Encoding)
            segments = []
            curr_col = row_data[0]
            start_k = 1

            for k in range(1, w):
                if row_data[k] != curr_col:
                    segments.append((curr_col, start_k, k))
                    curr_col = row_data[k]
                    start_k = k + 1
            segments.append((curr_col, start_k, w))

            # گروه‌بندی بر اساس رنگ برای چاپ شکیل سنتی/کامپیوتری
            raj_parts = []
            for col_id, sk, ek in segments:
                if sk == ek:
                    raj_parts.append(f"({col_id}: {sk})")
                else:
                    raj_parts.append(f"({col_id}: {sk}-{ek})")

            lines.append(f"رج {raj_num:4d}: " + " ".join(raj_parts))

        return "\n".join(lines)

    @staticmethod
    def export_checkered_pdf(model, file_path: str,
                             knots_per_page_x: int = 50,
                             knots_per_page_y: int = 70,
                             start_raj: int = 1, end_raj: int = None,
                             show_numbers: bool = True,
                             page_size=None,
                             landscape_mode: bool = False,
                             title_text: str = None,
                             footer_text: str = "",
                             show_specs: bool = True,
                             knots_per_page: int = None) -> str:
        """
        تولید PDF برداری نقشه شطرنجی با خطوط راهنمای ۵ و ۱۰ تایی.

        نقشه‌های عریض‌تر از یک صفحه به‌صورت کاشی افقی هم تقسیم می‌شوند.
        پارامتر قدیمی knots_per_page برای سازگاری عقب‌رو نگه داشته شده است.
        """
        from reportlab.lib.pagesizes import A4, landscape as rl_landscape

        if knots_per_page is not None:
            knots_per_page_x = int(knots_per_page)

        if page_size is None:
            page_size = A4
        page_size = rl_landscape(page_size) if landscape_mode else portrait(page_size)

        if end_raj is None or end_raj > model.height:
            end_raj = model.height
        start_raj = max(1, int(start_raj))
        end_raj = min(model.height, int(end_raj))
        if end_raj < start_raj:
            raise ValueError("بازه رج نامعتبر است.")

        knots_per_page_x = max(10, min(int(knots_per_page_x), model.width))
        knots_per_page_y = max(10, int(knots_per_page_y))

        font_name = ensure_persian_font()
        c = canvas.Canvas(file_path, pagesize=page_size)
        page_w, page_h = page_size

        margin = 38
        header_h = 26
        footer_h = 22
        printable_w = page_w - (2 * margin)
        printable_h = page_h - (2 * margin) - header_h - footer_h

        palette_map = {
            col["id"]: (col["rgb"][0] / 255.0, col["rgb"][1] / 255.0, col["rgb"][2] / 255.0)
            for col in model.palette
        }

        cols_blocks = int(np.ceil(model.width / knots_per_page_x))
        rows_blocks = int(np.ceil((end_raj - start_raj + 1) / knots_per_page_y))
        total_pages = cols_blocks * rows_blocks
        title = title_text or model.name
        page_no = 0

        for rb in range(rows_blocks):
            p_start_raj = start_raj + rb * knots_per_page_y
            p_end_raj = min(end_raj, p_start_raj + knots_per_page_y - 1)
            p_height = p_end_raj - p_start_raj + 1

            for cb in range(cols_blocks):
                page_no += 1
                k_start = cb * knots_per_page_x
                k_end = min(model.width, k_start + knots_per_page_x) - 1
                p_width = k_end - k_start + 1

                cell_size = min(printable_w / p_width, printable_h / p_height)
                grid_w = p_width * cell_size
                grid_h = p_height * cell_size
                start_x = margin + (printable_w - grid_w) / 2.0
                start_y = margin + footer_h

                # ---------- سربرگ ----------
                c.setFont(font_name, 10)
                c.drawString(margin, page_h - margin, f"{title}")
                c.setFont(font_name, 8)
                if show_specs:
                    c.drawString(
                        margin, page_h - margin - 12,
                        f"{model.width}x{model.height} knots | Rajshmar {model.rajshmar} | "
                        f"{model.width_cm:.0f}x{model.height_cm:.0f} cm | "
                        f"{model.total_maghat:.2f} maghat"
                    )
                c.drawRightString(
                    page_w - margin, page_h - margin,
                    f"Raj {p_start_raj}-{p_end_raj} | Knot {k_start + 1}-{k_end + 1} | "
                    f"Page {page_no}/{total_pages}"
                )

                # ---------- خانه‌های گره (با ادغام بازه‌های هم‌رنگ) ----------
                sub = model.matrix[p_start_raj - 1:p_end_raj, k_start:k_end + 1]
                for r in range(p_height):
                    y = start_y + (p_height - 1 - r) * cell_size
                    row_vals = sub[r]
                    run_start = 0
                    for k in range(1, p_width + 1):
                        if k == p_width or row_vals[k] != row_vals[run_start]:
                            rgb = palette_map.get(int(row_vals[run_start]), (1.0, 1.0, 1.0))
                            c.setFillColorRGB(*rgb)
                            c.rect(start_x + run_start * cell_size, y,
                                   (k - run_start) * cell_size, cell_size,
                                   fill=1, stroke=0)
                            run_start = k

                # ---------- شبکه شطرنجی ----------
                def draw_grid(step, line_width, color):
                    c.setLineWidth(line_width)
                    c.setStrokeColor(color)
                    for gx in range(0, p_width + 1, step):
                        x = start_x + gx * cell_size
                        c.line(x, start_y, x, start_y + grid_h)
                    for gy in range(0, p_height + 1, step):
                        y = start_y + gy * cell_size
                        c.line(start_x, y, start_x + grid_w, y)

                draw_grid(1, 0.25, colors.HexColor("#A8A8A8"))
                draw_grid(5, 0.8, colors.HexColor("#404040"))
                draw_grid(10, 1.5, colors.black)

                # ---------- شماره‌گذاری رج و گره ----------
                if show_numbers:
                    c.setFont(font_name, max(5, min(9, int(cell_size * 0.6))))
                    c.setFillColor(colors.black)
                    for gx in range(0, p_width + 1, 10):
                        abs_k = k_start + gx
                        if abs_k > 0:
                            c.drawCentredString(start_x + gx * cell_size,
                                                start_y - 10, str(abs_k))
                    for r in range(p_height):
                        actual_raj = p_start_raj + r
                        if actual_raj % 5 == 0:
                            y = start_y + (p_height - 1 - r) * cell_size + cell_size / 4.0
                            c.drawRightString(start_x - 4, y, str(actual_raj))
                            c.drawString(start_x + grid_w + 4, y, str(actual_raj))

                # ---------- پابرگ ----------
                if footer_text:
                    c.setFont(font_name, 8)
                    c.setFillColor(colors.HexColor("#666666"))
                    c.drawCentredString(page_w / 2.0, margin / 2.0, footer_text)

                c.showPage()

        c.save()
        return file_path

    @staticmethod
    def export_coding_pdf(model, file_path: str,
                          rows_per_group: int = 10,
                          columns: int = 1,
                          font_size: int = 8,
                          line_spacing: float = 1.35,
                          page_size=None,
                          landscape_mode: bool = False,
                          title_text: str = None,
                          footer_text: str = "",
                          show_specs: bool = True,
                          show_color_legend: bool = True) -> str:
        """
        تولید PDF نقشه کدبندی عددی (رج‌به‌رج) با گروه‌بندی، چندستونی و راهنمای رنگ.
        """
        from reportlab.lib.pagesizes import A4, landscape as rl_landscape

        if page_size is None:
            page_size = A4
        page_size = rl_landscape(page_size) if landscape_mode else portrait(page_size)

        rows_per_group = max(1, int(rows_per_group))
        columns = max(1, min(int(columns), 4))
        font_size = max(5, min(int(font_size), 16))

        font_name = ensure_persian_font()
        c = canvas.Canvas(file_path, pagesize=page_size)
        page_w, page_h = page_size

        margin = 36
        header_h = 46
        footer_h = 20
        col_gap = 14
        col_w = (page_w - 2 * margin - col_gap * (columns - 1)) / columns
        body_top = page_h - margin - header_h
        body_bottom = margin + footer_h
        line_h = font_size * line_spacing

        title = title_text or model.name
        h, w = model.matrix.shape
        page_no = 0

        def raj_line(r: int) -> str:
            """ساخت متن یک رج با فشرده‌سازی بازه‌های هم‌رنگ (RLE)."""
            row = model.matrix[r]
            parts = []
            run_start = 0
            for k in range(1, w + 1):
                if k == w or row[k] != row[run_start]:
                    cid = int(row[run_start])
                    if k - run_start == 1:
                        parts.append(f"({cid}: {run_start + 1})")
                    else:
                        parts.append(f"({cid}: {run_start + 1}-{k})")
                    run_start = k
            return f"* {r + 1}  " + " ".join(parts)

        def wrap(text: str, max_w: float) -> list:
            words = text.split(" ")
            lines, cur = [], ""
            for word in words:
                trial = word if not cur else cur + " " + word
                if c.stringWidth(trial, font_name, font_size) <= max_w:
                    cur = trial
                else:
                    if cur:
                        lines.append(cur)
                    cur = word
            if cur:
                lines.append(cur)
            return lines or [""]

        def new_page():
            nonlocal page_no
            page_no += 1
            c.setFont(font_name, 11)
            c.drawString(margin, page_h - margin, f"Coding Map: {title}")
            if show_specs:
                c.setFont(font_name, 8)
                c.drawString(
                    margin, page_h - margin - 13,
                    f"{model.width}x{model.height} knots | Rajshmar {model.rajshmar} | "
                    f"{model.total_knots:,} knots | {model.total_maghat:.2f} maghat"
                )
            c.setFont(font_name, 8)
            c.drawRightString(page_w - margin, page_h - margin, f"Page {page_no}")
            c.setStrokeColor(colors.HexColor("#999999"))
            c.setLineWidth(0.6)
            c.line(margin, page_h - margin - 20, page_w - margin, page_h - margin - 20)
            if footer_text:
                c.setFont(font_name, 7)
                c.setFillColor(colors.HexColor("#777777"))
                c.drawCentredString(page_w / 2.0, margin / 2.0, footer_text)
            c.setFillColor(colors.black)

        # ---------- راهنمای کد رنگ‌ها ----------
        if show_color_legend:
            new_page()
            y = body_top
            c.setFont(font_name, 9)
            c.drawString(margin, y, "Color Legend / راهنمای کد رنگ‌ها")
            y -= 16
            counts = model.get_color_knot_counts()
            for col in model.palette:
                if y < body_bottom:
                    c.showPage()
                    new_page()
                    y = body_top
                r, g, b = col["rgb"]
                c.setFillColorRGB(r / 255.0, g / 255.0, b / 255.0)
                c.rect(margin, y - 2, 16, 10, fill=1, stroke=1)
                c.setFillColor(colors.black)
                c.setFont(font_name, 8)
                c.drawString(margin + 22, y,
                             f"{col['id']}  -  {col.get('name', '')}  "
                             f"[{col.get('thread', '-')}]  "
                             f"RGB({r},{g},{b})  "
                             f"knots: {counts.get(col['id'], 0):,}")
                y -= 13
            c.showPage()

        # ---------- بدنه کدبندی ----------
        new_page()
        col_idx = 0
        x = margin
        y = body_top
        c.setFont(font_name, font_size)

        for r in range(h):
            if r > 0 and r % rows_per_group == 0:
                y -= line_h * 0.6
                c.setStrokeColor(colors.HexColor("#CCCCCC"))
                c.setLineWidth(0.4)
                c.line(x, y + line_h * 0.3, x + col_w, y + line_h * 0.3)
                y -= line_h * 0.3

            for ln in wrap(raj_line(r), col_w):
                if y < body_bottom:
                    col_idx += 1
                    if col_idx >= columns:
                        c.showPage()
                        new_page()
                        c.setFont(font_name, font_size)
                        col_idx = 0
                    x = margin + col_idx * (col_w + col_gap)
                    y = body_top
                c.setFillColor(colors.black)
                c.drawString(x, y, ln)
                y -= line_h

        c.save()
        return file_path

    @staticmethod
    def parse_reverse_coding(text: str, width: int, height: int,
                             max_color_id: int = 255) -> np.ndarray:
        """
        موتور کدبندی معکوس: تبدیل متن نقشه کدبندی به ماتریس گره‌ها.

        دو فرمت پشتیبانی می‌شود:
          الف) فرمت پرانتزی :  رج 1: (1: 1-50, 60) (2: 51-59)
          ب) فرمت ستاره/اسلش:  * 1 / 1 1-20 35 / 2 21-34

        خطا در صورت نامعتبر بودن ساختار: ValueError
        """
        if not text or not text.strip():
            raise ValueError("متن کدبندی خالی است.")

        width = int(width)
        height = int(height)
        matrix = np.zeros((height, width), dtype=np.uint8)

        raj_paren = re.compile(r'(?:رج|raj|row)\s*(\d+)\s*[:：]?(.*)', re.IGNORECASE)
        color_block = re.compile(r'\(\s*(\d+)\s*[:：]\s*([^\)]+)\)')
        raj_star = re.compile(r'^\*\s*(\d+)\s*(.*)$')

        filled_rows = 0
        errors = []

        def apply_span(raj: int, color_id: int, token: str):
            token = token.strip()
            if not token:
                return
            if '-' in token:
                a, _, b = token.partition('-')
                a, b = a.strip(), b.strip()
                if not (a.isdigit() and b.isdigit()):
                    errors.append(f"رج {raj}: بازه نامعتبر «{token}»")
                    return
                s_k, e_k = int(a), int(b)
                if s_k > e_k:
                    s_k, e_k = e_k, s_k
                s_k = max(1, s_k)
                e_k = min(width, e_k)
                if s_k <= e_k:
                    matrix[raj - 1, s_k - 1:e_k] = color_id
            elif token.isdigit():
                k = int(token)
                if 1 <= k <= width:
                    matrix[raj - 1, k - 1] = color_id
            else:
                errors.append(f"رج {raj}: توکن نامعتبر «{token}»")

        for raw_line in text.strip().splitlines():
            line = raw_line.strip()
            if not line or line.startswith('#') or set(line) <= set('-=_ '):
                continue

            current_raj = None
            body = None

            m_star = raj_star.match(line)
            if m_star:
                current_raj = int(m_star.group(1))
                body = m_star.group(2)
            else:
                m_paren = raj_paren.search(line)
                if m_paren:
                    current_raj = int(m_paren.group(1))
                    body = m_paren.group(2)

            if current_raj is None:
                continue
            if not (1 <= current_raj <= height):
                errors.append(f"شماره رج {current_raj} خارج از محدوده ۱ تا {height} است.")
                continue

            found_any = False

            # فرمت الف: بلوک‌های پرانتزی
            for color_str, knots_str in color_block.findall(body):
                cid = int(color_str)
                if cid > max_color_id:
                    errors.append(f"رج {current_raj}: کد رنگ {cid} بزرگ‌تر از {max_color_id} است.")
                    continue
                for tok in re.split(r'[,\s]+', knots_str):
                    apply_span(current_raj, cid, tok)
                found_any = True

            # فرمت ب: بخش‌های جداشده با اسلش
            if not found_any and '/' in body:
                for seg in body.split('/'):
                    seg = seg.strip()
                    if not seg:
                        continue
                    tokens = re.split(r'[,\s]+', seg)
                    if not tokens or not tokens[0].isdigit():
                        errors.append(f"رج {current_raj}: کد رنگ در بخش «{seg}» مشخص نیست.")
                        continue
                    cid = int(tokens[0])
                    if cid > max_color_id:
                        errors.append(f"رج {current_raj}: کد رنگ {cid} بزرگ‌تر از {max_color_id} است.")
                        continue
                    for tok in tokens[1:]:
                        apply_span(current_raj, cid, tok)
                    found_any = True

            if found_any:
                filled_rows += 1

        if filled_rows == 0:
            raise ValueError(
                "هیچ رج معتبری در متن پیدا نشد.\n"
                "ساختار درست:\n"
                "  * 1 / 1 1-50 / 2 51-100\n"
                "یا\n"
                "  رج 1: (1: 1-50) (2: 51-100)"
            )

        if errors:
            preview = "\n".join(errors[:8])
            more = f"\n... و {len(errors) - 8} مورد دیگر" if len(errors) > 8 else ""
            raise ValueError(f"{filled_rows} رج خوانده شد اما خطاهایی وجود دارد:\n{preview}{more}")

        return matrix

    # نام قدیمی برای سازگاری با کدهای قبلی
    parse_coding_text = parse_reverse_coding

    @staticmethod
    def export_png(model, file_path: str, scale: int = 4, draw_grid: bool = True) -> str:
        """خروجی عکس PNG از نقشه؛ بزرگ‌نمایی نزدیک‌ترین همسایه + خط‌کشی اختیاری ۵/۱۰ گره."""
        scale = max(1, min(int(scale), 20))
        rgb = model.get_rgb_image()
        h, w = rgb.shape[:2]
        big = cv2.resize(rgb, (w * scale, h * scale), interpolation=cv2.INTER_NEAREST)

        if draw_grid and scale >= 2:
            H, W = big.shape[:2]
            for gx in range(0, W + 1, 5 * scale):
                col = (90, 90, 90) if (gx // scale) % 10 == 0 else (180, 180, 180)
                x = min(gx, W - 1)
                cv2.line(big, (x, 0), (x, H - 1), col, 1)
            for gy in range(0, H + 1, 5 * scale):
                col = (90, 90, 90) if (gy // scale) % 10 == 0 else (180, 180, 180)
                y = min(gy, H - 1)
                cv2.line(big, (0, y), (W - 1, y), col, 1)

        bgr = cv2.cvtColor(big, cv2.COLOR_RGB2BGR)
        # استفاده از imencode برای پشتیبانی کامل از مسیرهای فارسی در ویندوز
        ok, buf = cv2.imencode(".png", bgr)
        if not ok:
            raise IOError(f"ذخیره فایل PNG ناموفق بود: {file_path}")
        with open(file_path, "wb") as f:
            f.write(buf.tobytes())
        return file_path
