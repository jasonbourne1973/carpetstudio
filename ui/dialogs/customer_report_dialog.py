# -*- coding: utf-8 -*-
"""
دیالوگ گزارش مختصر مشتری (Customer Report Dialog) — فاز ۱
"""
import os

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QLineEdit,
    QTextEdit, QPushButton, QGroupBox, QCheckBox, QFileDialog, QMessageBox,
    QApplication
)
from PySide6.QtCore import Qt, QSettings

from core.customer_report import export_customer_pdf, build_summary


class CustomerReportDialog(QDialog):
    """برگه یک‌صفحه‌ای مشخصات طرح برای ارائه به مشتری."""

    def __init__(self, model, parent=None):
        super().__init__(parent)
        self.setWindowTitle("گزارش مختصر مشتری")
        self.resize(560, 600)
        self.setLayoutDirection(Qt.RightToLeft)

        self.model = model
        self._settings = QSettings("CarpetStudioTeam", "CarpetStudio")

        self.init_ui()
        self.load_saved_fields()
        self.refresh_preview()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # ---------- خلاصه مشخصات طرح ----------
        info_box = QGroupBox("مشخصات طرح (خودکار از روی نقشه)")
        info_layout = QVBoxLayout(info_box)
        self.lbl_preview = QLabel()
        self.lbl_preview.setWordWrap(True)
        self.lbl_preview.setTextFormat(Qt.RichText)
        self.lbl_preview.setStyleSheet(
            "background:#161b22; color:#c9d1d9; padding:10px; "
            "border-radius:6px; font-size:12px;"
        )
        info_layout.addWidget(self.lbl_preview)
        layout.addWidget(info_box)

        # ---------- اطلاعات دستی ----------
        form_box = QGroupBox("اطلاعات تکمیلی (اختیاری)")
        grid = QGridLayout(form_box)
        grid.setSpacing(9)

        grid.addWidget(QLabel("نام مشتری:"), 0, 0)
        self.edit_customer = QLineEdit()
        self.edit_customer.setPlaceholderText("مثال: آقای رضایی")
        grid.addWidget(self.edit_customer, 0, 1)

        grid.addWidget(QLabel("کد سفارش:"), 1, 0)
        self.edit_order = QLineEdit()
        self.edit_order.setPlaceholderText("مثال: ORD-1404-088")
        grid.addWidget(self.edit_order, 1, 1)

        grid.addWidget(QLabel("نام طراح:"), 2, 0)
        self.edit_designer = QLineEdit()
        grid.addWidget(self.edit_designer, 2, 1)

        grid.addWidget(QLabel("نام کارگاه:"), 3, 0)
        self.edit_workshop = QLineEdit()
        grid.addWidget(self.edit_workshop, 3, 1)

        grid.addWidget(QLabel("توضیحات:"), 4, 0, Qt.AlignTop)
        self.edit_notes = QTextEdit()
        self.edit_notes.setMaximumHeight(70)
        self.edit_notes.setPlaceholderText(
            "مثال: طرح لچک ترنج تبریز با حاشیه شاه‌عباسی"
        )
        grid.addWidget(self.edit_notes, 4, 1)

        grid.addWidget(QLabel("متن پابرگ:"), 5, 0)
        self.edit_footer = QLineEdit()
        self.edit_footer.setPlaceholderText(
            "مثال: کارگاه فرش دستباف ... — تلفن ..."
        )
        grid.addWidget(self.edit_footer, 5, 1)

        layout.addWidget(form_box)

        self.chk_palette = QCheckBox("نمایش نوار کارت رنگ در انتهای برگه")
        self.chk_palette.setChecked(True)
        layout.addWidget(self.chk_palette)

        self.chk_remember = QCheckBox(
            "این اطلاعات را برای گزارش‌های بعدی به خاطر بسپار"
        )
        self.chk_remember.setChecked(True)
        layout.addWidget(self.chk_remember)

        layout.addStretch()

        # ---------- دکمه‌ها ----------
        btn_layout = QHBoxLayout()
        self.btn_export = QPushButton("📄 تولید و ذخیره برگه PDF...")
        self.btn_export.setObjectName("PrimaryButton")
        self.btn_export.clicked.connect(self.export_pdf)

        self.btn_close = QPushButton("بستن")
        self.btn_close.clicked.connect(self.reject)

        btn_layout.addWidget(self.btn_export)
        btn_layout.addWidget(self.btn_close)
        layout.addLayout(btn_layout)

    # -----------------------------------------------------------------
    def refresh_preview(self):
        s = build_summary(self.model)
        threads = "، ".join(f"{k} ({v:,} گره)"
                            for k, v in sorted(s["threads"].items(),
                                               key=lambda t: -t[1])) or "—"
        self.lbl_preview.setText(
            f"<div dir='rtl'>"
            f"<b>نام طرح:</b> {s['name']}<br>"
            f"<b>ابعاد:</b> {s['width_knots']} × {s['height_knots']} گره "
            f"&nbsp;|&nbsp; <b>رجشمار:</b> {s['rajshmar']}<br>"
            f"<b>ابعاد فیزیکی:</b> {s['width_cm']:.1f} × {s['height_cm']:.1f} "
            f"سانتی‌متر &nbsp;|&nbsp; <b>مساحت:</b> {s['area_m2']:.3f} مترمربع<br>"
            f"<b>تعداد کل گره:</b> {s['total_knots']:,} "
            f"&nbsp;|&nbsp; <b>مقاط:</b> {s['total_maghat']:.2f}<br>"
            f"<b>رنگ‌های به‌کاررفته:</b> {s['used_colors']} از {s['palette_size']}<br>"
            f"<b>جنس نخ‌ها:</b> {threads}"
            f"</div>"
        )

    def load_saved_fields(self):
        st = self._settings
        self.edit_designer.setText(str(st.value("report/designer", "") or ""))
        self.edit_workshop.setText(str(st.value("report/workshop", "") or ""))
        self.edit_footer.setText(str(st.value("report/footer", "") or ""))

    def save_fields(self):
        if not self.chk_remember.isChecked():
            return
        st = self._settings
        st.setValue("report/designer", self.edit_designer.text())
        st.setValue("report/workshop", self.edit_workshop.text())
        st.setValue("report/footer", self.edit_footer.text())

    def get_extra(self) -> dict:
        return {
            "customer_name": self.edit_customer.text().strip(),
            "order_code": self.edit_order.text().strip(),
            "designer": self.edit_designer.text().strip(),
            "workshop": self.edit_workshop.text().strip(),
            "notes": self.edit_notes.toPlainText().strip(),
        }

    def export_pdf(self):
        default_name = f"{self.model.name}_CustomerSheet.pdf"
        file_path, _ = QFileDialog.getSaveFileName(
            self, "ذخیره برگه مشتری", default_name, "PDF Files (*.pdf)"
        )
        if not file_path:
            return
        if not file_path.lower().endswith(".pdf"):
            file_path += ".pdf"

        self.btn_export.setEnabled(False)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            export_customer_pdf(
                self.model, file_path,
                extra=self.get_extra(),
                show_palette_strip=self.chk_palette.isChecked(),
                footer_text=self.edit_footer.text().strip(),
            )
            self.save_fields()
            QMessageBox.information(
                self, "موفقیت",
                f"برگه مشتری با موفقیت ذخیره شد:\n{file_path}"
            )
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "خطا در تولید گزارش", str(e))
        finally:
            QApplication.restoreOverrideCursor()
            self.btn_export.setEnabled(True)