"""
دیالوگ تعاملی برش و اصلاح پرسپکتیو عکس فرش (Interactive Perspective Crop Dialog)
"""
import cv2
import numpy as np
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QFileDialog, QGroupBox, QSplitter, QWidget, QMessageBox
)
from PySide6.QtGui import QPainter, QColor, QPen, QBrush, QImage, QPixmap, QMouseEvent
from PySide6.QtCore import Qt, QPointF, QRectF, Signal
from core.perspective_engine import PerspectiveEngine

class PerspectiveCanvasWidget(QWidget):
    points_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.image_np = None
        self.points = []
        self.dragged_point_idx = None
        self.handle_radius = 12

    def set_image(self, image_np: np.ndarray):
        self.image_np = image_np
        h, w, _ = image_np.shape
        margin_x = int(w * 0.08)
        margin_y = int(h * 0.08)
        self.points = [
            [margin_x, margin_y],
            [w - margin_x, margin_y],
            [w - margin_x, h - margin_y],
            [margin_x, h - margin_y]
        ]
        self.points_changed.emit()
        self.update()

    def _get_scale_and_offset(self):
        if self.image_np is None:
            return 1.0, 0, 0
        img_h, img_w, _ = self.image_np.shape
        scale_x = (self.width() - 20) / img_w
        scale_y = (self.height() - 20) / img_h
        scale = min(scale_x, scale_y)
        off_x = (self.width() - img_w * scale) / 2.0
        off_y = (self.height() - img_h * scale) / 2.0
        return scale, off_x, off_y

    def img_to_screen(self, ix, iy):
        s, ox, oy = self._get_scale_and_offset()
        return ox + ix * s, oy + iy * s

    def screen_to_img(self, sx, sy):
        s, ox, oy = self._get_scale_and_offset()
        return (sx - ox) / s, (sy - oy) / s

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.fillRect(self.rect(), QColor("#16161c"))

        if self.image_np is None:
            painter.setPen(QColor("#888"))
            painter.drawText(self.rect(), Qt.AlignCenter, "تصویری انتخاب نشده است")
            return

        h, w, _ = self.image_np.shape
        s, ox, oy = self._get_scale_and_offset()

        qimg = QImage(self.image_np.data, w, h, 3 * w, QImage.Format_RGB888)
        dest_rect = QRectF(ox, oy, w * s, h * s)
        painter.drawImage(dest_rect, qimg)

        screen_pts = [QPointF(*self.img_to_screen(p[0], p[1])) for p in self.points]

        pen_poly = QPen(QColor(0, 220, 255), 2)
        painter.setPen(pen_poly)
        painter.setBrush(QBrush(QColor(0, 220, 255, 40)))
        painter.drawPolygon(screen_pts)

        colors = [QColor(255, 70, 70), QColor(70, 255, 70), QColor(70, 150, 255), QColor(255, 220, 50)]
        for idx, (sp, col) in enumerate(zip(screen_pts, colors)):
            painter.setPen(QPen(QColor(255, 255, 255), 2))
            painter.setBrush(QBrush(col))
            painter.drawEllipse(sp, self.handle_radius, self.handle_radius)
            painter.setPen(QColor(0, 0, 0))
            painter.drawText(QRectF(sp.x() - 10, sp.y() - 10, 20, 20), Qt.AlignCenter, str(idx + 1))

    def mousePressEvent(self, event: QMouseEvent):
        if self.image_np is None or event.button() != Qt.LeftButton:
            return

        pos = event.position()
        for idx, p in enumerate(self.points):
            sx, sy = self.img_to_screen(p[0], p[1])
            dist = np.hypot(pos.x() - sx, pos.y() - sy)
            if dist <= self.handle_radius + 6:
                self.dragged_point_idx = idx
                return

    def mouseMoveEvent(self, event: QMouseEvent):
        if self.image_np is None or self.dragged_point_idx is None:
            return

        h, w, _ = self.image_np.shape
        pos = event.position()
        ix, iy = self.screen_to_img(pos.x(), pos.y())
        ix = max(0, min(w - 1, ix))
        iy = max(0, min(h - 1, iy))

        self.points[self.dragged_point_idx] = [int(ix), int(iy)]
        self.points_changed.emit()
        self.update()

    def mouseReleaseEvent(self, event: QMouseEvent):
        self.dragged_point_idx = None


class PerspectiveDialog(QDialog):
    warped_image_ready = Signal(np.ndarray)

    def __init__(self, initial_image: np.ndarray = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("برش پرسپکتیو و صاف‌کردن عکس زاویه‌دار فرش")
        self.resize(1000, 680)
        self.setLayoutDirection(Qt.RightToLeft)

        self.loaded_image = None
        self.warped_result = None
        self._preview_buf = None

        self.init_ui()

        # اگر تصویری از پنل راهنما پاس داده شده، همان را بارگذاری کن
        if initial_image is not None:
            self.set_image_array(initial_image, "تصویر پنل راهنما")

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        top_bar = QHBoxLayout()
        self.btn_load = QPushButton("📁 انتخاب عکس زاویه‌دار فرش...")
        self.btn_load.clicked.connect(self.load_image_file)
        top_bar.addWidget(self.btn_load)

        self.lbl_path = QLabel("عکسی انتخاب نشده است")
        self.lbl_path.setStyleSheet("color: #888;")
        top_bar.addWidget(self.lbl_path)
        top_bar.addStretch()

        layout.addLayout(top_bar)

        splitter = QSplitter(Qt.Horizontal)

        group_orig = QGroupBox("تنظیم ۴ گوشه فرش روی عکس اصلی (دستگیره‌های ۱، ۲، ۳، ۴ را با ماوس جابجا کنید)")
        v_orig = QVBoxLayout(group_orig)
        self.canvas_orig = PerspectiveCanvasWidget()
        self.canvas_orig.points_changed.connect(self.update_preview)
        v_orig.addWidget(self.canvas_orig)
        splitter.addWidget(group_orig)

        group_preview = QGroupBox("پیش‌نمایش فرش مسطح (نمای کاملاً عمود از بالا)")
        v_prev = QVBoxLayout(group_preview)
        self.lbl_preview = QLabel()
        self.lbl_preview.setAlignment(Qt.AlignCenter)
        self.lbl_preview.setStyleSheet("background-color: #121216; border: 1px solid #333; border-radius: 4px;")
        v_prev.addWidget(self.lbl_preview)
        splitter.addWidget(group_preview)

        splitter.setSizes([600, 400])
        layout.addWidget(splitter, 1)

        bottom_bar = QHBoxLayout()
        self.btn_apply = QPushButton("✅ تایید و اعمال عکس مسطح به طرح")
        self.btn_apply.setObjectName("PrimaryButton")
        self.btn_apply.setEnabled(False)
        self.btn_apply.clicked.connect(self.apply_result)

        self.btn_close = QPushButton("بستن")
        self.btn_close.clicked.connect(self.reject)

        bottom_bar.addWidget(self.btn_apply)
        bottom_bar.addWidget(self.btn_close)
        layout.addLayout(bottom_bar)

    def set_image_array(self, img_rgb: np.ndarray, label: str = ""):
        """بارگذاری مستقیم یک آرایه RGB (بدون خواندن از دیسک)."""
        if img_rgb is None:
            return
        self.loaded_image = np.ascontiguousarray(img_rgb)
        self.lbl_path.setText(label or "تصویر بارگذاری‌شده")
        self.canvas_orig.set_image(self.loaded_image)
        self.btn_apply.setEnabled(True)
        self.update_preview()

    def load_image_file(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "انتخاب تصویر فرش", "", "تصاویر (*.jpg *.jpeg *.png *.bmp *.webp *.tif)"
        )
        if not file_path:
            return

        # استفاده از لودر امن که مسیرهای فارسی ویندوز را هم می‌خواند
        from core.color_quantizer import ColorProcessingEngine
        img_rgb = ColorProcessingEngine.load_image_file(file_path)
        if img_rgb is None:
            QMessageBox.critical(self, "خطا", "امکان خواندن این فایل تصویری وجود ندارد.")
            return

        self.set_image_array(img_rgb, file_path)

    def update_preview(self):
        if self.loaded_image is None or len(self.canvas_orig.points) != 4:
            return

        try:
            self.warped_result = PerspectiveEngine.warp_four_points(
                self.loaded_image,
                self.canvas_orig.points
            )
        except Exception:
            return

        if self.warped_result is None or self.warped_result.size == 0:
            return

        # نگه‌داشتن آرایه پیوسته تا بافر QImage معتبر بماند
        self._preview_buf = np.ascontiguousarray(self.warped_result)
        h, w, _ = self._preview_buf.shape
        qimg = QImage(self._preview_buf.data, w, h, 3 * w, QImage.Format_RGB888).copy()
        pix = QPixmap.fromImage(qimg)
        scaled_pix = pix.scaled(
            max(50, self.lbl_preview.width() - 20),
            max(50, self.lbl_preview.height() - 20),
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation
        )
        self.lbl_preview.setPixmap(scaled_pix)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_preview()

    def apply_result(self):
        if self.warped_result is not None:
            self.warped_image_ready.emit(self.warped_result)
            self.accept()