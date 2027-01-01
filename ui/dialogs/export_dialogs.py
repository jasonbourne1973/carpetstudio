"""
دیالوگ‌های اختصاصی خروجی‌های استاندارد فرش (PDF شطرنجی، PDF کدبندی، گزارش نساجی و اکسل)
"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QSpinBox,
    QDoubleSpinBox, QPushButton, QGroupBox, QCheckBox, QComboBox,
    QTableWidget, QTableWidgetItem, QHeaderView, QFileDialog, QMessageBox,
    QApplication
)
from PySide6.QtGui import QColor, QBrush
from PySide6.QtCore import Qt
from core.export_engine import ExportEngine

class CheckeredPdfDialog(QDialog):
    def __init__(self, model, parent=None):
        super().__init__(parent)
        self.setWindowTitle("خروجی نقشه شطرنجی برداری (PDF)")
        self.setMinimumWidth(420)
        self.setLayoutDirection(Qt.RightToLeft)

        self.model = model
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(14)

        box = QGroupBox("تنظیمات ابعاد برگه و تقسیمات شطرنجی")
        grid = QGridLayout(box)
        grid.setSpacing(10)

        grid.addWidget(QLabel("تعداد گره در هر صفحه (افقی):"), 0, 0)
        self.spin_page_x = QSpinBox()
        self.spin_page_x.setRange(20, 200)
        self.spin_page_x.setValue(50)
        self.spin_page_x.setSuffix(" گره")
        grid.addWidget(self.spin_page_x, 0, 1)

        grid.addWidget(QLabel("تعداد رج در هر صفحه (عمودی):"), 1, 0)
        self.spin_page_y = QSpinBox()
        self.spin_page_y.setRange(20, 300)
        self.spin_page_y.setValue(70)
        self.spin_page_y.setSuffix(" رج")
        grid.addWidget(self.spin_page_y, 1, 1)

        layout.addWidget(box)

        btn_layout = QHBoxLayout()
        self.btn_export = QPushButton("📄 تولید و ذخیره فایل PDF...")
        self.btn_export.setObjectName("PrimaryButton")
        self.btn_export.clicked.connect(self.export_pdf)

        self.btn_cancel = QPushButton("انصراف")
        self.btn_cancel.clicked.connect(self.reject)

        btn_layout.addWidget(self.btn_export)
        btn_layout.addWidget(self.btn_cancel)
        layout.addLayout(btn_layout)

    def export_pdf(self):
        file_path, _ = QFileDialog.getSaveFileName(
            self, "ذخیره نقشه شطرنجی PDF", f"{self.model.name}_Checkered.pdf", "PDF Files (*.pdf)"
        )
        if not file_path:
            return
        if not file_path.lower().endswith(".pdf"):
            file_path += ".pdf"

        self.btn_export.setEnabled(False)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            ExportEngine.export_checkered_pdf(
                self.model,
                file_path,
                knots_per_page_x=self.spin_page_x.value(),
                knots_per_page_y=self.spin_page_y.value(),
                show_numbers=True,
            )
            QMessageBox.information(self, "موفقیت", f"فایل نقشه شطرنجی با موفقیت ذخیره شد:\n{file_path}")
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "خطا در تولید PDF", str(e))
        finally:
            QApplication.restoreOverrideCursor()
            self.btn_export.setEnabled(True)


class CodingPdfDialog(QDialog):
    def __init__(self, model, parent=None):
        super().__init__(parent)
        self.setWindowTitle("خروجی نقشه کدبندی شده عددی (PDF)")
        self.setMinimumWidth(420)
        self.setLayoutDirection(Qt.RightToLeft)

        self.model = model
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(14)

        box = QGroupBox("تنظیمات دسته‌رج و قالب‌بندی کدبندی")
        grid = QGridLayout(box)
        grid.setSpacing(10)

        grid.addWidget(QLabel("تعداد رج در هر دسته‌رج:"), 0, 0)
        self.spin_group = QSpinBox()
        self.spin_group.setRange(5, 100)
        self.spin_group.setValue(10)
        self.spin_group.setSuffix(" رج")
        grid.addWidget(self.spin_group, 0, 1)

        layout.addWidget(box)

        btn_layout = QHBoxLayout()
        self.btn_export = QPushButton("📄 تولید و ذخیره نقشه کدبندی PDF...")
        self.btn_export.setObjectName("PrimaryButton")
        self.btn_export.clicked.connect(self.export_pdf)

        self.btn_cancel = QPushButton("انصراف")
        self.btn_cancel.clicked.connect(self.reject)

        btn_layout.addWidget(self.btn_export)
        btn_layout.addWidget(self.btn_cancel)
        layout.addLayout(btn_layout)

    def export_pdf(self):
        file_path, _ = QFileDialog.getSaveFileName(
            self, "ذخیره نقشه کدبندی PDF", f"{self.model.name}_Coding.pdf", "PDF Files (*.pdf)"
        )
        if not file_path:
            return
        if not file_path.lower().endswith(".pdf"):
            file_path += ".pdf"

        self.btn_export.setEnabled(False)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            ExportEngine.export_coding_pdf(
                self.model,
                file_path,
                rows_per_group=self.spin_group.value(),
            )
            QMessageBox.information(self, "موفقیت", f"فایل نقشه کدبندی با موفقیت ذخیره شد:\n{file_path}")
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "خطا در تولید PDF", str(e))
        finally:
            QApplication.restoreOverrideCursor()
            self.btn_export.setEnabled(True)


class TextileReportDialog(QDialog):
    def __init__(self, model, parent=None):
        super().__init__(parent)
        self.setWindowTitle("گزارش مهندسی نساجی و محاسبه دقیق طول و وزن نخ‌ها")
        self.resize(850, 560)
        self.setLayoutDirection(Qt.RightToLeft)

        self.model = model
        self.init_ui()
        self.calculate_and_populate()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        param_box = QGroupBox("پارامترهای محاسبه نخ")
        p_grid = QGridLayout(param_box)
        p_grid.setSpacing(10)

        p_grid.addWidget(QLabel("طول هر گره (میلی‌متر):"), 0, 0)
        self.spin_knot_len = QDoubleSpinBox()
        self.spin_knot_len.setRange(20.0, 100.0)
        self.spin_knot_len.setValue(40.0)
        self.spin_knot_len.setSuffix(" mm")
        self.spin_knot_len.valueChanged.connect(self.calculate_and_populate)
        p_grid.addWidget(self.spin_knot_len, 0, 1)

        p_grid.addWidget(QLabel("قیمت تقریبی هر کیلو نخ (تومان):"), 0, 2)
        self.spin_price = QDoubleSpinBox()
        self.spin_price.setRange(0, 10_000_000)
        self.spin_price.setValue(850_000)
        self.spin_price.setSingleStep(50_000)
        self.spin_price.valueChanged.connect(self.calculate_and_populate)
        p_grid.addWidget(self.spin_price, 0, 3)

        self.chk_per_thread = QCheckBox(
            "طول گره بر اساس جنس نخ هر رنگ (ابریشم ۳۲، کرک ۳۸، پشم ۴۰ میلی‌متر)"
        )
        self.chk_per_thread.setChecked(True)
        self.chk_per_thread.setToolTip(
            "اگر خاموش باشد، طول گره واردشده در کادر بالا برای همه رنگ‌ها یکسان اعمال می‌شود."
        )
        self.chk_per_thread.toggled.connect(self.calculate_and_populate)
        p_grid.addWidget(self.chk_per_thread, 1, 0, 1, 4)

        layout.addWidget(param_box)

        self.table = QTableWidget()
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels([
            "کد", "رنگ", "نام رنگ", "جنس نخ", "تعداد گره", "طول نخ (متر)", "وزن نخ (گرم)", "هزینه تخمینی"
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        layout.addWidget(self.table)

        self.lbl_summary = QLabel("در حال محاسبه...")
        self.lbl_summary.setStyleSheet("font-weight: bold; color: #3fb950; font-size: 13px;")
        layout.addWidget(self.lbl_summary)

        btn_layout = QHBoxLayout()
        self.btn_close = QPushButton("بستن")
        self.btn_close.clicked.connect(self.accept)
        btn_layout.addStretch()
        btn_layout.addWidget(self.btn_close)
        layout.addLayout(btn_layout)

    def calculate_and_populate(self):
        knot_len = self.spin_knot_len.value()
        price_kg = self.spin_price.value()

        try:
            stats = ExportEngine.calculate_textile_stats(
                self.model,
                knot_length_mm=knot_len,
                price_per_kg=price_kg,
                per_thread_length=self.chk_per_thread.isChecked(),
            )
        except Exception as e:
            QMessageBox.critical(self, "خطا در محاسبه", str(e))
            return

        self.table.setRowCount(0)
        total_weight = 0.0
        total_length = 0.0
        total_cost = 0.0

        for row_idx, s in enumerate(stats):
            self.table.insertRow(row_idx)

            self.table.setItem(row_idx, 0, QTableWidgetItem(str(s["id"])))

            col_item = QTableWidgetItem()
            r, g, b = s["rgb"]
            col_item.setBackground(QBrush(QColor(r, g, b)))
            col_item.setFlags(Qt.ItemIsEnabled)
            self.table.setItem(row_idx, 1, col_item)

            self.table.setItem(row_idx, 2, QTableWidgetItem(s["name"]))
            self.table.setItem(
                row_idx, 3,
                QTableWidgetItem(f"{s['thread']}  ({s['knot_length_mm']:.0f}mm)")
            )
            self.table.setItem(row_idx, 4, QTableWidgetItem(f"{s['knot_count']:,}"))
            self.table.setItem(row_idx, 5, QTableWidgetItem(f"{s['length_m']:,.1f} m"))
            self.table.setItem(row_idx, 6, QTableWidgetItem(f"{s['weight_gr']:,.1f} gr"))
            self.table.setItem(row_idx, 7, QTableWidgetItem(f"{s['cost']:,.0f} تومان"))

            total_weight += s["weight_gr"]
            total_length += s["length_m"]
            total_cost += s["cost"]

        total_weight_kg = total_weight / 1000.0
        self.lbl_summary.setText(
            f"📊 جمع کل مصرف: {total_weight_kg:.2f} کیلوگرم نخ ({total_weight:,.0f} گرم) | "
            f"طول کل نخ: {total_length:,.0f} متر | هزینه تقریبی نخ: {total_cost:,.0f} تومان"
        )


class PngExportDialog(QDialog):
    def __init__(self, model, parent=None):
        super().__init__(parent)
        self.setWindowTitle("خروجی عکس (PNG)")
        self.setMinimumWidth(420)
        self.setLayoutDirection(Qt.RightToLeft)

        self.model = model
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(14)

        box = QGroupBox("تنظیمات عکس خروجی")
        grid = QGridLayout(box)
        grid.setSpacing(10)

        grid.addWidget(QLabel("بزرگ‌نمایی (هر گره چند پیکسل):"), 0, 0)
        self.spin_scale = QSpinBox()
        self.spin_scale.setRange(1, 20)
        self.spin_scale.setValue(4)
        self.spin_scale.setSuffix(" پیکسل")
        grid.addWidget(self.spin_scale, 0, 1)

        layout.addWidget(box)

        self.chk_grid = QCheckBox("خط‌کشی شطرنجی هر ۵ و ۱۰ گره")
        self.chk_grid.setChecked(True)
        layout.addWidget(self.chk_grid)

        self.lbl_dims = QLabel()
        self.lbl_dims.setStyleSheet("color: #58a6ff; font-weight: bold;")
        layout.addWidget(self.lbl_dims)
        self.spin_scale.valueChanged.connect(self.update_dims_label)
        self.update_dims_label()

        hint = QLabel("عکس دقیقاً همان رنگ‌های نقشه را دارد (بدون قاطی‌شدن) و برای اشتراک‌گذاری سریع مناسب است.")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #aaa; font-size: 11px;")
        layout.addWidget(hint)

        btn_layout = QHBoxLayout()
        self.btn_export = QPushButton("🖼️ تولید و ذخیره عکس PNG...")
        self.btn_export.setObjectName("PrimaryButton")
        self.btn_export.clicked.connect(self.export_png)

        self.btn_cancel = QPushButton("انصراف")
        self.btn_cancel.clicked.connect(self.reject)

        btn_layout.addWidget(self.btn_export)
        btn_layout.addWidget(self.btn_cancel)
        layout.addLayout(btn_layout)

    def update_dims_label(self):
        s = self.spin_scale.value()
        self.lbl_dims.setText(f"ابعاد خروجی: {self.model.width * s} × {self.model.height * s} پیکسل")

    def get_options(self):
        return {"scale": self.spin_scale.value(), "draw_grid": self.chk_grid.isChecked()}

    def export_png(self):
        file_path, _ = QFileDialog.getSaveFileName(
            self, "ذخیره عکس نقشه", f"{self.model.name}_Map.png", "PNG Images (*.png)"
        )
        if not file_path:
            return
        if not file_path.lower().endswith(".png"):
            file_path += ".png"

        try:
            ExportEngine.export_png(self.model, file_path, **self.get_options())
            QMessageBox.information(self, "موفقیت", f"عکس نقشه با موفقیت ذخیره شد:\n{file_path}")
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "خطا در تولید عکس", str(e))
