"""
دیالوگ کاهش رنگ هوشمند و تبدیل عکس به نقشه فرش (Intelligent Color Quantization Dialog)
"""
import os
import cv2
import numpy as np
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
    QPushButton, QSpinBox, QSlider, QCheckBox, QGroupBox,
    QFileDialog, QSplitter, QMessageBox
)
from PySide6.QtGui import QImage, QPixmap, QDragEnterEvent, QDropEvent
from PySide6.QtCore import Qt, Signal
from core.carpet_model import CarpetModel
from core.color_quantizer import ColorProcessingEngine

class QuantizeDialog(QDialog):
    carpet_ready = Signal(CarpetModel)

    def __init__(self, initial_image: np.ndarray = None, initial_path: str = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("کاهش هوشمند رنگ و تبدیل عکس به نقشه فرش (CIELAB K-Means)")
        self.resize(1120, 750)
        self.setLayoutDirection(Qt.RightToLeft)
        self.setAcceptDrops(True)

        self.loaded_image = initial_image
        self.quantized_rgb = None
        self.quantized_palette = []
        self.quantized_matrix = None

        self.init_ui()

        if initial_path and os.path.isfile(initial_path):
            self.load_image_from_path(initial_path)
        elif self.loaded_image is not None:
            self.on_image_ready()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        top_bar = QHBoxLayout()
        self.btn_load = QPushButton("📁 انتخاب عکس ورودی (RGB / JPG / PNG)...")
        self.btn_load.clicked.connect(self.select_image_file)
        top_bar.addWidget(self.btn_load)

        self.lbl_path = QLabel("عکسی انتخاب نشده است (می‌توانید عکس را مستقیماً داخل این پنجره Drag & Drop کنید)")
        self.lbl_path.setStyleSheet("color: #999; font-size: 12px;")
        top_bar.addWidget(self.lbl_path)
        top_bar.addStretch()
        layout.addLayout(top_bar)

        splitter = QSplitter(Qt.Horizontal)

        settings_group = QGroupBox("تنظیمات ابعاد، رجشمار و پالت فرش")
        s_layout = QVBoxLayout(settings_group)
        s_layout.setSpacing(12)

        grid = QGridLayout()
        grid.setSpacing(8)

        grid.addWidget(QLabel("تعداد گره عرضی (ستون):"), 0, 0)
        self.spin_w = QSpinBox()
        self.spin_w.setRange(20, 5000)
        self.spin_w.setValue(350)
        self.spin_w.setSuffix(" گره")
        grid.addWidget(self.spin_w, 0, 1)

        grid.addWidget(QLabel("تعداد رج طولی (ارتفاع):"), 1, 0)
        self.spin_h = QSpinBox()
        self.spin_h.setRange(20, 10000)
        self.spin_h.setValue(500)
        self.spin_h.setSuffix(" رج")
        grid.addWidget(self.spin_h, 1, 1)

        grid.addWidget(QLabel("رجشمار فرش:"), 2, 0)
        self.spin_raj = QSpinBox()
        self.spin_raj.setRange(15, 120)
        self.spin_raj.setValue(50)
        grid.addWidget(self.spin_raj, 2, 1)

        s_layout.addLayout(grid)

        color_box = QGroupBox("تعداد رنگ‌های هدف در پالت (K-Means)")
        c_layout = QVBoxLayout(color_box)

        c_row = QHBoxLayout()
        self.slider_colors = QSlider(Qt.Horizontal)
        self.slider_colors.setRange(4, 120)
        self.slider_colors.setValue(35)
        self.slider_colors.valueChanged.connect(self.on_slider_changed)
        c_row.addWidget(self.slider_colors)

        self.spin_colors = QSpinBox()
        self.spin_colors.setRange(4, 120)
        self.spin_colors.setValue(35)
        self.spin_colors.valueChanged.connect(self.on_spin_colors_changed)
        c_row.addWidget(self.spin_colors)

        c_layout.addLayout(c_row)

        self.chk_dither = QCheckBox("اعمال دیترینگ مرزی (Floyd-Steinberg Dither)")
        c_layout.addWidget(self.chk_dither)

        s_layout.addWidget(color_box)

        self.btn_process = QPushButton("⚡ پردازش و بازتولید پیش‌نمایش")
        self.btn_process.clicked.connect(self.process_quantization)
        s_layout.addWidget(self.btn_process)

        s_layout.addStretch()
        splitter.addWidget(settings_group)

        preview_group = QGroupBox("پیش‌نمایش نقشه کاهش‌رنگ‌یافته فرش")
        p_layout = QVBoxLayout(preview_group)
        self.lbl_preview = QLabel()
        self.lbl_preview.setAlignment(Qt.AlignCenter)
        self.lbl_preview.setStyleSheet("background-color: #121216; border: 1px solid #333; border-radius: 4px;")
        p_layout.addWidget(self.lbl_preview)
        splitter.addWidget(preview_group)

        splitter.setSizes([380, 740])
        layout.addWidget(splitter, 1)

        bottom_bar = QHBoxLayout()
        self.btn_apply = QPushButton("✅ ساخت پروژه فرش با این پالت و نقشه")
        self.btn_apply.setObjectName("PrimaryButton")
        self.btn_apply.setEnabled(False)
        self.btn_apply.clicked.connect(self.apply_carpet)

        self.btn_cancel = QPushButton("انصراف")
        self.btn_cancel.clicked.connect(self.reject)

        bottom_bar.addWidget(self.btn_apply)
        bottom_bar.addWidget(self.btn_cancel)
        layout.addLayout(bottom_bar)

    def on_slider_changed(self, val):
        self.spin_colors.setValue(val)

    def on_spin_colors_changed(self, val):
        self.slider_colors.setValue(val)

    def select_image_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "انتخاب عکس فرش", "", "تصاویر (*.jpg *.jpeg *.png *.bmp *.webp *.tif *.tiff);;همه فایل‌ها (*.*)"
        )
        if not path:
            return
        self.load_image_from_path(path)

    def load_image_from_path(self, path: str):
        img_rgb = ColorProcessingEngine.load_image_file(path)
        if img_rgb is None:
            QMessageBox.critical(self, "خطا در خواندن فایل", f"امکان بارگذاری تصویر از مسیر زیر وجود ندارد:\n{path}")
            return

        self.loaded_image = img_rgb
        self.lbl_path.setText(f"📁 {os.path.basename(path)} ({img_rgb.shape[1]} × {img_rgb.shape[0]} px)")
        self.on_image_ready()

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        urls = event.mimeData().urls()
        if urls:
            file_path = urls[0].toLocalFile()
            if os.path.isfile(file_path):
                self.load_image_from_path(file_path)

    def on_image_ready(self):
        if self.loaded_image is None:
            return
        h, w, _ = self.loaded_image.shape
        aspect = w / h
        new_h = 500
        new_w = max(20, int(new_h * aspect))
        self.spin_w.setValue(new_w)
        self.spin_h.setValue(new_h)
        self.process_quantization()

    def process_quantization(self):
        if self.loaded_image is None:
            return

        target_w = self.spin_w.value()
        target_h = self.spin_h.value()
        n_colors = self.spin_colors.value()
        dither = self.chk_dither.isChecked()

        resized_rgb = cv2.resize(self.loaded_image, (target_w, target_h), interpolation=cv2.INTER_AREA)

        self.quantized_rgb, self.quantized_palette, self.quantized_matrix = ColorProcessingEngine.quantize_kmeans_cielab(
            resized_rgb,
            n_colors=n_colors,
            apply_dither=dither
        )

        qimg = QImage(self.quantized_rgb.data, target_w, target_h, 3 * target_w, QImage.Format_RGB888)
        pix = QPixmap.fromImage(qimg)
        scaled_pix = pix.scaled(
            self.lbl_preview.width() - 20,
            self.lbl_preview.height() - 20,
            Qt.KeepAspectRatio,
            Qt.FastTransformation
        )
        self.lbl_preview.setPixmap(scaled_pix)
        self.btn_apply.setEnabled(True)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.quantized_rgb is not None:
            target_w = self.spin_w.value()
            target_h = self.spin_h.value()
            qimg = QImage(self.quantized_rgb.data, target_w, target_h, 3 * target_w, QImage.Format_RGB888)
            pix = QPixmap.fromImage(qimg)
            self.lbl_preview.setPixmap(pix.scaled(
                self.lbl_preview.width() - 20,
                self.lbl_preview.height() - 20,
                Qt.KeepAspectRatio,
                Qt.FastTransformation
            ))

    def apply_carpet(self):
        if self.quantized_matrix is None:
            return

        target_w = self.spin_w.value()
        target_h = self.spin_h.value()
        raj = self.spin_raj.value()

        new_model = CarpetModel(width=target_w, height=target_h, rajshmar=raj)
        new_model.name = "طرح استخراج‌شده از عکس"

        new_palette = []
        for idx, rgb in enumerate(self.quantized_palette):
            new_palette.append({
                "id": idx,
                "rgb": rgb,
                "name": f"رنگ {idx + 1}",
                "thread": "ابریشم" if idx % 4 == 0 else "معمولی",
                "checked": True
            })

        new_model.palette = new_palette
        new_model.matrix = self.quantized_matrix.copy()

        self.carpet_ready.emit(new_model)
        self.accept()