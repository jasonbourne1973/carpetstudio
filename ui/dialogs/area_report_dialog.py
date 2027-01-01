# -*- coding: utf-8 -*-
"""Design area and color-distribution report dialog."""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QAbstractItemView,
    QTableWidget, QTableWidgetItem, QHeaderView, QFileDialog, QMessageBox
)
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtCore import Qt, QUrl

from core.area_report import build_area_report, export_area_report_pdf


class AreaReportDialog(QDialog):
    def __init__(self, model, parent=None):
        super().__init__(parent)
        self.setWindowTitle("گزارش مساحت و آمار رنگ نقشه")
        self.setLayoutDirection(Qt.RightToLeft)
        self.resize(850, 620)
        self.model = model
        self.report = None
        self._build()
        self.refresh()

    def _build(self):
        layout = QVBoxLayout(self)

        self.lbl_sum = QLabel("")
        self.lbl_sum.setWordWrap(True)
        self.lbl_sum.setStyleSheet(
            "background:#161b22; color:#c9d1d9; padding:10px; "
            "border-radius:6px; font-size:13px;")
        layout.addWidget(self.lbl_sum)

        self.tbl = QTableWidget(0, 7)
        self.tbl.setHorizontalHeaderLabels([
            "#", "رنگ", "نام رنگ", "تعداد گره", "درصد", "مساحت (متر مربع)", "مقاط"
        ])
        self.tbl.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tbl.setAlternatingRowColors(True)
        self.tbl.setEditTriggers(QAbstractItemView.NoEditTriggers)
        layout.addWidget(self.tbl, 1)

        buttons = QHBoxLayout()
        btn_pdf = QPushButton("📄 خروجی PDF")
        btn_pdf.setObjectName("PrimaryButton")
        btn_pdf.clicked.connect(self.export_pdf)
        buttons.addWidget(btn_pdf)

        btn_excel = QPushButton("📊 خروجی اکسل")
        btn_excel.clicked.connect(self.export_excel)
        buttons.addWidget(btn_excel)

        btn_close = QPushButton("بستن")
        btn_close.clicked.connect(self.accept)
        buttons.addWidget(btn_close)
        layout.addLayout(buttons)

    def refresh(self):
        try:
            self.report = build_area_report(self.model)
        except Exception as exc:
            self.report = None
            self.lbl_sum.setText(f"<span style='color:#f85149'>خطا: {exc}</span>")
            self.tbl.setRowCount(0)
            return

        rows = self.report["rows"]
        totals = self.report["totals"]
        self.tbl.setRowCount(len(rows))
        for row_index, data in enumerate(rows):
            values = [
                str(row_index + 1), "", data["name"], f"{data['knots']:,}",
                f"{data['percent']:.2f}٪", f"{data['area_m2']:.4f}",
                f"{data['maghat']:.2f}",
            ]
            for col_index, value in enumerate(values):
                if col_index == 1:
                    item = QTableWidgetItem("")
                    item.setBackground(QColor(*data["rgb"]))
                else:
                    item = QTableWidgetItem(value)
                self.tbl.setItem(row_index, col_index, item)

        self.lbl_sum.setText(
            f"<div dir='rtl'><b>{self.model.name}</b> — "
            f"{self.model.width}×{self.model.height} گره<br>"
            f"<b>ابعاد واقعی:</b> {self.model.width_cm:.1f} × "
            f"{self.model.height_cm:.1f} سانتی‌متر &nbsp;|&nbsp; "
            f"<b>مساحت:</b> {totals['area_m2']:.3f} متر مربع<br>"
            f"<b>کل گره:</b> {totals['knots']:,} &nbsp;|&nbsp; "
            f"<b>مقاط:</b> {totals['maghat']:.2f} &nbsp;|&nbsp; "
            f"<b>رنگ‌های استفاده‌شده:</b> {totals['colors_used']} از "
            f"{totals['colors_total']}</div>"
        )

    def export_pdf(self):
        if not self.report:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "ذخیره گزارش مساحت",
            f"گزارش-مساحت-{self.model.name}.pdf", "PDF (*.pdf)")
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"
        try:
            export_area_report_pdf(self.report, path)
        except Exception as exc:
            QMessageBox.critical(self, "خطا", f"ساخت PDF ناموفق بود:\n{exc}")
            return
        if QMessageBox.question(
            self, "انجام شد", f"گزارش ذخیره شد:\n{path}\n\nالان باز شود؟",
            QMessageBox.Yes | QMessageBox.No
        ) == QMessageBox.Yes:
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def export_excel(self):
        if not self.report:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "ذخیره گزارش مساحت",
            f"گزارش-مساحت-{self.model.name}.xlsx", "Excel (*.xlsx)")
        if not path:
            return
        if not path.lower().endswith(".xlsx"):
            path += ".xlsx"
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font, PatternFill, Alignment
            workbook = Workbook()
            sheet = workbook.active
            sheet.title = "گزارش مساحت"
            sheet.sheet_view.rightToLeft = True
            headers = ["ردیف", "نمونه رنگ", "نام رنگ", "تعداد گره",
                       "درصد نقشه", "مساحت (متر مربع)", "مقاط"]
            sheet.append(headers)
            for cell in sheet[1]:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="1F3B57")
                cell.alignment = Alignment(horizontal="center")
            for index, data in enumerate(self.report["rows"], 1):
                sheet.append([
                    index, "", data["name"], data["knots"],
                    round(data["percent"], 2), round(data["area_m2"], 5),
                    round(data["maghat"], 3)
                ])
                rgb_hex = "%02X%02X%02X" % tuple(data["rgb"])
                sheet.cell(row=index + 1, column=2).fill = PatternFill(
                    "solid", fgColor=rgb_hex)
            totals = self.report["totals"]
            sheet.append([])
            sheet.append(["جمع کل", "", "", totals["knots"], 100,
                          round(totals["area_m2"], 5), round(totals["maghat"], 3)])
            workbook.save(path)
        except Exception as exc:
            QMessageBox.critical(self, "خطا", f"ساخت فایل اکسل ناموفق بود:\n{exc}")
            return
        QMessageBox.information(self, "انجام شد", f"گزارش ذخیره شد:\n{path}")
