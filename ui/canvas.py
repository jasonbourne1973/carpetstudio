"""
بوم طراحی گره‌محور فرش (Knot Canvas) با پیاده‌سازی کامل و تعاملی تمامی ابزارهای نقشه و طراحی
"""
import math
import cv2
import numpy as np
from PySide6.QtWidgets import QWidget, QMessageBox, QMenu
from PySide6.QtGui import (
    QPainter, QColor, QPen, QImage, QMouseEvent,
    QWheelEvent, QPaintEvent, QBrush, QPainterPath, QCursor
)
from PySide6.QtCore import Qt, Signal, QRectF, QPointF
from core.carpet_model import CarpetModel
from core.tools import ToolType
from ui.dialogs.selection_dialogs import SelectionResizeDialog, SelectionReportDialog
from ui.dialogs.pattern_dialogs import RepeatMotifDialog, BorderFrameDialog
from core import motif_library, palette_library
from ui.dialogs.motif_dialogs import SaveMotifDialog, MotifLibraryDialog
from ui.dialogs.palette_dialogs import SavePaletteDialog, PaletteLibraryDialog
from ui.dialogs.canvas_dialogs import CanvasResizeDialog
from ui.dialogs.border_dialogs import MotifBorderDialog

class KnotCanvas(QWidget):
    cursor_position_changed = Signal(int, int, int)
    zoom_changed = Signal(float)
    model_updated = Signal()
    tool_changed = Signal(object)
    color_picked = Signal(int)
    history_changed = Signal()
    # فاز ۲: هر بار قفل ویرایش یا محدوده عوض شود
    guard_changed = Signal()
    layers_changed = Signal()          # فاز ۵

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAttribute(Qt.WA_OpaquePaintEvent, True)

        self.model = CarpetModel(width=200, height=300, rajshmar=50)

        self.scale = 10.0
        self.min_scale = 0.2
        self.max_scale = 150.0
        self.offset_x = 50.0
        self.offset_y = 50.0

        self.show_grid = True
        self.show_5_grid = True
        self.show_10_grid = True

        self.current_tool = ToolType.HOOK_PEN
        self.pen_size = 1
        self.active_color_id = 1
        self.show_mask_highlight = False

        self.is_panning = False
        self.last_mouse_pos = QPointF(0, 0)
        self.space_pressed = False
        self.is_drawing = False
        self.last_draw_knot = None

        self.selection_start = None
        self.selection_end = None
        self.has_active_selection = False
        # --- فاز ۱۲: ماسک انتخاب جادویی (None یعنی انتخاب مستطیلی ساده) ---
        self.selection_mask = None
        self.magic_tolerance = 15
        self.magic_global = False
        # --- فاز ۳: حافظه و بافر شناور محدوده ---
        self.selection_clipboard = None
        self.floating_buf = None
        self.floating_pos = None
        self.move_dragging = False
        self.move_offset = (0, 0)
        self.move_origin = None
        # --- فاز ۵: قرینه‌سازی زنده (اختیاری، پیش‌فرض خاموش) ---
        # 0=خاموش، 1=عمودی (چپ↔راست)، 2=افقی (بالا↔پایین)، 3=چهارطرفه
        self.symmetry_mode = 0
        # --- فاز ۸: مسیر فایل کتابخانه موتیف‌ها ---
        self.motif_lib_path = motif_library.default_path()
        # --- فاز ۹: مسیر فایل کتابخانه پالت‌ها ---
        self.palette_lib_path = palette_library.default_path()

        self.ref_image = None
        self.stamp_scale = 5.0
        self.stamp_origin = (0, 0)
        self.stamp_dest_origin = (0, 0)

        self.circle_center = None
        self.circle_radius = 0
        self.circle_active = False

        self.curve_pts = []
        self.curve_active = False
        self.dragged_curve_pt = None

        self.pending_text_mask = None
        self.pending_text_content = ""

        self._cached_qimage = None
        self._cache_dirty = True

        self._update_cursor()

    def set_model(self, model: CarpetModel):
        self.model = model
        self._cache_dirty = True
        self.selection_start = None
        self.selection_end = None
        self.has_active_selection = False
        self.selection_mask = None
        self.selection_clipboard = None
        self.floating_buf = None
        self.floating_pos = None
        self.move_dragging = False
        self.move_origin = None
        self.circle_active = False
        self.curve_active = False
        self.pending_text_mask = None
        self.fit_to_screen()
        self.update()

    def set_tool(self, tool: ToolType):
        self.current_tool = tool
        if tool != ToolType.CIRCLE_ARC:
            self.circle_active = False
        if tool != ToolType.BEZIER_CURVE:
            self.curve_active = False
        self._update_cursor()
        self.tool_changed.emit(tool)
        self.update()

    def _update_cursor(self):
        if self.space_pressed:
            self.setCursor(Qt.OpenHandCursor)
            return

        if self.current_tool in (ToolType.HOOK_PEN, ToolType.ERASER, ToolType.STAMP_CLONE):
            self.setCursor(Qt.CrossCursor)
        elif self.current_tool == ToolType.FLOOD_FILL:
            self.setCursor(Qt.PointingHandCursor)
        elif self.current_tool == ToolType.MAGIC_SELECT:
            self.setCursor(Qt.PointingHandCursor)
        elif self.current_tool == ToolType.PICKER:
            self.setCursor(Qt.CrossCursor)
        elif self.current_tool == ToolType.RECT_SELECT:
            self.setCursor(Qt.CrossCursor)
        elif self.current_tool == ToolType.TEXT:
            self.setCursor(Qt.IBeamCursor)
        else:
            self.setCursor(Qt.ArrowCursor)

    def set_pen_size(self, size: int):
        self.pen_size = max(1, int(size))
        self.update()

    def set_active_color(self, color_id: int):
        self.active_color_id = color_id
        self.update()

    def invalidate_cache(self):
        """باطل کردن تصویر ذخیره‌شده بوم — فاز ۵ (بعد از تغییر لایه‌ها)."""
        self._cache_dirty = True

    def set_mask_highlight(self, enabled: bool):
        self.show_mask_highlight = enabled
        self._cache_dirty = True
        self.update()

    def toggle_grid(self, enabled: bool):
        self.show_grid = enabled
        self.update()

    def set_reference_image_data(self, img_np: np.ndarray, scale: float):
        self.ref_image = img_np
        self.stamp_scale = max(0.1, scale)
        if img_np is not None:
            self.stamp_origin = (img_np.shape[1] // 2, img_np.shape[0] // 2)

    def set_pending_text_mask(self, mask: np.ndarray, text: str = ""):
        """ماسک متن آماده‌شده را نگه می‌دارد تا با کلیک بعدی روی بوم درج شود."""
        self.pending_text_mask = mask
        self.pending_text_content = text or ""
        self.set_tool(ToolType.TEXT)

    def fit_to_screen(self):
        if self.model.width == 0 or self.model.height == 0:
            return

        view_w = max(100, self.width() - 80)
        view_h = max(100, self.height() - 80)

        scale_x = view_w / self.model.width
        scale_y = view_h / self.model.height
        self.scale = max(self.min_scale, min(scale_x, scale_y, 40.0))

        total_w = self.model.width * self.scale
        total_h = self.model.height * self.scale
        self.offset_x = (self.width() - total_w) / 2.0
        self.offset_y = (self.height() - total_h) / 2.0

        self.zoom_changed.emit(self.scale * 10.0)
        self.update()

    def screen_to_knot(self, screen_pos: QPointF):
        kx = int(math.floor((screen_pos.x() - self.offset_x) / self.scale))
        ky = int(math.floor((screen_pos.y() - self.offset_y) / self.scale))
        return kx, ky

    def knot_to_screen(self, kx: float, ky: float):
        return self.offset_x + kx * self.scale, self.offset_y + ky * self.scale

    def _update_qimage_cache(self):
        # فاز ۵: نمایش ترکیب لایه‌ها با اعمال شفافیت (opacity)
        self.model.sync_active_mask()
        if hasattr(self.model, "get_display_rgb"):
            rgb_data = self.model.get_display_rgb().copy()
        else:
            rgb_data = self.model.get_rgb_image().copy()

        # --- فاز ۲: کم‌رنگ کردن نواحی قفل‌شده ---
        # حالا دقیقاً همان ماسکی نمایش داده می‌شود که عملیات از آن پیروی
        # می‌کند، پس چیزی که می‌بینید همان چیزی است که ویرایش می‌شود.
        if self.show_mask_highlight:
            guard = getattr(self.model, "guard", None)
            allow = guard.active_mask() if guard is not None else None
            if allow is None:
                # هیچ قفلی فعال نیست؛ به رفتار قدیمی برگرد و فقط
                # رنگ‌های بدون تیک را کم‌رنگ کن
                checked_ids = self.model.get_checked_color_ids()
                blocked = np.isin(self.model.composite_matrix,
                                  list(checked_ids), invert=True)
            else:
                blocked = ~allow
            if blocked.any():
                rgb_data[blocked] = (rgb_data[blocked] * 0.35).astype(np.uint8)

        h, w, _ = rgb_data.shape
        bytes_per_line = 3 * w
        self._cached_qimage = QImage(
            rgb_data.data, w, h, bytes_per_line, QImage.Format_RGB888
        ).copy()
        self._cache_dirty = False

    def paintEvent(self, event: QPaintEvent):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, False)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, False)

        painter.fillRect(self.rect(), QColor("#121216"))

        if self.model.width == 0 or self.model.height == 0:
            return

        if self._cache_dirty or self._cached_qimage is None:
            self._update_qimage_cache()

        carpet_rect = QRectF(
            self.offset_x,
            self.offset_y,
            self.model.width * self.scale,
            self.model.height * self.scale
        )

        painter.fillRect(carpet_rect, QColor(255, 255, 255))
        painter.drawImage(carpet_rect, self._cached_qimage)

        pen_border = QPen(QColor("#4f5b66"), 1)
        painter.setPen(pen_border)
        painter.drawRect(carpet_rect)

        if self.show_grid:
            self._draw_grids(painter, carpet_rect)

        if self.has_active_selection and self.selection_start and self.selection_end:
            self._draw_selection(painter)

        if self.floating_buf is not None and self.floating_pos is not None:
            self._draw_floating(painter)

        if self.symmetry_mode != 0:
            self._draw_symmetry_axes(painter)

        painter.setRenderHint(QPainter.Antialiasing, True)
        if self.circle_active and self.circle_center is not None:
            self._draw_circle_overlay(painter)

        if self.curve_active and len(self.curve_pts) == 4:
            self._draw_curve_overlay(painter)

    def _draw_grids(self, painter: QPainter, carpet_rect: QRectF):
        w = self.model.width
        h = self.model.height
        s = self.scale

        min_kx = max(0, int(math.floor((0 - self.offset_x) / s)))
        max_kx = min(w, int(math.ceil((self.width() - self.offset_x) / s)))
        min_ky = max(0, int(math.floor((0 - self.offset_y) / s)))
        max_ky = min(h, int(math.ceil((self.height() - self.offset_y) / s)))

        if s >= 6.0:
            pen_1 = QPen(QColor(180, 180, 190, 55), 1)
            painter.setPen(pen_1)
            for x in range(min_kx, max_kx + 1):
                if x % 5 != 0:
                    px = self.offset_x + x * s
                    painter.drawLine(QPointF(px, self.offset_y + min_ky * s),
                                     QPointF(px, self.offset_y + max_ky * s))
            for y in range(min_ky, max_ky + 1):
                if y % 5 != 0:
                    py = self.offset_y + y * s
                    painter.drawLine(QPointF(self.offset_x + min_kx * s, py),
                                     QPointF(self.offset_x + max_kx * s, py))

        if self.show_5_grid and s >= 2.5:
            pen_5 = QPen(QColor(80, 140, 240, 110), 1)
            painter.setPen(pen_5)
            for x in range(min_kx - (min_kx % 5), max_kx + 1, 5):
                if x % 10 != 0 and 0 <= x <= w:
                    px = self.offset_x + x * s
                    painter.drawLine(QPointF(px, self.offset_y + min_ky * s),
                                     QPointF(px, self.offset_y + max_ky * s))
            for y in range(min_ky - (min_ky % 5), max_ky + 1, 5):
                if y % 10 != 0 and 0 <= y <= h:
                    py = self.offset_y + y * s
                    painter.drawLine(QPointF(self.offset_x + min_kx * s, py),
                                     QPointF(self.offset_x + max_kx * s, py))

        if self.show_10_grid and s >= 1.0:
            pen_10 = QPen(QColor(240, 70, 70, 180), 1.5)
            painter.setPen(pen_10)
            for x in range(min_kx - (min_kx % 10), max_kx + 1, 10):
                if 0 <= x <= w:
                    px = self.offset_x + x * s
                    painter.drawLine(QPointF(px, self.offset_y + min_ky * s),
                                     QPointF(px, self.offset_y + max_ky * s))
            for y in range(min_ky - (min_ky % 10), max_ky + 1, 10):
                if 0 <= y <= h:
                    py = self.offset_y + y * s
                    painter.drawLine(QPointF(self.offset_x + min_kx * s, py),
                                     QPointF(self.offset_x + max_kx * s, py))

    def _draw_selection(self, painter: QPainter):
        sx = min(self.selection_start[0], self.selection_end[0])
        sy = min(self.selection_start[1], self.selection_end[1])
        ex = max(self.selection_start[0], self.selection_end[0]) + 1
        ey = max(self.selection_start[1], self.selection_end[1]) + 1

        rect_screen = QRectF(
            self.offset_x + sx * self.scale,
            self.offset_y + sy * self.scale,
            (ex - sx) * self.scale,
            (ey - sy) * self.scale
        )

        pen_dash = QPen(QColor(255, 215, 0), 1.5, Qt.DashLine)
        painter.setPen(pen_dash)
        painter.setBrush(QBrush(QColor(255, 215, 0, 35)))
        painter.drawRect(rect_screen)
        if self.selection_mask is not None:
            r = self.selection_rect()
            if r is not None:
                sub = self.selection_mask[r[1]:r[3] + 1, r[0]:r[2] + 1]
                mh, mw = sub.shape
                overlay = np.zeros((mh, mw, 4), dtype=np.uint8)
                overlay[sub] = (255, 215, 0, 110)
                img = QImage(overlay.data, mw, mh, 4 * mw,
                             QImage.Format_RGBA8888).copy()
                painter.drawImage(
                    QRectF(self.offset_x + r[0] * self.scale,
                           self.offset_y + r[1] * self.scale,
                           mw * self.scale, mh * self.scale), img)

    def _draw_circle_overlay(self, painter: QPainter):
        cx, cy = self.circle_center
        scx, scy = self.knot_to_screen(cx + 0.5, cy + 0.5)
        s_radius = self.circle_radius * self.scale

        pen_c = QPen(QColor(0, 255, 200), max(1.5, self.pen_size * self.scale * 0.4))
        painter.setPen(pen_c)
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QPointF(scx, scy), s_radius, s_radius)

        painter.setBrush(QBrush(QColor(0, 255, 200)))
        painter.drawEllipse(QPointF(scx, scy), 4, 4)

    def _draw_curve_overlay(self, painter: QPainter):
        pts_screen = [self.knot_to_screen(p[0] + 0.5, p[1] + 0.5) for p in self.curve_pts]

        pen_line = QPen(QColor(255, 100, 200, 150), 1, Qt.DashLine)
        painter.setPen(pen_line)
        painter.drawLine(QPointF(*pts_screen[0]), QPointF(*pts_screen[1]))
        painter.drawLine(QPointF(*pts_screen[2]), QPointF(*pts_screen[3]))

        path = QPainterPath()
        path.moveTo(QPointF(*pts_screen[0]))
        path.cubicTo(
            QPointF(*pts_screen[1]),
            QPointF(*pts_screen[2]),
            QPointF(*pts_screen[3])
        )
        pen_curve = QPen(QColor(255, 100, 200), max(1.5, self.pen_size * self.scale * 0.4))
        painter.setPen(pen_curve)
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)

        for i, (sx, sy) in enumerate(pts_screen):
            painter.setPen(QPen(QColor(255, 255, 255), 1))
            painter.setBrush(QBrush(QColor(255, 50, 100) if i in (0, 3) else QColor(50, 200, 255)))
            painter.drawEllipse(QPointF(sx, sy), 5, 5)

    def wheelEvent(self, event: QWheelEvent):
        delta = event.angleDelta().y()
        if delta == 0:
            return

        factor = 1.15 if delta > 0 else (1.0 / 1.15)
        old_scale = self.scale
        new_scale = max(self.min_scale, min(self.max_scale, old_scale * factor))

        if old_scale != new_scale:
            mouse_pos = event.position()
            self.offset_x = mouse_pos.x() - (mouse_pos.x() - self.offset_x) * (new_scale / old_scale)
            self.offset_y = mouse_pos.y() - (mouse_pos.y() - self.offset_y) * (new_scale / old_scale)
            self.scale = new_scale
            self.zoom_changed.emit(self.scale * 10.0)
            self.update()

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MiddleButton or (event.button() == Qt.LeftButton and self.space_pressed):
            self.is_panning = True
            self.last_mouse_pos = event.position()
            self.setCursor(Qt.ClosedHandCursor)
            return

        pos = event.position()
        kx, ky = self.screen_to_knot(pos)

        if event.button() == Qt.LeftButton:
            # ۱. قطره‌چکان (Picker)
            if self.current_tool == ToolType.PICKER:
                if 0 <= kx < self.model.width and 0 <= ky < self.model.height:
                    picked_id = self.model.get_knot(kx, ky)
                    self.active_color_id = picked_id
                    self.color_picked.emit(picked_id)
                    self.set_tool(ToolType.HOOK_PEN)
                return

            # ۲. سطل رنگ (Flood Fill)
            if self.current_tool == ToolType.FLOOD_FILL:
                if 0 <= kx < self.model.width and 0 <= ky < self.model.height:
                    self.model.flood_fill(kx, ky, self.active_color_id)
                    self._cache_dirty = True
                    self.model_updated.emit()
                    self.history_changed.emit()
                    self.update()
                return

            # ۳/۵. عصای جادویی (Magic Wand) — Shift=افزودن، Alt=کم‌کردن
            if self.current_tool == ToolType.MAGIC_SELECT:
                if 0 <= kx < self.model.width and 0 <= ky < self.model.height:
                    mods = event.modifiers()
                    if mods & Qt.ShiftModifier:
                        mode = "add"
                    elif mods & Qt.AltModifier:
                        mode = "remove"
                    else:
                        mode = "set"
                    self.magic_select_at(kx, ky, mode)
                return

            # ۳. درج متن
            if self.current_tool == ToolType.TEXT:
                if 0 <= kx < self.model.width and 0 <= ky < self.model.height:
                    self._bake_text_at(kx, ky)
                return

            # ۴. انتخاب مستطیلی (فاز ۳: کلیک داخل محدوده = شروع جابه‌جایی)
            if self.current_tool == ToolType.RECT_SELECT:
                if self.point_in_selection(kx, ky) and not self.move_dragging:
                    r = self.selection_rect()
                    self.move_dragging = True
                    self.move_origin = r
                    self.move_offset = (kx - r[0], ky - r[1])
                    self.floating_buf = self.model.matrix[r[1]:r[3] + 1, r[0]:r[2] + 1].copy()
                    self.floating_pos = (r[0], r[1])
                    self.update()
                    return
                self.move_dragging = False
                self.floating_buf = None
                self.floating_pos = None
                self.move_origin = None
                self.selection_start = (kx, ky)
                self.selection_end = (kx, ky)
                self.has_active_selection = True
                self.update()
                return

            # ۵. دایره و کمان
            if self.current_tool == ToolType.CIRCLE_ARC:
                if not self.circle_active:
                    self.circle_center = (kx, ky)
                    self.circle_radius = 2
                    self.circle_active = True
                else:
                    self.circle_radius = max(1, int(np.hypot(kx - self.circle_center[0], ky - self.circle_center[1])))
                self.update()
                return

            # ۶. منحنی بزیه
            if self.current_tool == ToolType.BEZIER_CURVE:
                if not self.curve_active:
                    self.curve_pts = [[kx, ky], [kx + 10, ky - 10], [kx + 20, ky - 10], [kx + 30, ky]]
                    self.curve_active = True
                else:
                    for i, p in enumerate(self.curve_pts):
                        if abs(p[0] - kx) <= 3 and abs(p[1] - ky) <= 3:
                            self.dragged_curve_pt = i
                            break
                self.update()
                return

            # ۷. قلم استمپ
            if self.current_tool == ToolType.STAMP_CLONE:
                if self.ref_image is None:
                    QMessageBox.warning(self, "تصویر راهنما", "لطفاً ابتدا از پنل سمت راست یک 'تصویر راهنما' بارگذاری کنید.")
                    return
                self.stamp_dest_origin = (kx, ky)
                self.is_drawing = True
                self.last_draw_knot = (kx, ky)
                self.commit_history("قلم استمپ")
                self._apply_stamp_at(kx, ky)
                return

            # ۸. قلاب بافت و پاک‌کن
            if self.current_tool in (ToolType.HOOK_PEN, ToolType.ERASER):
                self.is_drawing = True
                self.last_draw_knot = (kx, ky)
                self.commit_history("طراحی با قلم" if self.current_tool == ToolType.HOOK_PEN else "پاک‌کن")
                color_to_apply = self.active_color_id if self.current_tool == ToolType.HOOK_PEN else 0
                self._apply_brush_at(kx, ky, color_to_apply)

    def mouseMoveEvent(self, event: QMouseEvent):
        pos = event.position()

        if self.is_panning:
            diff = pos - self.last_mouse_pos
            self.offset_x += diff.x()
            self.offset_y += diff.y()
            self.last_mouse_pos = pos
            self.update()
            return

        kx, ky = self.screen_to_knot(pos)
        color_id = self.model.get_knot(kx, ky) if (0 <= kx < self.model.width and 0 <= ky < self.model.height) else -1
        self.cursor_position_changed.emit(kx, ky, color_id)

        if self.move_dragging and (event.buttons() & Qt.LeftButton):
            self.floating_pos = (kx - self.move_offset[0], ky - self.move_offset[1])
            self.update()
            return

        if self.current_tool == ToolType.RECT_SELECT and self.has_active_selection and (event.buttons() & Qt.LeftButton):
            self.selection_end = (kx, ky)
            self.update()
            return

        if self.current_tool == ToolType.CIRCLE_ARC and self.circle_active and (event.buttons() & Qt.LeftButton):
            cx, cy = self.circle_center
            self.circle_radius = max(1, int(np.hypot(kx - cx, ky - cy)))
            self.update()
            return

        if self.current_tool == ToolType.BEZIER_CURVE and self.curve_active and self.dragged_curve_pt is not None:
            self.curve_pts[self.dragged_curve_pt] = [kx, ky]
            self.update()
            return

        if self.current_tool == ToolType.STAMP_CLONE and self.is_drawing and (event.buttons() & Qt.LeftButton):
            if self.last_draw_knot:
                self._draw_stamp_line(self.last_draw_knot[0], self.last_draw_knot[1], kx, ky)
            else:
                self._apply_stamp_at(kx, ky)
            self.last_draw_knot = (kx, ky)
            return

        if self.is_drawing and (event.buttons() & Qt.LeftButton):
            color_to_apply = self.active_color_id if self.current_tool == ToolType.HOOK_PEN else 0
            if self.last_draw_knot:
                self._draw_brush_line(self.last_draw_knot[0], self.last_draw_knot[1], kx, ky, color_to_apply)
            else:
                self._apply_brush_at(kx, ky, color_to_apply)
            self.last_draw_knot = (kx, ky)

    def mouseReleaseEvent(self, event: QMouseEvent):
        if event.button() == Qt.MiddleButton or (event.button() == Qt.LeftButton and self.is_panning):
            self.is_panning = False
            self._update_cursor()

        if event.button() == Qt.LeftButton:
            if self.move_dragging:
                self._finish_move()
            elif self.current_tool == ToolType.RECT_SELECT and self.has_active_selection:
                self.sync_guard_region()   # فاز ۲
                self._hint("⬚ محدوده انتخاب شد — راست‌کلیک: برش/کپی/چرخش/گزارش | درگ داخل محدوده: جابه‌جایی")
            self.is_drawing = False
            self.last_draw_knot = None
            self.dragged_curve_pt = None

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            if self.circle_active:
                self.bake_circle()
            elif self.curve_active:
                self.bake_curve()

    def _build_selection_menu(self) -> QMenu:
        """ساخت منوی راست‌کلیک محدوده (جدا از نمایش، برای تست‌پذیری)."""
        menu = QMenu(self)
        menu.setLayoutDirection(Qt.RightToLeft)
        menu.addAction("🎨 رنگ‌آمیزی محدوده (Shift+F5)", self.fill_selection_with_active_color)
        menu.addSeparator()
        menu.addAction("✂️ برش (Ctrl+X)", self.cut_selection_to_buffer)
        menu.addAction("📋 کپی (Ctrl+C)", self.copy_selection_to_buffer)
        menu.addAction("📌 چسباندن (Ctrl+V)", self.paste_buffer_at_selection_or_center)
        menu.addAction("🗑️ حذف (Delete)", self.delete_selection)
        menu.addSeparator()
        menu.addAction("🔃 چرخش ۹۰ درجه ساعتگرد", lambda: self.rotate_selection(1))
        menu.addAction("🔄 چرخش ۹۰ درجه پادساعتگرد", lambda: self.rotate_selection(3))
        menu.addAction("⤵️ چرخش ۱۸۰ درجه", lambda: self.rotate_selection(2))
        menu.addAction("↔️ آینه افقی", lambda: self.flip_selection(True))
        menu.addAction("↕️ آینه عمودی", lambda: self.flip_selection(False))
        menu.addAction("📐 تغییر اندازه محدوده...", self.open_selection_resize)
        menu.addAction("🔲 تکرار موتیف...", self.open_repeat_motif)
        menu.addAction("📚 ذخیره در کتابخانه موتیف...", self.save_selection_to_library)
        menu.addSeparator()
        menu.addAction("📊 گزارش محدوده...", self.open_selection_report)
        menu.addAction("✖️ لغو انتخاب (Esc)", self.clear_selection)
        return menu

    def contextMenuEvent(self, event):
        if not self.has_active_selection or self.selection_rect() is None:
            return
        menu = self._build_selection_menu()
        menu.exec(event.globalPos())

    def _draw_brush_line(self, x0: int, y0: int, x1: int, y1: int, color_id: int):
        """رسم پیوسته و بدون پرش خط براش با الگوریتم برزنهام (Bresenham)"""
        dx = abs(x1 - x0)
        dy = abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy

        while True:
            self._apply_brush_at(x0, y0, color_id)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x0 += sx
            if e2 < dx:
                err += dx
                y0 += sy

    def _draw_stamp_line(self, x0: int, y0: int, x1: int, y1: int):
        dx = abs(x1 - x0)
        dy = abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy

        while True:
            self._apply_stamp_at(x0, y0)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x0 += sx
            if e2 < dx:
                err += dx
                y0 += sy

    def set_symmetry_mode(self, mode: int):
        """تنظیم حالت قرینه زنده: 0=خاموش، 1=عمودی، 2=افقی، 3=چهارطرفه."""
        self.symmetry_mode = mode if mode in (0, 1, 2, 3) else 0
        self.update()

    def _sym_centers(self, kx: int, ky: int):
        """مراکز قرینه نقطه (kx, ky) نسبت به محورهای وسط بوم (بدون تکرار، داخل بوم)."""
        w, h = self.model.width, self.model.height
        pts = [(kx, ky)]
        if self.symmetry_mode in (1, 3):
            pts.append((w - 1 - kx, ky))
        if self.symmetry_mode in (2, 3):
            pts.append((kx, h - 1 - ky))
        if self.symmetry_mode == 3:
            pts.append((w - 1 - kx, h - 1 - ky))
        seen = set()
        out = []
        for px, py in pts:
            if 0 <= px < w and 0 <= py < h and (px, py) not in seen:
                seen.add((px, py))
                out.append((px, py))
        return out

    def _draw_symmetry_axes(self, painter):
        """خط‌چین محورهای قرینه وسط بوم (فقط وقتی قرینه روشن است)."""
        pen = QPen(QColor(0, 220, 255, 200), 1.5, Qt.DashLine)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        w, h = self.model.width, self.model.height
        if self.symmetry_mode in (1, 3):
            x = self.offset_x + w * self.scale / 2.0
            painter.drawLine(QPointF(x, self.offset_y),
                             QPointF(x, self.offset_y + h * self.scale))
        if self.symmetry_mode in (2, 3):
            y = self.offset_y + h * self.scale / 2.0
            painter.drawLine(QPointF(self.offset_x, y),
                             QPointF(self.offset_x + w * self.scale, y)) 

    def _apply_brush_at(self, kx: int, ky: int, color_id: int):
        radius = self.pen_size // 2
        changed = False

        for cx, cy in self._sym_centers(kx, ky):
            for dy in range(-radius, radius + (self.pen_size % 2)):
                for dx in range(-radius, radius + (self.pen_size % 2)):
                    tx, ty = cx + dx, cy + dy
                    if 0 <= tx < self.model.width and 0 <= ty < self.model.height:
                        if self.model.get_knot(tx, ty) != color_id:
                            self.model.set_knot(tx, ty, color_id)
                            changed = True

        if changed:
            self._cache_dirty = True
            self.model_updated.emit()
            self.update()

    def _apply_stamp_at(self, kx: int, ky: int):
        if self.ref_image is None:
            return

        ref_h, ref_w, _ = self.ref_image.shape
        dx = kx - self.stamp_dest_origin[0]
        dy = ky - self.stamp_dest_origin[1]

        rx = int(self.stamp_origin[0] + dx * self.stamp_scale)
        ry = int(self.stamp_origin[1] + dy * self.stamp_scale)

        radius = self.pen_size // 2
        changed = False

        checked_palette = [p for p in self.model.palette if p.get("checked", True)]
        if not checked_palette:
            checked_palette = self.model.palette

        pal_rgbs = np.array([p["rgb"] for p in checked_palette], dtype=float)
        pal_ids = [p["id"] for p in checked_palette]

        for sdy in range(-radius, radius + (self.pen_size % 2)):
            for sdx in range(-radius, radius + (self.pen_size % 2)):
                tx, ty = kx + sdx, ky + sdy
                irx = rx + int(sdx * self.stamp_scale)
                iry = ry + int(sdy * self.stamp_scale)

                if 0 <= tx < self.model.width and 0 <= ty < self.model.height:
                    if 0 <= irx < ref_w and 0 <= iry < ref_h:
                        sample_rgb = self.ref_image[iry, irx].astype(float)
                        dists = np.sum((pal_rgbs - sample_rgb) ** 2, axis=1)
                        best_color_id = pal_ids[np.argmin(dists)]

                        if self.model.get_knot(tx, ty) != best_color_id:
                            self.model.set_knot(tx, ty, best_color_id)
                            changed = True

        if changed:
            self._cache_dirty = True
            self.model_updated.emit()
            self.update()

    def _bake_text_at(self, start_kx: int, start_ky: int):
        if self.pending_text_mask is None:
            return

        label = "درج متن و کتیبه"
        if getattr(self, "pending_text_content", ""):
            label = f"درج متن «{self.pending_text_content}»"
        mask = np.asarray(self.pending_text_mask, dtype=bool)
        th, tw = mask.shape
        H, W = self.model.height, self.model.width

        x0, y0 = max(0, start_kx), max(0, start_ky)
        x1, y1 = min(W - 1, start_kx + tw - 1), min(H - 1, start_ky + th - 1)

        if x1 >= x0 and y1 >= y0:
            sub = mask[y0 - start_ky:y1 - start_ky + 1, x0 - start_kx:x1 - start_kx + 1]
            target = np.zeros(self.model.matrix.shape, dtype=bool)
            target[y0:y1 + 1, x0:x1 + 1] = sub
            if self.model.guard.preview_write_mask(target, self.active_color_id):
                self.commit_history(label)
                self.model.guard.write_masked(target, self.active_color_id)

        self.pending_text_mask = None
        self.pending_text_content = ""
        self._cache_dirty = True
        self.model_updated.emit()
        self.history_changed.emit()
        self.set_tool(ToolType.HOOK_PEN)
        self.update()

    def bake_circle(self):
        if not self.circle_active or self.circle_center is None:
            return

        self.commit_history("رسم دایره")
        cx, cy = self.circle_center
        r = self.circle_radius
        thickness = self.pen_size

        for deg in range(0, 360):
            rad = math.radians(deg)
            for t in range(thickness):
                cur_r = r + (t - thickness // 2)
                kx = int(round(cx + cur_r * math.cos(rad)))
                ky = int(round(cy + cur_r * math.sin(rad)))
                if 0 <= kx < self.model.width and 0 <= ky < self.model.height:
                    self.model.set_knot(kx, ky, self.active_color_id)

        self.circle_active = False
        self._cache_dirty = True
        self.model_updated.emit()
        self.update()

    def bake_curve(self):
        if not self.curve_active or len(self.curve_pts) != 4:
            return

        self.commit_history("رسم منحنی بزیه")
        p0, p1, p2, p3 = [np.array(p, dtype=float) for p in self.curve_pts]
        thickness = self.pen_size

        steps = int(np.hypot(p3[0] - p0[0], p3[1] - p0[1]) * 4) + 50
        for i in range(steps + 1):
            t = i / steps
            pt = ((1 - t) ** 3) * p0 + 3 * ((1 - t) ** 2) * t * p1 + 3 * (1 - t) * (t ** 2) * p2 + (t ** 3) * p3
            kx, ky = int(round(pt[0])), int(round(pt[1]))
            radius = thickness // 2
            for dy in range(-radius, radius + (thickness % 2)):
                for dx in range(-radius, radius + (thickness % 2)):
                    tx, ty = kx + dx, ky + dy
                    if 0 <= tx < self.model.width and 0 <= ty < self.model.height:
                        self.model.set_knot(tx, ty, self.active_color_id)

        self.curve_active = False
        self._cache_dirty = True
        self.model_updated.emit()
        self.update()

    def undo(self):
        if self.model.history.undo(self.model):
            self._cache_dirty = True
            self.history_changed.emit()
            self.model_updated.emit()
            self.update()

    def redo(self):
        if self.model.history.redo(self.model):
            self._cache_dirty = True
            self.history_changed.emit()
            self.model_updated.emit()
            self.update()

    # =================================================================
    # فاز ۲: همگام‌سازی محدوده انتخابی با نگهبان ماسک
    # =================================================================
    def sync_guard_region(self):
        """محدوده انتخابی فعلی را به نگهبان ماسک مدل اطلاع می‌دهد.

        هر بار که انتخاب عوض می‌شود این تابع صدا زده می‌شود تا قفل
        «فقط داخل محدوده» همیشه با چیزی که کاربر می‌بیند یکی باشد.
        """
        guard = getattr(self.model, "guard", None)
        if guard is None:
            return

        if not self.has_active_selection:
            guard.clear_region()
        elif self.selection_mask is not None:
            guard.set_region_mask(self.selection_mask)
        else:
            r = self.selection_rect()
            if r is None:
                guard.clear_region()
            else:
                guard.set_region_rect(r[0], r[1], r[2], r[3])

        self.guard_changed.emit()

    def select_knots_of_color(self, color_id: int) -> bool:
        """انتخاب همه گره‌های یک رنگ روی نقشه به‌عنوان محدوده فعال — فاز ۲.

        این کار «انتخاب بر اساس رنگ» است: بعد از آن می‌توانید همان گره‌ها
        را کپی، حذف، جابه‌جا یا رنگ‌آمیزی کنید.
        """
        mask = (self.model.matrix == color_id)
        if not mask.any():
            self._hint("⚠️ این رنگ در هیچ گره‌ای از نقشه به کار نرفته است.")
            return False

        self.selection_mask = mask
        ys, xs = np.where(mask)
        self.selection_start = (int(xs.min()), int(ys.min()))
        self.selection_end = (int(xs.max()), int(ys.max()))
        self.has_active_selection = True
        self.sync_guard_region()

        p = self.model.get_color_by_id(color_id)
        name = p.get("name", "") if p else str(color_id)
        self._hint(f"⬚ {int(mask.sum()):,} گره از رنگ «{name}» انتخاب شد.")
        self.update()
        return True

    def set_lock_to_selection(self, enabled: bool):
        """روشن/خاموش کردن قفل «ویرایش فقط داخل محدوده انتخابی»."""
        self.model.guard.lock_to_selection = bool(enabled)
        self.sync_guard_region()
        self._hint(self.model.guard.describe())

    def set_lock_to_checked_colors(self, enabled: bool):
        """روشن/خاموش کردن قفل «ویرایش فقط روی رنگ‌های تیک‌خورده»."""
        self.model.guard.lock_to_checked_colors = bool(enabled)
        self.guard_changed.emit()
        self._hint(self.model.guard.describe())
        self.update()

    def guard_status_text(self) -> str:
        return self.model.guard.describe()

    def commit_history(self, label: str):
        """ثبت یک قدم نام‌دار در تاریخچه — دقیقاً قبل از اعمال تغییر صدا زده می‌شود."""
        self.model.history.do(self.model, label)
        self.history_changed.emit()

    def jump_to_history(self, index: int) -> bool:
        """پرش مستقیم به قدم مشخصی از تاریخچه."""
        if self.model.history.jump_to(self.model, index):
            self._cache_dirty = True
            self.history_changed.emit()
            self.model_updated.emit()
            self.update()
            return True
        return False

    def clear_history(self):
        """پاک‌سازی تاریخچه و نگه‌داشتن فقط وضعیت فعلی."""
        self.model.history.clear(self.model, "وضعیت فعلی")
        self.history_changed.emit()
        self.update()

    # ================== فاز ۳: عملیات پیشرفته محدوده ==================

    def selection_rect(self):
        """مستطیل نرمال و محدودشده انتخاب: (sx, sy, ex, ey) شامل مرزها."""
        if not self.has_active_selection or not self.selection_start or not self.selection_end:
            return None
        sx = max(0, min(self.selection_start[0], self.selection_end[0]))
        sy = max(0, min(self.selection_start[1], self.selection_end[1]))
        ex = min(self.model.width - 1, max(self.selection_start[0], self.selection_end[0]))
        ey = min(self.model.height - 1, max(self.selection_start[1], self.selection_end[1]))
        if ex < sx or ey < sy:
            return None
        return (sx, sy, ex, ey)

    def selection_size(self):
        r = self.selection_rect()
        if not r:
            return (0, 0)
        return (r[2] - r[0] + 1, r[3] - r[1] + 1)

    def point_in_selection(self, kx: int, ky: int) -> bool:
        r = self.selection_rect()
        if not r:
            return False
        if not (r[0] <= kx <= r[2] and r[1] <= ky <= r[3]):
            return False
        if self.selection_mask is not None:
            try:
                return bool(self.selection_mask[ky, kx])
            except IndexError:
                return False
        return True

    def _hint(self, text: str):
        try:
            sb = self.window().statusBar()
            if sb is not None:
                sb.showMessage(text, 5000)
        except Exception:
            pass

    def _rect_mask(self, rect):
        """ساخت ماسک سراسری از مستطیل شامل مرزها."""
        mask = np.zeros(self.model.matrix.shape, dtype=bool)
        if rect is None:
            return mask
        x0, y0, x1, y1 = rect
        x0, x1 = max(0, x0), min(self.model.width - 1, x1)
        y0, y1 = max(0, y0), min(self.model.height - 1, y1)
        if x1 >= x0 and y1 >= y0:
            mask[y0:y1 + 1, x0:x1 + 1] = True
        return mask

    def _global_mask_from_local(self, local_mask, x: int, y: int):
        """قرار دادن ماسک محلی روی بوم با برش لبه‌ها."""
        local_mask = np.asarray(local_mask, dtype=bool)
        full = np.zeros(self.model.matrix.shape, dtype=bool)
        h, w = local_mask.shape
        x0, y0 = max(0, int(x)), max(0, int(y))
        x1, y1 = min(self.model.width, int(x) + w), min(self.model.height, int(y) + h)
        if x1 <= x0 or y1 <= y0:
            return full
        sx0, sy0 = x0 - int(x), y0 - int(y)
        full[y0:y1, x0:x1] = local_mask[sy0:sy0 + y1 - y0,
                                         sx0:sx0 + x1 - x0]
        return full

    def _centered_position(self, shape, cx: float, cy: float):
        """محاسبه مبدأ چسباندن بافر در مرکز، بدون اعمال تغییر."""
        h, w = shape[:2]
        tx = int(round(cx - w / 2.0))
        ty = int(round(cy - h / 2.0))
        if w <= self.model.width:
            tx = min(max(tx, 0), self.model.width - w)
        if h <= self.model.height:
            ty = min(max(ty, 0), self.model.height - h)
        return tx, ty

    def copy_selection_to_buffer(self) -> bool:
        r = self.selection_rect()
        if not r:
            self._hint("⚠️ محدوده فعالی وجود ندارد.")
            return False
        self.selection_clipboard = self.model.matrix[r[1]:r[3] + 1, r[0]:r[2] + 1].copy()
        w, h = r[2] - r[0] + 1, r[3] - r[1] + 1
        self._hint(f"📋 محدوده کپی شد ({w}×{h} گره) — با Ctrl+V یا راست‌کلیک بچسبانید.")
        return True

    def cut_selection_to_buffer(self) -> bool:
        if not self.copy_selection_to_buffer():
            return False
        r = self.selection_rect()
        target = (self.selection_mask.copy() if self.selection_mask is not None
                  else self._rect_mask(r))
        if self.model.guard.preview_write_mask(target, 0) == 0:
            self._hint("🔒 محدوده انتخابی قابل برش نیست؛ قفل ویرایش یا محدوده کاری را بررسی کنید.")
            return False
        self.commit_history("برش محدوده انتخابی")
        self.model.guard.write_masked(target, 0)
        self._cache_dirty = True
        self.model_updated.emit()
        self.update()
        return True

    def delete_selection(self):
        r = self.selection_rect()
        if not r:
            return
        target = (self.selection_mask.copy() if self.selection_mask is not None
                  else self._rect_mask(r))
        if self.model.guard.preview_write_mask(target, 0) == 0:
            self._hint("🔒 محدوده انتخابی قابل حذف نیست؛ قفل ویرایش یا محدوده کاری را بررسی کنید.")
            return
        self.commit_history("حذف محدوده انتخابی")
        self.model.guard.write_masked(target, 0)
        self._cache_dirty = True
        self.model_updated.emit()
        self.update()

    def _blit_top_left(self, buf, tx: int, ty: int):
        """چسباندن بافر با گوشه بالا-چپ (tx, ty) همراه برش لبه‌ها. محدوده نوشته‌شده یا None."""
        bh, bw = buf.shape
        x0, y0 = max(0, tx), max(0, ty)
        x1 = min(self.model.width - 1, tx + bw - 1)
        y1 = min(self.model.height - 1, ty + bh - 1)
        if x1 < x0 or y1 < y0:
            return None
        written = self.model.guard.write_region(tx, ty, buf)
        return (x0, y0, x1, y1) if written else None

    def _blit_centered(self, buf, cx: float, cy: float):
        """چسباندن بافر روی مرکز (cx, cy)؛ اگر جا شود کامل داخل بوم می‌ماند وگرنه برش می‌خورد."""
        bh, bw = buf.shape
        tx = int(round(cx - bw / 2.0))
        ty = int(round(cy - bh / 2.0))
        if bw <= self.model.width:
            tx = min(max(tx, 0), self.model.width - bw)
        if bh <= self.model.height:
            ty = min(max(ty, 0), self.model.height - bh)
        return self._blit_top_left(buf, tx, ty)

    def paste_buffer_at_selection_or_center(self):
        if self.selection_clipboard is None:
            self._hint("⚠️ حافظه محدوده خالی است — ابتدا کپی (Ctrl+C) یا برش (Ctrl+X) کنید.")
            return
        r = self.selection_rect()
        if r:
            tx, ty = r[0], r[1]
        else:
            bh, bw = self.selection_clipboard.shape
            tx = max(0, (self.model.width - bw) // 2)
            ty = max(0, (self.model.height - bh) // 2)
        self.commit_history("چسباندن محدوده")
        self.selection_mask = None
        placed = self._blit_top_left(self.selection_clipboard, tx, ty)
        if placed:
            self.selection_start = (placed[0], placed[1])
            self.selection_end = (placed[2], placed[3])
            self.has_active_selection = True
            self.sync_guard_region()
            bw = placed[2] - placed[0] + 1
            bh = placed[3] - placed[1] + 1
            self._hint(f"📌 چسبانده شد ({bw}×{bh} گره).")
        self._cache_dirty = True
        self.model_updated.emit()
        self.update()

    def rotate_selection(self, times_cw: int = 1):
        r = self.selection_rect()
        if not r:
            self._hint("⚠️ محدوده فعالی وجود ندارد.")
            return
        x0, y0, x1, y1 = r
        buf = self.model.matrix[y0:y1 + 1, x0:x1 + 1].copy()
        local_mask = (self.selection_mask[y0:y1 + 1, x0:x1 + 1].copy()
                      if self.selection_mask is not None
                      else np.ones(buf.shape, dtype=bool))
        k = {1: 3, 2: 2, 3: 1}.get(times_cw, 3)
        rotated = np.rot90(buf, k=k)
        rotated_mask = np.rot90(local_mask, k=k).copy()
        source_mask = self._global_mask_from_local(local_mask, x0, y0)
        cx = (x0 + x1) / 2.0
        cy = (y0 + y1) / 2.0
        tx, ty = self._centered_position(rotated.shape, cx, cy)
        destination_mask = self._global_mask_from_local(rotated_mask, tx, ty)
        if (not self.model.guard.allows_mask(source_mask)
                or not self.model.guard.allows_mask(destination_mask)):
            self._hint("🔒 چرخش انجام نشد؛ بخشی از مبدأ یا مقصد خارج از محدوده مجاز است.")
            return
        if (self.model.guard.preview_write_mask(source_mask, 0) == 0
                and self.model.guard.preview_write_region(tx, ty, rotated, rotated_mask) == 0):
            return
        self.commit_history("چرخش محدوده انتخابی")
        self.model.guard.write_masked(source_mask, 0)
        placed = self.model.guard.write_region(tx, ty, rotated, rotated_mask)
        if placed:
            ys, xs = np.where(destination_mask)
            if ys.size:
                self.selection_start = (int(xs.min()), int(ys.min()))
                self.selection_end = (int(xs.max()), int(ys.max()))
                self.selection_mask = destination_mask
                self.sync_guard_region()
        self._cache_dirty = True
        self.model_updated.emit()
        self.update()
        self._hint("🔃 محدوده چرخید.")

    def flip_selection(self, horizontal: bool = True):
        r = self.selection_rect()
        if not r:
            self._hint("⚠️ محدوده فعالی وجود ندارد.")
            return
        x0, y0, x1, y1 = r
        buf = self.model.matrix[y0:y1 + 1, x0:x1 + 1].copy()
        local_mask = (self.selection_mask[y0:y1 + 1, x0:x1 + 1].copy()
                      if self.selection_mask is not None
                      else np.ones(buf.shape, dtype=bool))
        flipped = np.fliplr(buf) if horizontal else np.flipud(buf)
        flipped_mask = np.fliplr(local_mask) if horizontal else np.flipud(local_mask)
        source_mask = self._global_mask_from_local(local_mask, x0, y0)
        destination_mask = self._global_mask_from_local(flipped_mask, x0, y0)
        if (not self.model.guard.allows_mask(source_mask)
                or not self.model.guard.allows_mask(destination_mask)):
            self._hint("🔒 آینه‌سازی انجام نشد؛ مبدأ یا مقصد خارج از محدوده مجاز است.")
            return
        if self.model.guard.preview_write_region(x0, y0, flipped, flipped_mask) <= 0:
            self._hint("🔒 آینه‌سازی در محدوده مجاز تغییری ایجاد نمی‌کند.")
            return
        self.commit_history("آینه محدوده انتخابی")
        self.model.guard.write_region(x0, y0, flipped, flipped_mask)
        self.selection_mask = self._global_mask_from_local(flipped_mask, x0, y0)
        self.sync_guard_region()
        self._cache_dirty = True
        self.model_updated.emit()
        self.update()
        self._hint("↔️ آینه شد." if horizontal else "↕️ آینه شد.")

    def open_selection_resize(self):
        r = self.selection_rect()
        if not r:
            self._hint("⚠️ محدوده فعالی وجود ندارد.")
            return
        w, h = r[2] - r[0] + 1, r[3] - r[1] + 1
        dlg = SelectionResizeDialog(w, h, self.model.width, self.model.height, self)
        if dlg.exec():
            self.resize_selection(*dlg.get_size())

    def resize_selection(self, new_w: int, new_h: int):
        r = self.selection_rect()
        if not r:
            return
        new_w = max(1, min(int(new_w), self.model.width))
        new_h = max(1, min(int(new_h), self.model.height))
        x0, y0, x1, y1 = r
        buf = self.model.matrix[y0:y1 + 1, x0:x1 + 1].copy()
        local_mask = (self.selection_mask[y0:y1 + 1, x0:x1 + 1].copy()
                      if self.selection_mask is not None
                      else np.ones(buf.shape, dtype=bool))
        resized = cv2.resize(buf, (new_w, new_h), interpolation=cv2.INTER_NEAREST)
        resized_mask = cv2.resize(local_mask.astype(np.uint8),
                                  (new_w, new_h), interpolation=cv2.INTER_NEAREST).astype(bool)
        source_mask = self._global_mask_from_local(local_mask, x0, y0)
        cx = (x0 + x1) / 2.0
        cy = (y0 + y1) / 2.0
        tx, ty = self._centered_position(resized.shape, cx, cy)
        destination_mask = self._global_mask_from_local(resized_mask, tx, ty)
        if (not self.model.guard.allows_mask(source_mask)
                or not self.model.guard.allows_mask(destination_mask)):
            self._hint("🔒 تغییر اندازه انجام نشد؛ بخشی از مبدأ یا مقصد خارج از محدوده مجاز است.")
            return
        if (self.model.guard.preview_write_mask(source_mask, 0) == 0
                and self.model.guard.preview_write_region(tx, ty, resized, resized_mask) == 0):
            return
        self.commit_history("تغییر اندازه محدوده")
        self.model.guard.write_masked(source_mask, 0)
        self.model.guard.write_region(tx, ty, resized, resized_mask)
        ys, xs = np.where(destination_mask)
        if ys.size:
            self.selection_start = (int(xs.min()), int(ys.min()))
            self.selection_end = (int(xs.max()), int(ys.max()))
            self.selection_mask = destination_mask
            self.sync_guard_region()
        self._cache_dirty = True
        self.model_updated.emit()
        self.update()
        self._hint(f"📐 اندازه محدوده شد {new_w}×{new_h} گره.")

    def open_selection_report(self):
        r = self.selection_rect()
        if not r:
            self._hint("⚠️ محدوده فعالی وجود ندارد.")
            return
        dlg = SelectionReportDialog(self.model, r, self)
        dlg.exec()

    def nudge_selection(self, key):
        if not self.has_active_selection or not self.selection_start or not self.selection_end:
            return
        if self.move_dragging:
            return
        dx, dy = 0, 0
        if key == Qt.Key_Left:
            dx = -1
        elif key == Qt.Key_Right:
            dx = 1
        elif key == Qt.Key_Up:
            dy = -1
        elif key == Qt.Key_Down:
            dy = 1
        self.selection_start = (self.selection_start[0] + dx, self.selection_start[1] + dy)
        self.selection_end = (self.selection_end[0] + dx, self.selection_end[1] + dy)
        if self.selection_mask is not None:
            self.selection_mask = self._shift_mask(self.selection_mask, dx, dy)
        self.sync_guard_region()
        self.update()

    def _finish_move(self):
        self.move_dragging = False
        if self.floating_buf is None or self.floating_pos is None or self.move_origin is None:
            self.floating_buf = None
            self.floating_pos = None
            self.move_origin = None
            return
        ox, oy = self.move_origin[0], self.move_origin[1]
        nx, ny = self.floating_pos
        buf = self.floating_buf
        self.floating_buf = None
        self.floating_pos = None
        self.move_origin = None
        if (nx, ny) == (ox, oy):
            self.update()
            return
        source_mask = self._rect_mask((ox, oy, ox + buf.shape[1] - 1,
                                       oy + buf.shape[0] - 1))
        destination_mask = self._global_mask_from_local(
            np.ones(buf.shape, dtype=bool), nx, ny)
        if (not self.model.guard.allows_mask(source_mask)
                or not self.model.guard.allows_mask(destination_mask)):
            self._hint("🔒 جابه‌جایی انجام نشد؛ مبدأ یا مقصد خارج از محدوده مجاز است.")
            self.update()
            return
        if (self.model.guard.preview_write_mask(source_mask, 0) == 0
                and self.model.guard.preview_write_region(nx, ny, buf) == 0):
            self.update()
            return
        self.commit_history("جابه‌جایی محدوده")
        self.model.guard.write_masked(source_mask, 0)
        placed = self.model.guard.write_region(nx, ny, buf)
        if placed:
            placed_rect = (max(0, nx), max(0, ny),
                           min(self.model.width - 1, nx + buf.shape[1] - 1),
                           min(self.model.height - 1, ny + buf.shape[0] - 1))
            self.selection_start = (placed_rect[0], placed_rect[1])
            self.selection_end = (placed_rect[2], placed_rect[3])
            self.selection_mask = destination_mask
            self.has_active_selection = True
            self.sync_guard_region()
        self._cache_dirty = True
        self.model_updated.emit()
        self.update()
        self._hint("🖱️ محدوده جابه‌جا شد.")

    def _draw_floating(self, painter):
        buf = self.floating_buf
        fx, fy = self.floating_pos
        h, w = buf.shape
        rgb = np.zeros((h, w, 3), dtype=np.uint8)
        for p in self.model.palette:
            rgb[buf == p["id"]] = p["rgb"]
        img = QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888).copy()
        rect = QRectF(
            self.offset_x + fx * self.scale,
            self.offset_y + fy * self.scale,
            w * self.scale,
            h * self.scale
        )
        painter.save()
        painter.setOpacity(0.65)
        painter.drawImage(rect, img)
        painter.restore()
        painter.setPen(QPen(QColor(0, 220, 255), 1.5, Qt.DashLine))
        painter.setBrush(Qt.NoBrush)
        painter.drawRect(rect)

    # ================== فاز ۱۲: انتخاب جادویی (عصای جادویی) ==================

    def set_magic_tolerance(self, value: int):
        """تلرانس شباهت رنگ عصای جادویی (۰ تا ۱۰۰)."""
        self.magic_tolerance = max(0, min(100, int(value)))

    def set_magic_global(self, enabled: bool):
        """حالت سراسری: همه گره‌های مشابه کل بوم، نه فقط ناحیه متصل."""
        self.magic_global = bool(enabled)

    def _shift_mask(self, mask, dx: int, dy: int):
        """جابه‌جایی ماسک انتخاب با برش لبه‌ها (بدون چرخش دورانی)."""
        h, w = mask.shape
        out = np.zeros_like(mask)
        sx0, sx1 = max(0, -dx), min(w, w - dx)
        sy0, sy1 = max(0, -dy), min(h, h - dy)
        dx0, dx1 = max(0, dx), min(w, w + dx)
        dy0, dy1 = max(0, dy), min(h, h + dy)
        if sx1 > sx0 and sy1 > sy0:
            out[dy0:dy1, dx0:dx1] = mask[sy0:sy1, sx0:sx1]
        return out

    def _magic_match_mask(self, kx: int, ky: int):
        """ماسک گره‌هایی که رنگشان به‌اندازه تلرانس شبیه گره مبدأ است."""
        rgb_img = self.model.get_rgb_image().astype(np.int32)
        seed = rgb_img[ky, kx]
        max_dist = (self.magic_tolerance / 100.0) * 441.673
        dist = np.sqrt(((rgb_img - seed) ** 2).sum(axis=2))
        return dist <= (max_dist + 1e-6)

    def magic_select_at(self, kx: int, ky: int, mode: str = "set") -> bool:
        """انتخاب جادویی در نقطه (kx, ky)؛ mode یکی از set/add/remove.

        انتخاب، تاریخچه را دست نمی‌زند (مثل انتخاب مستطیلی).
        """
        if not (0 <= kx < self.model.width and 0 <= ky < self.model.height):
            return False
        match = self._magic_match_mask(kx, ky)
        if self.magic_global:
            region = match
        else:
            ff = match.astype(np.uint8)
            cv2.floodFill(ff, None, (int(kx), int(ky)), 2, flags=4)
            region = (ff == 2)
        if mode == "add" and self.selection_mask is not None:
            new_mask = self.selection_mask | region
        elif mode == "remove":
            if self.selection_mask is None:
                self._hint("🪄 اول چیزی انتخاب کنید تا کم شود.")
                return False
            new_mask = self.selection_mask & ~region
        else:
            new_mask = region.copy()
        if not new_mask.any():
            self.clear_selection()
            self._hint("🪄 انتخابی باقی نماند — انتخاب پاک شد.")
            return False
        self.selection_mask = new_mask
        ys, xs = np.where(new_mask)
        self.selection_start = (int(xs.min()), int(ys.min()))
        self.selection_end = (int(xs.max()), int(ys.max()))
        self.has_active_selection = True
        self.sync_guard_region()   # فاز ۲
        self._hint(f"🪄 {int(new_mask.sum()):,} گره انتخاب شد"
        " — Shift+کلیک: افزودن | Alt+کلیک: کم‌کردن | راست‌کلیک: عملیات")
        self.update()
        return True

    # ================== فاز ۱۱: حاشیه موتیف‌دار ==================
    def show_motif_border_dialog(self):
        """دیالوگ حاشیه موتیف‌دار و اجرای آن — فاز ۱۱."""
        from ui.dialogs.border_dialogs import MotifBorderDialog
        dlg = MotifBorderDialog(self.motif_lib_path, self)
        if dlg.exec():
            self.motif_border(**dlg.get_values()) 

    # ================== فاز ۱۰: تغییر ابعاد بوم و چرخش کل نقشه ==================

    def open_canvas_resize(self):
        dlg = CanvasResizeDialog(self.model.width, self.model.height, self)
        if not dlg.exec():
            return
        dl, dt, dr, db = dlg.get_deltas()
        if (dl, dt, dr, db) == (0, 0, 0, 0):
            return
        try:
            new_w = self.model.width + dl + dr
            new_h = self.model.height + dt + db
            if new_w < 1 or new_h < 1:
                raise ValueError("x")
        except ValueError:
            QMessageBox.warning(self, "ابعاد نامعتبر", "ابعاد جدید باید حداقل ۱ گره باشد.")
            return
        lost = self._cut_loss(dl, dt, dr, db)
        if lost > 0:
            ask = QMessageBox.question(
                self, "برش طرح",
                f"با این برش {lost:,} گره رنگی حذف می‌شود. ادامه می‌دهید؟",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if ask != QMessageBox.Yes:
                return
        self.commit_history("تغییر ابعاد بوم")
        self.model.resize_canvas(dl, dt, dr, db)
        self.clear_selection()
        self._cache_dirty = True
        self.model_updated.emit()
        self.update()
        self._hint(f"📐 ابعاد بوم شد {self.model.width}×{self.model.height} گره.")

    def _cut_loss(self, dl: int, dt: int, dr: int, db: int) -> int:
        """تعداد گره‌های رنگی که با برش اضلاع از دست می‌روند."""
        loss = 0
        W, H = self.model.width, self.model.height
        if dl < 0:
            loss += int(np.count_nonzero(self.model.matrix[:, 0:-dl]))
        if dr < 0:
            loss += int(np.count_nonzero(self.model.matrix[:, W + dr:]))
        if dt < 0:
            loss += int(np.count_nonzero(self.model.matrix[0:-dt, max(0, -dl):W - max(0, -dr) if dr < 0 else W]))
        if db < 0:
            loss += int(np.count_nonzero(self.model.matrix[H + db:, max(0, -dl):W - max(0, -dr) if dr < 0 else W]))
        return loss

    def rotate_whole_map(self, clockwise: bool = True):
        self.commit_history("چرخش کل نقشه")
        self.model.rotate_canvas(clockwise=clockwise)
        self.clear_selection()
        self._cache_dirty = True
        self.model_updated.emit()
        self.history_changed.emit()
        self.update()
        self.fit_to_screen()
        d = "ساعتگرد" if clockwise else "پادساعتگرد"
        self._hint(f"🔃 کل نقشه ۹۰ درجه {d} چرخید "
                   f"({self.model.width}×{self.model.height} گره).")

    def rotate_whole_map_180(self):
        """چرخش ۱۸۰ درجه کل نقشه — فاز ۱."""
        self.commit_history("چرخش ۱۸۰ درجه نقشه")
        self.model.rotate_canvas_180()
        self.clear_selection()
        self._cache_dirty = True
        self.model_updated.emit()
        self.history_changed.emit()
        self.update()
        self._hint("⤵️ کل نقشه ۱۸۰ درجه چرخید.")

    def flip_whole_map(self, horizontal: bool = True):
        """آینه‌کردن کل نقشه — فاز ۱.

        horizontal=True یعنی چپ و راست جابه‌جا شود.
        """
        label = "آینه افقی کل نقشه" if horizontal else "آینه عمودی کل نقشه"
        self.commit_history(label)
        self.model.flip_canvas(horizontal=horizontal)
        self.clear_selection()
        self._cache_dirty = True
        self.model_updated.emit()
        self.history_changed.emit()
        self.update()
        icon = "↔️" if horizontal else "↕️"
        self._hint(f"{icon} {label} انجام شد.")

    # ================== فاز ۹: کتابخانه پالت ==================

    def save_palette_to_library(self):
        """ذخیره پالت فعلی در کتابخانه پالت‌ها."""
        dlg = SavePaletteDialog(
            f"پالت {len(palette_library.list_palettes(self.palette_lib_path)) + 1}",
            len(self.model.palette), self)
        if dlg.exec():
            try:
                final = palette_library.add_palette(
                    self.palette_lib_path, dlg.get_name(), self.model.palette)
            except ValueError as e:
                QMessageBox.warning(self, "خطا", str(e))
                return
            self._hint(f"🎨 پالت «{final}» در کتابخانه ذخیره شد.")

    def open_palette_library(self):
        dlg = PaletteLibraryDialog(self.palette_lib_path, self)
        if not dlg.exec():
            return
        name = dlg.selected_name()
        if not name:
            return
        colors = palette_library.get_palette(self.palette_lib_path, name)
        if not colors:
            self._hint("⚠️ این پالت خراب است و اعمال نشد.")
            return
        if dlg.selected_mode() == PaletteLibraryDialog.MODE_REPLACE:
            if len(colors) > 256:
                self._hint("⚠️ این پالت بیش از ۲۵۶ رنگ دارد.")
                return
            self.commit_history("جایگزینی کامل پالت")
            n = self.model.apply_palette_definitions(colors)
            if self.model.get_color_by_id(self.active_color_id) is None:
                self.active_color_id = 0
                self.color_picked.emit(0)
            self._hint(f"🎨 پالت «{name}» جایگزین شد ({n} رنگ).")
        else:
            self.commit_history("افزودن رنگ‌های پالت")
            added, skipped, full = self.model.merge_palette_colors(colors)
            msg = f"🎨 {added} رنگ تازه اضافه شد."
            if skipped:
                msg += f" ({skipped} مورد تکراری/جا نشده رد شد)"
            if full:
                msg += " — پالت پر شد."
            self._hint(msg)
        self._cache_dirty = True
        self.model_updated.emit()
        self.update()

    # ================== فاز ۸: کتابخانه موتیف‌ها ==================
    def save_selection_to_library(self):
        """ذخیره محدوده انتخابی (یا حافظه) به‌صورت RGB در کتابخانه موتیف‌ها."""
        rgb = None
        if self.has_active_selection and self.selection_rect():
            r = self.selection_rect()
            rgb = self.model.get_rgb_image()[r[1]:r[3] + 1, r[0]:r[2] + 1].copy()
        elif self.selection_clipboard is not None:
            buf = self.selection_clipboard
            rgb = np.zeros((buf.shape[0], buf.shape[1], 3), dtype=np.uint8)
            for p in self.model.palette:
                rgb[buf == p["id"]] = p["rgb"]
        if rgb is None:
            self._hint("⚠️ اول محدوده‌ای انتخاب کنید (یا کپی کنید) تا موتیف شود.")
            return
        if max(rgb.shape[0], rgb.shape[1]) > motif_library.MAX_MOTIF_SIDE:
            QMessageBox.warning(self, "موتیف بزرگ",
                                f"ابعاد موتیف حداکثر {motif_library.MAX_MOTIF_SIDE} گره باشد.")
            return
        corner = tuple(int(v) for v in rgb[0, 0].tolist())
        dlg = SaveMotifDialog(
            f"موتیف {len(motif_library.list_motifs(self.motif_lib_path)) + 1}",
            rgb.shape[1], rgb.shape[0], corner, self)
        if dlg.exec():
            try:
                final = motif_library.add_motif(self.motif_lib_path, dlg.get_name(), rgb)
            except ValueError as e:
                QMessageBox.warning(self, "خطا", str(e))
                return
            self._hint(f"📚 «{final}» در کتابخانه ذخیره شد.")

    def open_motif_library(self):
        dlg = MotifLibraryDialog(self.motif_lib_path, self)
        if dlg.exec():
            name = dlg.selected_name()
            if not name:
                return
            data = motif_library.get_motif(self.motif_lib_path, name)
            if data is None:
                QMessageBox.warning(self, "موتیف یافت نشد",
                                    f"موتیف «{name}» قابل خواندن نیست.")
                return
            # tx/ty اختیاری است و خودکار تعیین می‌شود
            self.insert_motif(data[0], transparent=dlg.use_transparent())

    def _motif_to_ids(self, rgb: np.ndarray, transparent: bool):
        """تبدیل موتیف RGB به بافر شناسه رنگ + ماسک شفافیت (مشترک درج و حاشیه)."""
        checked = [p for p in self.model.palette if p.get("checked", True)]
        if not checked:
            checked = list(self.model.palette)
        if not checked:
            return (np.zeros(rgb.shape[:2], dtype=np.uint8),
                    np.zeros(rgb.shape[:2], dtype=bool), 0, 0)

        rgb = np.asarray(rgb, dtype=np.uint8)
        mh, mw = rgb.shape[:2]

        corner = rgb[0, 0].astype(np.int16)
        mask = np.ones((mh, mw), dtype=bool)
        if transparent:
            mask = np.any(rgb.astype(np.int16) - corner != 0, axis=2)

        buf = np.zeros((mh, mw), dtype=np.uint8)

        # باگ اصلاح‌شده: کلید درست پالت «rgb» است نه «color»
        pal = np.array([p["rgb"] for p in checked], dtype=np.int16)
        pal_ids = np.array([p["id"] for p in checked], dtype=np.uint8)

        rows_any = np.where(mask.any(axis=1))[0]
        if len(rows_any):
            r0, r1 = int(rows_any[0]), int(rows_any[-1])
            sub = rgb[r0:r1 + 1].reshape(-1, 3).astype(np.int16)
            dists = ((sub[:, None, :] - pal[None, :, :]) ** 2).sum(axis=2)
            nearest = np.argmin(dists, axis=1)
            # باگ اصلاح‌شده: نگاشت به «شناسه واقعی رنگ»، نه ایندکس+۱
            buf[r0:r1 + 1] = pal_ids[nearest].reshape(r1 - r0 + 1, -1)

        return buf, mask, mw, mh

    def _blit_masked(self, buf, mask, tx: int, ty: int):
        """نشاندن بافر شناسه روی ماتریس با برش لبه بوم؛ مختصات مشترک را برمی‌گرداند."""
        h, w = self.model.height, self.model.width
        bh, bw = buf.shape[:2]
        x0, y0 = max(0, tx), max(0, ty)
        x1, y1 = min(w - 1, tx + bw - 1), min(h - 1, ty + bh - 1)
        if x1 < x0 or y1 < y0:
            return None
        written = self.model.guard.write_region(tx, ty, buf, mask)
        return (x0, y0, x1, y1) if written else None

    def insert_motif(self, rgb: np.ndarray, transparent: bool,
                     tx: int = None, ty: int = None):
        """درج یک موتیف (آرایه RGB) در موقعیت گره‌ای (tx, ty) — فاز ۴ و ۵.

        transparent=True یعنی رنگ گوشه بالا-چپ پس‌زمینه است و کشیده نمی‌شود.
        اگر مختصات داده نشود، موتیف در گوشه محدوده انتخابی و در نبود آن
        در مرکز نقشه درج می‌شود.
        """
        rgb = np.asarray(rgb, dtype=np.uint8)
        mh, mw = rgb.shape[:2]

        if tx is None or ty is None:
            r = self.selection_rect() if self.has_active_selection else None
            if r is not None:
                tx, ty = r[0], r[1]   # فاز ۲: رفع باگ — selection_rect یک تاپل است نه QRect
            else:
                tx = max(0, (self.model.width - mw) // 2)
                ty = max(0, (self.model.height - mh) // 2)

        tx, ty = int(tx), int(ty)

        self.commit_history("درج موتیف")
        buf, mask, mw, mh = self._motif_to_ids(rgb, transparent)
        self._blit_masked(buf, mask, tx, ty)

        # باگ اصلاح‌شده: استفاده از سیستم انتخاب واقعی به‌جای self._selection
        self.selection_start = (tx, ty)
        self.selection_end = (min(self.model.width - 1, tx + mw - 1),
                              min(self.model.height - 1, ty + mh - 1))
        self.selection_mask = None
        self.has_active_selection = True
        self.sync_guard_region()

        self._cache_dirty = True
        self.model_updated.emit()
        self.history_changed.emit()
        self.update()

    def operation_mask(self, respect_color_mask: bool = True,
                       respect_selection: bool = True) -> np.ndarray:
        """ماسک عملیات گروهی با رعایت انتخاب، رنگ، قفل لایه و work area."""
        mask = np.ones(self.model.matrix.shape, dtype=bool)
        guard = self.model.guard

        if respect_selection and self.has_active_selection:
            if self.selection_mask is not None:
                mask &= self.selection_mask
            else:
                r = self.selection_rect()
                if r is not None:
                    mask &= self._rect_mask(r)

        if respect_color_mask:
            color_mask = guard.color_mask()
            if color_mask is not None:
                mask &= color_mask

        base_mask = guard.active_mask(
            respect_color=False, respect_selection=False,
            respect_work_area=True)
        if base_mask is not None:
            mask &= base_mask
        return mask

    def motif_border(self, name: str, gap: int = 2, margin: int = 0,
                     top: bool = True, bottom: bool = True,
                     left: bool = True, right: bool = True,
                     transparent: bool = True, rotate_vertical: bool = False,
                     clean_corners: bool = True) -> bool:
        """چیدن حاشیه موتیف‌دار دور بوم در یک مرحله تاریخچه — فاز ۱۱."""
        data = motif_library.get_motif(self.motif_lib_path, name)
        if data is None:
            QMessageBox.warning(self, "موتیف یافت نشد",
                                f"موتیف «{name}» در کتابخانه نیست.")
            return False
        if not (top or bottom or left or right):
            QMessageBox.warning(self, "بدون ضلع", "حداقل یک ضلع را انتخاب کنید.")
            return False
        rgb, mw, mh = data
        buf_h, mask_h, _, _ = self._motif_to_ids(rgb, transparent)
        if rotate_vertical:
            # چرخش بافر و ماسک با هم تا شفافیت گوشه اصلی حفظ شود
            buf_v = np.rot90(buf_h, k=3).copy()
            mask_v = np.rot90(mask_h, k=3).copy()
        else:
            buf_v, mask_v = buf_h, mask_h
        vh, vw = buf_v.shape[:2]
        W, H = self.model.width, self.model.height
        jobs = []
        if clean_corners and (top or bottom):
            cy0 = margin + (mh + gap if top else 0)
            cy1 = H - margin - (mh + gap if bottom else 0)
        else:
            cy0, cy1 = margin, H - margin
        if top and 0 <= margin < H:
            x = margin
            while x < W - margin:
                jobs.append((buf_h, mask_h, x, margin))
                x += mw + gap
        if bottom and 0 <= H - margin - mh < H:
            yb = H - margin - mh
            if yb != margin or not top:
                x = margin
                while x < W - margin:
                    jobs.append((buf_h, mask_h, x, yb))
                    x += mw + gap
        xl = margin
        xr = W - margin - vw
        if left and 0 <= xl < W and cy0 < cy1:
            y = cy0
            while y < cy1:
                jobs.append((buf_v, mask_v, xl, y))
                y += vh + gap
        if right and 0 <= xr < W and xr != xl and cy0 < cy1:
            y = cy0
            while y < cy1:
                jobs.append((buf_v, mask_v, xr, y))
                y += vh + gap
        if not jobs:
            QMessageBox.information(self, "جا نشد",
                                    "با این ابعاد و حاشیه، هیچ موتیفی جا نمی‌شود.")
            return False
        self.commit_history("حاشیه موتیف‌دار")
        placed_all = []
        for buf, mask, jx, jy in jobs:
            placed = self._blit_masked(buf, mask, jx, jy)
            if placed is not None:
                placed_all.append(placed)
        if placed_all:
            x0 = min(p[0] for p in placed_all)
            y0 = min(p[1] for p in placed_all)
            x1 = max(p[2] for p in placed_all)
            y1 = max(p[3] for p in placed_all)
            self.selection_start = (x0, y0)
            self.selection_end = (x1, y1)
            self.selection_mask = None
            self.has_active_selection = True
            self.sync_guard_region()
        self._cache_dirty = True
        self.model_updated.emit()
        self.history_changed.emit()
        self.update()
        return True

    # ================== فاز ۶: تکرار نقش و قاب حاشیه ==================

    def open_repeat_motif(self):
        if self.selection_clipboard is None:
            self._hint("⚠️ حافظه موتیف خالی است — ابتدا محدوده‌ای را کپی (Ctrl+C) یا برش (Ctrl+X) کنید.")
            return
        bh, bw = self.selection_clipboard.shape
        dlg = RepeatMotifDialog(bw, bh, self)
        if dlg.exec():
            rows, cols, gap = dlg.get_values()
            self.repeat_motif(rows, cols, gap)

    def repeat_motif(self, rows: int, cols: int, gap: int = 0) -> bool:
        """کاشی‌کاری موتیف حافظه در rows×cols با فاصله gap. یک قدم تاریخچه."""
        if self.selection_clipboard is None:
            self._hint("⚠️ حافظه موتیف خالی است.")
            return False
        rows = max(1, min(int(rows), 50))
        cols = max(1, min(int(cols), 50))
        gap = max(0, min(int(gap), 50))
        buf = self.selection_clipboard
        bh, bw = buf.shape
        r = self.selection_rect()
        if r:
            tx0, ty0 = r[0], r[1]
        else:
            tx0 = max(0, (self.model.width - (cols * bw + (cols - 1) * gap)) // 2)
            ty0 = max(0, (self.model.height - (rows * bh + (rows - 1) * gap)) // 2)
        self.commit_history("تکرار موتیف")
        placed_all = []
        for rr in range(rows):
            for cc in range(cols):
                placed = self._blit_top_left(buf, tx0 + cc * (bw + gap), ty0 + rr * (bh + gap))
                if placed:
                    placed_all.append(placed)
        if placed_all:
            x0 = min(p[0] for p in placed_all)
            y0 = min(p[1] for p in placed_all)
            x1 = max(p[2] for p in placed_all)
            y1 = max(p[3] for p in placed_all)
            self.selection_start = (x0, y0)
            self.selection_end = (x1, y1)
            self.has_active_selection = True
            self.selection_mask = None
            self.sync_guard_region()
            self._hint(f"🔲 موتیف {rows}×{cols} تکرار شد.")
        self._cache_dirty = True
        self.model_updated.emit()
        self.update()
        return True

    def open_border_frame(self):
        max_thick = max(1, min(self.model.width, self.model.height) // 2)
        dlg = BorderFrameDialog(max_thick, self)
        if dlg.exec():
            self.frame_border(*dlg.get_values())

    def frame_border(self, thickness: int, top: bool = True, bottom: bool = True,
                     left: bool = True, right: bool = True):
        """کشیدن قاب حاشیه با رنگ فعال قلم. یک قدم تاریخچه."""
        thickness = max(1, min(int(thickness), self.model.width // 2, self.model.height // 2))
        thickness = max(1, thickness)
        if not (top or bottom or left or right):
            return
        W, H = self.model.width, self.model.height
        cid = self.active_color_id
        # فاز ۲: قاب حاشیه هم قفل رنگ را رعایت می‌کند
        band = np.zeros(self.model.matrix.shape, dtype=bool)
        if top:
            band[0:thickness, :] = True
        if bottom:
            band[H - thickness:H, :] = True
        if left:
            band[:, 0:thickness] = True
        if right:
            band[:, W - thickness:W] = True

        if self.model.guard.preview_write_mask(band, cid) == 0:
            self._hint("🔒 در محدوده قاب، گره مجاز برای تغییر وجود ندارد.")
            return
        self.commit_history("قاب حاشیه")
        self.model.guard.write_masked(band, cid)
        self._cache_dirty = True
        self.model_updated.emit()
        self.update()
        self._hint(f"🖼️ قاب حاشیه کشیده شد (ضخامت {thickness} گره).")

    def fill_selection_with_active_color(self):
        if not self.has_active_selection or not self.selection_start or not self.selection_end:
            return

        sx = max(0, min(self.selection_start[0], self.selection_end[0]))
        sy = max(0, min(self.selection_start[1], self.selection_end[1]))
        ex = min(self.model.width - 1, max(self.selection_start[0], self.selection_end[0]))
        ey = min(self.model.height - 1, max(self.selection_start[1], self.selection_end[1]))

        target = (self.selection_mask.copy() if self.selection_mask is not None
                  else self._rect_mask((sx, sy, ex, ey)))
        painted = self.model.guard.preview_write_mask(target, self.active_color_id)
        if painted <= 0:
            self._hint("🔒 در محدوده انتخابی گره مجازی برای رنگ‌آمیزی وجود ندارد.")
            return
        self.commit_history("رنگ‌آمیزی محدوده انتخابی")
        self.model.guard.write_masked(target, self.active_color_id)
        self._hint(f"🎨 {painted:,} گره رنگ شد.")
        self._cache_dirty = True
        self.model_updated.emit()
        self.update()

    def clear_selection(self):
        self.has_active_selection = False
        self.selection_start = None
        self.selection_end = None
        self.selection_mask = None
        self.move_dragging = False
        self.floating_buf = None
        self.floating_pos = None
        self.move_origin = None
        self.circle_active = False
        self.curve_active = False
        self.sync_guard_region()   # فاز ۲
        self.update()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Space and not event.isAutoRepeat():
            self.space_pressed = True
            self.setCursor(Qt.OpenHandCursor)
        elif event.key() == Qt.Key_Return or event.key() == Qt.Key_Enter:
            if self.circle_active:
                self.bake_circle()
            elif self.curve_active:
                self.bake_curve()
        elif event.key() == Qt.Key_Plus or event.key() == Qt.Key_Equal:
            if self.current_tool == ToolType.STAMP_CLONE:
                self.stamp_scale = round(self.stamp_scale + 0.5, 1)
        elif event.key() == Qt.Key_Minus:
            if self.current_tool == ToolType.STAMP_CLONE:
                self.stamp_scale = max(0.5, round(self.stamp_scale - 0.5, 1))
        elif event.key() == Qt.Key_Escape:
            if self.move_dragging:
                self.move_dragging = False
                self.floating_buf = None
                self.floating_pos = None
                self.move_origin = None
                self.update()
            else:
                self.clear_selection()
        elif event.key() == Qt.Key_Delete:
            self.delete_selection()
        elif event.key() == Qt.Key_C and (event.modifiers() & Qt.ControlModifier):
            self.copy_selection_to_buffer()
        elif event.key() == Qt.Key_X and (event.modifiers() & Qt.ControlModifier):
            self.cut_selection_to_buffer()
        elif event.key() == Qt.Key_V and (event.modifiers() & Qt.ControlModifier):
            self.paste_buffer_at_selection_or_center()
        elif event.key() in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down):
            self.nudge_selection(event.key())
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        if event.key() == Qt.Key_Space and not event.isAutoRepeat():
            self.space_pressed = False
            self._update_cursor()
        super().keyReleaseEvent(event)