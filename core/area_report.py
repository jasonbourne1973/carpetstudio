# -*- coding: utf-8 -*-
"""
گزارش مساحت و مصرف نخ به تفکیک رنگ — فاز ۶
==============================================
خواسته مدیر پروژه (اولویت نارنجی): «گزارش مساحت» و «طول نخ به تفکیک
جنس نخ».

این ماژول برای هر رنگ محاسبه می‌کند:
    * تعداد گره و درصد از کل نقشه
    * مساحت واقعی روی فرش (سانتی‌متر مربع و متر مربع)
    * تعداد مقاط
    * طول نخ مصرفی (متر) بر اساس جنس نخ همان رنگ
    * وزن تقریبی (گرم و کیلوگرم)
    * سهم هزینه (اگر قیمت هر کیلو داده شود)

خروجی هم به‌صورت دیکشنری (برای نمایش در جدول) و هم PDF فارسی.
"""
import os
from datetime import datetime

import numpy as np

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas as rl_canvas

from core.export_engine import ensure_persian_font, THREAD_KNOT_LENGTH_MM


def build_area_report(model) -> dict:
    """Build a design-only report: area, knot counts and color distribution."""
    counts = model.get_color_knot_counts()
    total_knots = int(model.total_knots)
    if total_knots <= 0:
        raise ValueError("نقشه خالی است.")

    total_area_cm2 = float(model.width_cm) * float(model.height_cm)
    area_per_knot_cm2 = total_area_cm2 / total_knots
    rows = []
    for color in model.palette:
        color_id = int(color["id"])
        knots = int(counts.get(color_id, 0))
        if knots <= 0:
            continue
        area_cm2 = knots * area_per_knot_cm2
        rgb = tuple(int(v) for v in color["rgb"])
        rows.append({
            "id": color_id,
            "name": str(color.get("name", f"رنگ {color_id}")),
            "rgb": rgb,
            "knots": knots,
            "percent": knots / total_knots * 100.0,
            "area_m2": area_cm2 / 10000.0,
            "maghat": knots / max(1, model.knot_per_maghat),
        })

    rows.sort(key=lambda row: row["knots"], reverse=True)
    totals = {
        "colors_used": len(rows),
        "colors_total": len(model.palette),
        "knots": total_knots,
        "area_m2": total_area_cm2 / 10000.0,
        "maghat": float(model.total_maghat),
    }
    meta = {
        "name": model.name,
        "width": int(model.width),
        "height": int(model.height),
        "width_cm": float(model.width_cm),
        "height_cm": float(model.height_cm),
        "rajshmar": int(model.rajshmar),
        "date": datetime.now().strftime("%Y/%m/%d  %H:%M"),
    }
    return {"rows": rows, "totals": totals, "meta": meta}


def export_area_report_pdf(report: dict, file_path: str) -> str:
    """Export a compact PDF report containing design geometry and color counts."""
    font = ensure_persian_font()
    page = landscape(A4)
    c = rl_canvas.Canvas(file_path, pagesize=page)
    page_w, page_h = page
    rows, totals, meta = report["rows"], report["totals"], report["meta"]
    margin = 16 * mm
    headers = ["#", "Color", "Name", "Knots", "%", "Area m2", "Maghat"]
    widths = [18, 30, 150, 75, 55, 75, 65]
    scale = (page_w - 2 * margin) / float(sum(widths))
    widths = [w * scale for w in widths]

    c.setFillColor(colors.HexColor("#1F3B57"))
    c.rect(0, page_h - 27 * mm, page_w, 27 * mm, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont(font, 14)
    c.drawRightString(page_w - margin, page_h - 12 * mm,
                      f"Design Area & Color Report — {meta['name']}")
    c.setFont(font, 8)
    c.drawRightString(page_w - margin, page_h - 20 * mm,
                      f"{meta['width']}x{meta['height']} knots | Raj {meta['rajshmar']} | "
                      f"{meta['width_cm']:.1f}x{meta['height_cm']:.1f} cm | "
                      f"{totals['area_m2']:.3f} m2 | {meta['date']}")

    y = page_h - 35 * mm
    c.setFillColor(colors.HexColor("#E8EDF2"))
    c.rect(margin, y - 7 * mm, page_w - 2 * margin, 7 * mm, fill=1, stroke=0)
    c.setFillColor(colors.HexColor("#1F3B57"))
    c.setFont(font, 8)
    x = margin
    for header, width in zip(headers, widths):
        c.drawString(x + 2, y - 5 * mm, header)
        x += width
    y -= 7 * mm

    for index, row in enumerate(rows, 1):
        if y < margin + 18 * mm:
            c.showPage()
            y = page_h - 25 * mm
        if index % 2 == 0:
            c.setFillColor(colors.HexColor("#F7F9FB"))
            c.rect(margin, y - 6 * mm, page_w - 2 * margin, 6 * mm,
                   fill=1, stroke=0)
        values = [str(index), "", row["name"], f"{row['knots']:,}",
                  f"{row['percent']:.2f}", f"{row['area_m2']:.4f}",
                  f"{row['maghat']:.2f}"]
        x = margin
        for col_index, (value, width) in enumerate(zip(values, widths)):
            if col_index == 1:
                c.setFillColorRGB(*(channel / 255.0 for channel in row["rgb"]))
                c.rect(x + 3, y - 5 * mm, width - 8, 4 * mm, fill=1, stroke=1)
            else:
                c.setFillColor(colors.HexColor("#222222"))
                c.setFont(font, 8)
                c.drawString(x + 2, y - 4.5 * mm, value)
            x += width
        y -= 6 * mm

    y -= 3 * mm
    c.setFillColor(colors.HexColor("#1F3B57"))
    c.rect(margin, y - 8 * mm, page_w - 2 * margin, 8 * mm, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont(font, 9)
    c.drawString(margin + 4, y - 5.5 * mm,
                 f"TOTAL: {totals['colors_used']} colors | {totals['knots']:,} knots | "
                 f"{totals['area_m2']:.3f} m2 | {totals['maghat']:.2f} maghat")
    c.save()
    return file_path
