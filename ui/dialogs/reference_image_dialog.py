"""
پنل مدیریت تصویر راهنما و تنظیمات قلم استمپ مقیاس‌دار (Reference Image & Stamp Cloner)
"""
import os
import cv2
import numpy as np
from PySide6.QtWidgets import (
    QDockWidget, QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QFileDialog, QDoubleSpinBox, QGroupBox, QScrollArea,
    QMessageBox
)
from PySide6.QtGui import QPainter, QColor, QPen, QImage, QPixmap, QMouseEvent
from PySide6.QtCore import Qt, Signal, QPointF, QRectF
from core.color_quantizer import ColorProcessingEngine

class ReferenceViewWidget(QWidget):
    source_point_selected = Signal(int, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.image_np = None
        self.stamp_source = (0, 0)
        self.scale = 1.0

    def set_image(self, img_np: np.ndarray):
        self.image_np = img_np
        self.stamp_source = (img_np.shape[1] // 2, img_np.shape[0] // 2)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#121216"))

        if self.image_np is None:
            painter.setPen(QColor("#777"))
            painter.drawText(self.rect(), Qt.AlignCenter, "تصویر راهنما بارگذاری نشده است")
            return

        h, w, _ = self.image_np.shape
        qimg = QImage(self.image_np.data, w, h, 3 * w, QImage.Format_RGB888)
        dest_rect = QRectF(0, 0, w * self.scale, h * self.scale)
        painter.drawImage(dest_rect, qimg)

        sx = self.stamp_source[0] * self.scale
        sy = self.stamp_source[1] * self.scale
        painter.setPen(QPen(QColor(255, 50, 50), 2))
        painter.drawLine(QPointF(sx - 15, sy), QPointF(sx + 15, sy))
        painter.drawLine(QPointF(sx, sy - 15), QPointF(sx, sy + 15))
        painter.drawEllipse(QPointF(sx, sy), 8, 8)

    def mousePressEvent(self, event: QMouseEvent):
        if self.image_np is None:
            return

        pos = event.position()
        ix = int(pos.x() / self.scale)
        iy = int(pos.y() / self.scale)
        h, w, _ = self.image_np.shape
        if 0 <= ix < w and 0 <= iy < h:
            self.stamp_source = (ix, iy)
            self.source_point_selected.emit(ix, iy)
            self.update()


class ReferenceImageDock(QDockWidget):
    stamp_settings_changed = Signal(object, float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("تصویر راهنما و قلم استمپ")
        self.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea)

        self.reference_image = None
        self.stamp_scale = 1.0

        self.init_ui()

    def init_ui(self):
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(8)

        tb = QHBoxLayout()
        self.btn_load = QPushButton("📁 بازکردن تصویر راهنما...")
        self.btn_load.clicked.connect(self.load_reference_file)
        tb.addWidget(self.btn_load)
        layout.addLayout(tb)

        scale_box = QGroupBox("تنظیم مقیاس شطرنجی قلم استمپ")
        scale_layout = QHBoxLayout(scale_box)
        scale_layout.addWidget(QLabel("مقیاس (۱۰ گره معادل چند پیکسل):"))
        self.spin_scale = QDoubleSpinBox()
        self.spin_scale.setRange(0.1, 100.0)
        self.spin_scale.setValue(5.0)
        self.spin_scale.setSingleStep(0.5)
        self.spin_scale.valueChanged.connect(self.on_scale_changed)
        scale_layout.addWidget(self.spin_scale)
        layout.addWidget(scale_box)

        self.view_widget = ReferenceViewWidget()
        self.view_widget.setMinimumHeight(240)
        self.view_widget.source_point_selected.connect(self.on_source_selected)
        layout.addWidget(self.view_widget)

        self.lbl_guide = QLabel("راهنما: با کلیک روی تصویر بالا مبدا استمپ را مشخص کنید، سپس با قلم استمپ روی بوم فرش بکشید.")
        self.lbl_guide.setWordWrap(True)
        self.lbl_guide.setStyleSheet("color: #aaa; font-size: 11px;")
        layout.addWidget(self.lbl_guide)

        self.setWidget(container)

    def load_reference_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "انتخاب تصویر راهنما", "", "تصاویر (*.jpg *.jpeg *.png *.bmp *.webp *.tif *.tiff);;همه فایل‌ها (*.*)"
        )
        if not path:
            return

        img_rgb = ColorProcessingEngine.load_image_file(path)
        if img_rgb is None:
            QMessageBox.critical(self, "خطا", "امکان باز کردن تصویر وجود ندارد.")
            return

        self.reference_image = img_rgb
        self.view_widget.set_image(self.reference_image)
        self.stamp_settings_changed.emit(self.reference_image, self.spin_scale.value())

    def on_scale_changed(self, val):
        self.stamp_scale = val
        if self.reference_image is not None:
            self.stamp_settings_changed.emit(self.reference_image, self.stamp_scale)

    def on_source_selected(self, ix, iy):
        if self.reference_image is not None:
            self.stamp_settings_changed.emit(self.reference_image, self.stamp_scale)