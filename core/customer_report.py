# -*- coding: utf-8 -*-
"""
گزارش مختصر مشتری (Customer Report) — فاز ۱
یک برگه PDF یک‌صفحه‌ای و تمیز برای ارائه به مشتری یا سفارش‌دهنده فرش.
"""
import os
import tempfile

import numpy as np
import cv2

from reportlab.lib.pagesizes import A4, portrait
from reportlab.lib import colors
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.lib.utils import ImageReader

from core.export_engine import ensure_persian_font


def build_summary(model, extra: dict = None) -> dict:
    """جمع‌آوری مشخصات کلی طرح برای نمایش در گزارش."""
    extra = extra or {}
    counts = model.get_color_knot_counts()
    used_colors = sum(1 for p in model.palette if counts.get(p["id"], 0) > 0)

    area_m2 = (model.width_cm / 100.0) * (model.height_cm / 100.0)

    threads = {}
    for p in model.palette:
        n = counts.get(p["id"], 0)
        if n > 0:
            t = str(p.get("thread", "معمولی"))
            threads[t] = threads.get(t, 0) + n

    return {
        "name": model.name,
        "latin_name": getattr(model, "latin_name", ""),
        "width_knots": model.width,
        "height_knots": model.height,
        "rajshmar": model.rajshmar,
        "width_cm": model.width_cm,
        "height_cm": model.height_cm,
        "area_m2": round(area_m2, 3),
        "total_knots": model.total_knots,
        "total_maghat": model.total_maghat,
        "palette_size": len(model.palette),
        "used_colors": used_colors,
        "threads": threads,
        "customer_name": str(extra.get("customer_name", "")),
        "order_code": str(extra.get("order_code", "")),
        "designer": str(extra.get("designer", "")),
        "workshop": str(extra.get("workshop", "")),
        "notes": str(extra.get("notes", "")),
    }


def _render_thumbnail(model, max_side: int = 900) -> str:
    """ساخت یک تصویر موقت PNG از نقشه برای درج در PDF."""
    rgb = model.get_rgb_image()
    h, w = rgb.shape[:2]
    scale = max(1, int(max_side / max(w, h))) if max(w, h) < max_side else 1
    if scale > 1:
        rgb = cv2.resize(rgb, (w * scale, h * scale), interpolation=cv2.INTER_NEAREST)
    elif max(w, h) > max_side:
        ratio = max_side / float(max(w, h))
        rgb = cv2.resize(rgb, (max(1, int(w * ratio)), max(1, int(h * ratio))),
                         interpolation=cv2.INTER_AREA)

    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    fd, path = tempfile.mkstemp(suffix=".png", prefix="cstudio_thumb_")
    os.close(fd)
    ok, buf = cv2.imencode(".png", bgr)
    if not ok:
        raise IOError("ساخت تصویر پیش‌نمایش ناموفق بود.")
    with open(path, "wb") as f:
        f.write(buf.tobytes())
    return path


def export_customer_pdf(model, file_path: str, extra: dict = None,
                        show_palette_strip: bool = True,
                        footer_text: str = "") -> str:
    """تولید برگه PDF یک‌صفحه‌ای گزارش مشتری."""
    data = build_summary(model, extra)
    font_name = ensure_persian_font()

    page_size = portrait(A4)
    page_w, page_h = page_size
    c = rl_canvas.Canvas(file_path, pagesize=page_size)

    margin = 42
    y = page_h - margin

    # ---------------- سربرگ ----------------
    c.setFillColor(colors.HexColor("#1E3D59"))
    c.rect(0, page_h - 68, page_w, 68, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont(font_name, 17)
    c.drawString(margin, page_h - 34, "CarpetStudio")
    c.setFont(font_name, 9)
    c.drawString(margin, page_h - 52, "Carpet Design Specification Sheet")
    c.setFont(font_name, 11)
    c.drawRightString(page_w - margin, page_h - 38,
                      data["latin_name"] or data["name"])

    y = page_h - 68 - 26
    c.setFillColor(colors.black)

    # ---------------- تصویر نقشه ----------------
    thumb_path = None
    try:
        thumb_path = _render_thumbnail(model)
        img = ImageReader(thumb_path)
        iw, ih = img.getSize()

        box_w = page_w - 2 * margin
        box_h = 300
        ratio = min(box_w / iw, box_h / ih)
        dw, dh = iw * ratio, ih * ratio
        ix = margin + (box_w - dw) / 2.0
        iy = y - dh

        c.setStrokeColor(colors.HexColor("#BBBBBB"))
        c.setLineWidth(1)
        c.rect(ix - 3, iy - 3, dw + 6, dh + 6, fill=0, stroke=1)
        c.drawImage(img, ix, iy, width=dw, height=dh)
        y = iy - 24
    except Exception:
        y -= 12
    finally:
        if thumb_path and os.path.isfile(thumb_path):
            try:
                os.remove(thumb_path)
            except OSError:
                pass

    # ---------------- جدول مشخصات ----------------
    rows = [
        ("Design Name / نام طرح", data["name"]),
        ("Size in knots / ابعاد به گره",
         f"{data['width_knots']} x {data['height_knots']}"),
        ("Rajshmar / رجشمار", f"{data['rajshmar']}"),
        ("Physical size / ابعاد فیزیکی",
         f"{data['width_cm']:.1f} x {data['height_cm']:.1f} cm"),
        ("Area / مساحت", f"{data['area_m2']:.3f} m2"),
        ("Total knots / تعداد کل گره", f"{data['total_knots']:,}"),
        ("Maghat / مقاط", f"{data['total_maghat']:.2f}"),
        ("Colors used / تعداد رنگ به‌کاررفته",
         f"{data['used_colors']}  (palette: {data['palette_size']})"),
    ]
    if data["threads"]:
        thread_txt = " , ".join(
            f"{k}: {v:,}" for k, v in sorted(data["threads"].items(),
                                             key=lambda t: -t[1])
        )
        rows.append(("Thread types / جنس نخ", thread_txt))

    for key in ("customer_name", "order_code", "designer", "workshop"):
        label = {
            "customer_name": "Customer / مشتری",
            "order_code": "Order code / کد سفارش",
            "designer": "Designer / طراح",
            "workshop": "Workshop / کارگاه",
        }[key]
        if data[key]:
            rows.append((label, data[key]))

    row_h = 19
    label_w = 205
    c.setFont(font_name, 9)
    for i, (label, value) in enumerate(rows):
        if y < margin + 90:
            break
        if i % 2 == 0:
            c.setFillColor(colors.HexColor("#F2F4F7"))
            c.rect(margin, y - 5, page_w - 2 * margin, row_h, fill=1, stroke=0)
        c.setFillColor(colors.HexColor("#444444"))
        c.drawString(margin + 6, y, label)
        c.setFillColor(colors.black)
        c.drawString(margin + label_w, y, str(value))
        y -= row_h

    # ---------------- نوار رنگ‌ها ----------------
    if show_palette_strip and y > margin + 74:
        y -= 16
        c.setFillColor(colors.HexColor("#444444"))
        c.setFont(font_name, 9)
        c.drawString(margin, y, "Color palette / کارت رنگ طرح")
        y -= 16

        counts = model.get_color_knot_counts()
        used = [p for p in model.palette if counts.get(p["id"], 0) > 0]
        if used:
            avail_w = page_w - 2 * margin
            sw = min(26.0, avail_w / max(1, len(used)))
            x = margin
            for p in used:
                r, g, b = p["rgb"]
                c.setFillColorRGB(r / 255.0, g / 255.0, b / 255.0)
                c.setStrokeColor(colors.HexColor("#999999"))
                c.setLineWidth(0.4)
                c.rect(x, y - 20, sw, 20, fill=1, stroke=1)
                if sw >= 13:
                    c.setFillColor(colors.HexColor("#333333"))
                    c.setFont(font_name, 5.5)
                    c.drawCentredString(x + sw / 2.0, y - 28, str(p["id"]))
                x += sw
            y -= 34

    # ---------------- یادداشت ----------------
    if data["notes"] and y > margin + 40:
        c.setFillColor(colors.HexColor("#444444"))
        c.setFont(font_name, 9)
        c.drawString(margin, y, "Notes / توضیحات:")
        y -= 14
        c.setFillColor(colors.black)
        c.setFont(font_name, 8.5)
        for line in _wrap_text(c, data["notes"], font_name, 8.5,
                               page_w - 2 * margin):
            if y < margin + 24:
                break
            c.drawString(margin, y, line)
            y -= 12

    # ---------------- پابرگ ----------------
    c.setStrokeColor(colors.HexColor("#CCCCCC"))
    c.setLineWidth(0.7)
    c.line(margin, margin + 16, page_w - margin, margin + 16)
    c.setFillColor(colors.HexColor("#777777"))
    c.setFont(font_name, 7.5)
    c.drawString(margin, margin + 5,
                 footer_text or "Generated by CarpetStudio")
    c.drawRightString(page_w - margin, margin + 5, data["latin_name"] or "")

    c.showPage()
    c.save()
    return file_path


def _wrap_text(c, text: str, font_name: str, font_size: float,
               max_w: float) -> list:
    """شکستن متن طولانی به چند خط متناسب با عرض صفحه."""
    words = str(text).split()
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
    return lines[:6]