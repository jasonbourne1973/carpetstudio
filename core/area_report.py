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


def build_area_report(model, waste_percent: float = 10.0,
                      pile_height_mm: float = 12.0,
                      yarn_count_metric: float = 20.0,
                      price_per_kg: float = 0.0) -> dict:
    """محاسبه گزارش کامل مساحت و مصرف به تفکیک رنگ.

    خروجی:
        {
          "rows": [ {...} برای هر رنگ ... ],
          "totals": {...},
          "meta": {...}
        }
    """
    counts = model.get_color_knot_counts()
    total_knots = int(model.total_knots)
    if total_knots <= 0:
        raise ValueError("نقشه خالی است.")

    # مساحت هر گره بر حسب سانتی‌متر مربع
    area_total_cm2 = float(model.width_cm) * float(model.height_cm)
    area_per_knot_cm2 = area_total_cm2 / total_knots

    generic_len_mm = (pile_height_mm * 2.0) + 14.0
    waste_factor = 1.0 + (waste_percent / 100.0)

    rows = []
    sum_knots = 0
    sum_len_m = 0.0
    sum_weight_g = 0.0

    for col in model.palette:
        cid = int(col["id"])
        k = int(counts.get(cid, 0))
        if k == 0:
            continue
        sum_knots += k

        thread = str(col.get("thread", "معمولی"))
        knot_len_mm = float(THREAD_KNOT_LENGTH_MM.get(thread, generic_len_mm)) \
            if isinstance(THREAD_KNOT_LENGTH_MM, dict) else generic_len_mm

        length_m = (k * knot_len_mm / 1000.0) * waste_factor
        # نمره متریک Nm: چند متر نخ در یک گرم
        weight_g = (length_m / max(0.1, yarn_count_metric)) * 1000.0 / 1000.0 \
            if yarn_count_metric else 0.0
        weight_g = length_m / max(0.001, yarn_count_metric)

        area_cm2 = k * area_per_knot_cm2
        pct = k / total_knots * 100.0

        rows.append({
            "id": cid,
            "name": str(col.get("name", f"رنگ {cid}")),
            "rgb": tuple(int(v) for v in col["rgb"]),
            "thread": thread,
            "knots": k,
            "percent": pct,
            "area_cm2": area_cm2,
            "area_m2": area_cm2 / 10000.0,
            "maghat": k / max(1, model.knot_per_maghat),
            "knot_len_mm": knot_len_mm,
            "length_m": length_m,
            "weight_g": weight_g,
            "weight_kg": weight_g / 1000.0,
            "cost": (weight_g / 1000.0) * price_per_kg if price_per_kg else 0.0,
        })
        sum_len_m += length_m
        sum_weight_g += weight_g

    rows.sort(key=lambda r: r["knots"], reverse=True)

    totals = {
        "colors_used": len(rows),
        "colors_total": len(model.palette),
        "knots": sum_knots,
        "area_m2": area_total_cm2 / 10000.0,
        "maghat": float(model.total_maghat),
        "length_m": sum_len_m,
        "weight_kg": sum_weight_g / 1000.0,
        "cost": (sum_weight_g / 1000.0) * price_per_kg if price_per_kg else 0.0,
    }
    meta = {
        "name": model.name,
        "width": int(model.width),
        "height": int(model.height),
        "width_cm": float(model.width_cm),
        "height_cm": float(model.height_cm),
        "rajshmar": int(model.rajshmar),
        "waste_percent": waste_percent,
        "pile_height_mm": pile_height_mm,
        "yarn_count_metric": yarn_count_metric,
        "price_per_kg": price_per_kg,
        "date": datetime.now().strftime("%Y/%m/%d  %H:%M"),
    }
    return {"rows": rows, "totals": totals, "meta": meta}


# ===========================================================================
def export_area_report_pdf(report: dict, file_path: str) -> str:
    """تولید PDF افقی A4 از گزارش مساحت."""
    font = ensure_persian_font()
    page = landscape(A4)
    c = rl_canvas.Canvas(file_path, pagesize=page)
    W, H = page

    rows = report["rows"]
    tot = report["totals"]
    meta = report["meta"]

    margin = 14 * mm
    show_cost = meta.get("price_per_kg", 0) > 0

    headers = ["#", "Color", "Name", "Thread", "Knots", "%",
               "Area m2", "Maghat", "Yarn m", "Weight kg"]
    widths = [16, 26, 120, 60, 60, 40, 55, 50, 58, 62]
    if show_cost:
        headers.append("Cost")
        widths.append(70)

    scale = (W - 2 * margin) / float(sum(widths))
    widths = [w * scale for w in widths]

    def header_block(page_no):
        c.setFillColor(colors.HexColor("#1F3B57"))
        c.rect(0, H - 24 * mm, W, 24 * mm, fill=1, stroke=0)
        c.setFillColor(colors.white)
        c.setFont(font, 14)
        c.drawRightString(W - margin, H - 12 * mm,
                          f"Area & Yarn Report — {meta['name']}")
        c.setFont(font, 8)
        c.drawRightString(
            W - margin, H - 19 * mm,
            f"{meta['width']}x{meta['height']} knots | Raj {meta['rajshmar']} | "
            f"{meta['width_cm']:.0f}x{meta['height_cm']:.0f} cm | "
            f"{tot['area_m2']:.2f} m2 | {meta['date']}")
        c.setFillColor(colors.HexColor("#888888"))
        c.setFont(font, 7)
        c.drawString(margin, H - 19 * mm, f"Page {page_no}")

    def table_head(y):
        c.setFillColor(colors.HexColor("#E8EDF2"))
        c.rect(margin, y - 6 * mm, W - 2 * margin, 6 * mm, fill=1, stroke=0)
        c.setFillColor(colors.HexColor("#1F3B57"))
        c.setFont(font, 7.5)
        x = margin
        for h, w in zip(headers, widths):
            c.drawString(x + 2, y - 4.3 * mm, h)
            x += w
        return y - 6 * mm

    page_no = 1
    header_block(page_no)
    y = table_head(H - 28 * mm)

    c.setFont(font, 7.5)
    for i, r in enumerate(rows, 1):
        if y < margin + 22 * mm:
            c.showPage()
            page_no += 1
            header_block(page_no)
            y = table_head(H - 28 * mm)
            c.setFont(font, 7.5)

        if i % 2 == 0:
            c.setFillColor(colors.HexColor("#F7F9FB"))
            c.rect(margin, y - 5.4 * mm, W - 2 * margin, 5.4 * mm,
                   fill=1, stroke=0)

        vals = [
            str(i), "", r["name"], r["thread"], f"{r['knots']:,}",
            f"{r['percent']:.1f}", f"{r['area_m2']:.3f}",
            f"{r['maghat']:.2f}", f"{r['length_m']:.1f}",
            f"{r['weight_kg']:.3f}",
        ]
        if show_cost:
            vals.append(f"{r['cost']:,.0f}")

        x = margin
        for j, (v, w) in enumerate(zip(vals, widths)):
            if j == 1:
                c.setFillColorRGB(*[v2 / 255.0 for v2 in r["rgb"]])
                c.rect(x + 3, y - 4.6 * mm, w - 8, 3.6 * mm, fill=1, stroke=1)
            else:
                c.setFillColor(colors.HexColor("#222222"))
                c.drawString(x + 2, y - 4.1 * mm, v)
            x += w
        y -= 5.4 * mm

    # ---- جمع کل ----
    y -= 2 * mm
    c.setFillColor(colors.HexColor("#1F3B57"))
    c.rect(margin, y - 7 * mm, W - 2 * margin, 7 * mm, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont(font, 8.5)
    txt = (f"TOTAL:  {tot['colors_used']} colors  |  {tot['knots']:,} knots  |  "
           f"{tot['area_m2']:.2f} m2  |  {tot['maghat']:.2f} maghat  |  "
           f"{tot['length_m']:,.0f} m yarn  |  {tot['weight_kg']:.2f} kg")
    if show_cost:
        txt += f"  |  Cost {tot['cost']:,.0f}"
    c.drawString(margin + 3, y - 5 * mm, txt)

    c.save()
    return file_path
