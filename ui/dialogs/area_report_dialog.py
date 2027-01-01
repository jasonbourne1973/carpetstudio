# -*- coding: utf-8 -*-
"""
پنجره گزارش مساحت و مصرف نخ به تفکیک رنگ — فاز ۶
====================================================
"""
import os

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QPushButton,
    QDoubleSpinBox, QTableWidget, QTableWidgetItem, QHeaderView, QGroupBox,
    QFileDialog, QMessageBox, QCheckBox
)
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtCore import Qt, QUrl

from core.area_report import build_area_report, export_area_report_pdf


class AreaReportDialog(QDialog):

    def __init__(self, model, parent=None):
        super().__init__(parent)
        self.setWindowTitle("گزارش مساحت و مصرف نخ به تفکیک رنگ")
        self.setLayoutDirection(Qt.RightToLeft)
        self.resize(980, 700)
        self.model = model
        self.report = None
        self._build()
        self.refresh()

    def _build(self):
        v = QVBoxLayout(self)

        box = QGroupBox("پارامترهای محاسبه")
        g = QGridLayout(box)

        g.addWidget(QLabel("درصد پرت نخ:"), 0, 0)
        self.sp_waste = QDoubleSpinBox()
        self.sp_waste.setRange(0, 60)
        self.sp_waste.setValue(10)
        self.sp_waste.setSuffix(" ٪")
        self.sp_waste.valueChanged.connect(self.refresh)
        g.addWidget(self.sp_waste, 0, 1)

        g.addWidget(QLabel("ارتفاع پرز:"), 0, 2)
        self.sp_pile = QDoubleSpinBox()
        self.sp_pile.setRange(2, 40)
        self.sp_pile.setValue(12)
        self.sp_pile.setSuffix(" میلی‌متر")
        self.sp_pile.valueChanged.connect(self.refresh)
        g.addWidget(self.sp_pile, 0, 3)

        g.addWidget(QLabel("نمره متریک نخ:"), 1, 0)
        self.sp_count = QDoubleSpinBox()
        self.sp_count.setRange(1, 200)
        self.sp_count.setValue(20)
        self.sp_count.setToolTip("چند متر نخ در یک گرم — از تولیدکننده نخ بپرسید.")
        self.sp_count.valueChanged.connect(self.refresh)
        g.addWidget(self.sp_count, 1, 1)

        g.addWidget(QLabel("قیمت هر کیلو نخ:"), 1, 2)
        self.sp_price = QDoubleSpinBox()
        self.sp_price.setRange(0, 1_000_000_000)
        self.sp_price.setDecimals(0)
        self.sp_price.setSingleStep(100000)
        self.sp_price.setValue(0)
        self.sp_price.setSuffix(" تومان")
        self.sp_price.setToolTip("اگر صفر بماند، ستون هزینه نمایش داده نمی‌شود.")
        self.sp_price.valueChanged.connect(self.refresh)
        g.addWidget(self.sp_price, 1, 3)
        v.addWidget(box)

        self.lbl_sum = QLabel("")
        self.lbl_sum.setWordWrap(True)
        self.lbl_sum.setStyleSheet(
            "background:#161b22; color:#c9d1d9; padding:10px; "
            "border-radius:6px; font-size:13px;")
        v.addWidget(self.lbl_sum)

        self.tbl = QTableWidget(0, 10)
        self.tbl.setHorizontalHeaderLabels([
            "#", "رنگ", "نام", "جنس نخ", "تعداد گره", "درصد",
            "مساحت (م.م)", "مقاط", "طول نخ (متر)", "وزن (کیلو)"])
        self.tbl.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tbl.setAlternatingRowColors(True)
        v.addWidget(self.tbl, 1)

        row = QHBoxLayout()
        b_pdf = QPushButton("📄 خروجی PDF")
        b_pdf.setObjectName("PrimaryButton")
        b_pdf.clicked.connect(self.export_pdf)
        row.addWidget(b_pdf)

        b_xls = QPushButton("📊 خروجی اکسل")
        b_xls.clicked.connect(self.export_excel)
        row.addWidget(b_xls)

        b_c = QPushButton("بستن")
        b_c.clicked.connect(self.accept)
        row.addWidget(b_c)
        v.addLayout(row)

    # =================================================================
    def refresh(self):
        try:
            self.report = build_area_report(
                self.model,
                waste_percent=self.sp_waste.value(),
                pile_height_mm=self.sp_pile.value(),
                yarn_count_metric=self.sp_count.value(),
                price_per_kg=self.sp_price.value())
        except Exception as e:
            self.lbl_sum.setText(f"<span style='color:#f85149'>خطا: {e}</span>")
            self.tbl.setRowCount(0)
            return

        rows = self.report["rows"]
        tot = self.report["totals"]
        show_cost = self.sp_price.value() > 0

        self.tbl.setColumnCount(11 if show_cost else 10)
        heads = ["#", "رنگ", "نام", "جنس نخ", "تعداد گره", "درصد",
                 "مساحت (م.م)", "مقاط", "طول نخ (متر)", "وزن (کیلو)"]
        if show_cost:
            heads.append("هزینه (تومان)")
        self.tbl.setHorizontalHeaderLabels(heads)

        self.tbl.setRowCount(len(rows))
        for r, d in enumerate(rows):
            vals = [str(r + 1), "", d["name"], d["thread"],
                    f"{d['knots']:,}", f"{d['percent']:.1f}٪",
                    f"{d['area_m2']:.3f}", f"{d['maghat']:.2f}",
                    f"{d['length_m']:,.1f}", f"{d['weight_kg']:.3f}"]
            if show_cost:
                vals.append(f"{d['cost']:,.0f}")
            for c, val in enumerate(vals):
                if c == 1:
                    it = QTableWidgetItem("")
                    it.setBackground(QColor(*d["rgb"]))
                else:
                    it = QTableWidgetItem(val)
                self.tbl.setItem(r, c, it)

        cost_txt = (f" &nbsp;|&nbsp; <b>هزینه کل نخ:</b> {tot['cost']:,.0f} تومان"
                    if show_cost else "")
        self.lbl_sum.setText(
            f"<div dir='rtl'>"
            f"<b>{self.model.name}</b> — {self.model.width}×{self.model.height} گره<br>"
            f"<b>مساحت فرش:</b> {tot['area_m2']:.2f} متر مربع &nbsp;|&nbsp; "
            f"<b>کل گره:</b> {tot['knots']:,} &nbsp;|&nbsp; "
            f"<b>مقاط:</b> {tot['maghat']:.2f}<br>"
            f"<b>رنگ‌های به‌کاررفته:</b> {tot['colors_used']} از "
            f"{tot['colors_total']} &nbsp;|&nbsp; "
            f"<b>طول کل نخ:</b> {tot['length_m']:,.0f} متر &nbsp;|&nbsp; "
            f"<b>وزن کل:</b> {tot['weight_kg']:.2f} کیلوگرم{cost_txt}</div>")

    # =================================================================
    def export_pdf(self):
        if not self.report:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "ذخیره گزارش مساحت",
            f"گزارش-مساحت-{self.model.name}.pdf", "PDF (*.pdf)")
        if not path:
            return
        try:
            export_area_report_pdf(self.report, path)
        except Exception as e:
            QMessageBox.critical(self, "خطا", f"ساخت PDF ناموفق بود:\n{e}")
            return
        if QMessageBox.question(
                self, "انجام شد",
                f"گزارش ذخیره شد:\n{path}\n\nالان باز شود؟",
                QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def export_excel(self):
        if not self.report:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "ذخیره گزارش مساحت",
            f"گزارش-مساحت-{self.model.name}.xlsx", "Excel (*.xlsx)")
        if not path:
            return
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font, PatternFill, Alignment
            wb = Workbook()
            ws = wb.active
            ws.title = "گزارش مساحت"
            ws.sheet_view.rightToLeft = True

            show_cost = self.sp_price.value() > 0
            heads = ["#", "رنگ", "نام", "جنس نخ", "تعداد گره", "درصد",
                     "مساحت (متر مربع)", "مقاط", "طول نخ (متر)", "وزن (کیلوگرم)"]
            if show_cost:
                heads.append("هزینه (تومان)")
            ws.append(heads)
            for c in range(1, len(heads) + 1):
                cell = ws.cell(row=1, column=c)
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="1F3B57")
                cell.alignment = Alignment(horizontal="center")

            for i, d in enumerate(self.report["rows"], 1):
                vals = [i, "", d["name"], d["thread"], d["knots"],
                        round(d["percent"], 2), round(d["area_m2"], 4),
                        round(d["maghat"], 3), round(d["length_m"], 2),
                        round(d["weight_kg"], 4)]
                if show_cost:
                    vals.append(round(d["cost"]))
                ws.append(vals)
                hexc = "%02X%02X%02X" % tuple(d["rgb"])
                ws.cell(row=i + 1, column=2).fill = PatternFill(
                    "solid", fgColor=hexc)

            tot = self.report["totals"]
            ws.append([])
            ws.append(["جمع کل", "", "", "", tot["knots"], 100,
                       round(tot["area_m2"], 3), round(tot["maghat"], 2),
                       round(tot["length_m"], 1), round(tot["weight_kg"], 2)]
                      + ([round(tot["cost"])] if show_cost else []))
            last = ws.max_row
            for c in range(1, len(heads) + 1):
                ws.cell(row=last, column=c).font = Font(bold=True)

            widths = [6, 10, 26, 14, 14, 10, 18, 10, 16, 16, 18]
            for i, w in enumerate(widths[:len(heads)], 1):
                ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = w
            wb.save(path)
        except Exception as e:
            QMessageBox.critical(self, "خطا", f"ساخت اکسل ناموفق بود:\n{e}")
            return
        if QMessageBox.question(
                self, "انجام شد", f"فایل ذخیره شد:\n{path}\n\nالان باز شود؟",
                QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))
