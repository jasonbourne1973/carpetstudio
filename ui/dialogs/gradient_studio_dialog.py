"""
جعبه طیف‌ساز ریاضی فرش (Mathematical Gradient Studio Dialog)
"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QPushButton,
    QGroupBox, QComboBox, QSpinBox, QColorDialog, QWidget, QCheckBox
)
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtCore import Qt, Signal, QRectF
from core.color_quantizer import ColorProcessingEngine

class GradientPreviewWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.gradient_colors = []
        self.setFixedHeight(60)

    def set_colors(self, colors: list):
        self.gradient_colors = colors
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, False)
        painter.fillRect(self.rect(), QColor("#121216"))

        if not self.gradient_colors:
            return

        n = len(self.gradient_colors)
        block_w = self.width() / n

        for idx, (r, g, b) in enumerate(self.gradient_colors):
            rect = QRectF(idx * block_w, 0, block_w, self.height() - 20)
            painter.fillRect(rect, QColor(r, g, b))
            painter.setPen(QPen(QColor("#333"), 1))
            painter.drawRect(rect)

            painter.setPen(QColor("#fff" if (r*0.299 + g*0.587 + b*0.114) < 130 else "#000"))
            painter.drawText(QRectF(idx * block_w, self.height() - 18, block_w, 18), Qt.AlignCenter, str(idx + 1))


class GradientStudioDialog(QDialog):
    # (لیست رنگ‌های طیف، جنس نخ، اعمال روی محدوده انتخابی؟)
    gradient_ready = Signal(list, str, bool)

    def __init__(self, current_palette: list = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("جعبه طیف‌ساز ریاضی (Mathematical Gradient Studio)")
        self.setMinimumWidth(560)
        self.setLayoutDirection(Qt.RightToLeft)

        self.palette = current_palette or []
        self.start_rgb = (240, 210, 180)
        self.end_rgb = (110, 50, 30)
        self.gradient_result = []

        self.init_ui()
        self.update_gradient()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(14)

        anchors_group = QGroupBox("پل‌های اصلی طیف (رنگ‌های مرجع)")
        a_grid = QGridLayout(anchors_group)
        a_grid.setSpacing(10)

        a_grid.addWidget(QLabel("پل ابتدایی (رنگ روشن):"), 0, 0)
        self.btn_start = QPushButton()
        self.btn_start.setFixedHeight(32)
        self.btn_start.clicked.connect(self.choose_start_color)
        a_grid.addWidget(self.btn_start, 0, 1)

        a_grid.addWidget(QLabel("پل انتهایی (رنگ تیره):"), 1, 0)
        self.btn_end = QPushButton()
        self.btn_end.setFixedHeight(32)
        self.btn_end.clicked.connect(self.choose_end_color)
        a_grid.addWidget(self.btn_end, 1, 1)

        layout.addWidget(anchors_group)

        algo_group = QGroupBox("الگوریتم درونیابی و تعداد تقسیمات")
        algo_grid = QGridLayout(algo_group)
        algo_grid.setSpacing(10)

        algo_grid.addWidget(QLabel("الگوریتم طیف‌سازی:"), 0, 0)
        self.combo_algo = QComboBox()
        self.combo_algo.addItem("کسینوسی (Cosine - مناسب‌ترین برای چهره و سایه‌ها)", "cosine")
        self.combo_algo.addItem("کوتاه‌ترین کمان HSL (حفظ درخشش و اشباع طبیعی)", "hsl")
        self.combo_algo.addItem("خطی (Linear RGB)", "linear")
        self.combo_algo.currentIndexChanged.connect(self.update_gradient)
        algo_grid.addWidget(self.combo_algo, 0, 1)

        algo_grid.addWidget(QLabel("تعداد رنگ‌های طیف (شیدها):"), 1, 0)
        self.spin_steps = QSpinBox()
        self.spin_steps.setRange(3, 30)
        self.spin_steps.setValue(8)
        self.spin_steps.setSuffix(" رنگ")
        self.spin_steps.valueChanged.connect(self.update_gradient)
        algo_grid.addWidget(self.spin_steps, 1, 1)

        algo_grid.addWidget(QLabel("جنس نخ برای رنگ‌های طیف:"), 2, 0)
        self.combo_thread = QComboBox()
        self.combo_thread.addItems(["معمولی", "ابریشم", "گل‌ابریشم", "مرینوس"])
        algo_grid.addWidget(self.combo_thread, 2, 1)

        layout.addWidget(algo_group)

        prev_group = QGroupBox("پیش‌نمایش نوار طیف رنگ")
        p_layout = QVBoxLayout(prev_group)
        self.preview_widget = GradientPreviewWidget()
        p_layout.addWidget(self.preview_widget)
        layout.addWidget(prev_group)

        self.chk_apply_ramp = QCheckBox(
            "علاوه بر افزودن به کارت رنگ، طیف را روی محدوده انتخابی نقشه هم بکش"
        )
        self.chk_apply_ramp.setChecked(False)
        self.chk_apply_ramp.setToolTip(
            "اگر محدوده‌ای انتخاب نشده باشد، طیف روی کل نقشه کشیده می‌شود."
        )
        layout.addWidget(self.chk_apply_ramp)

        btn_layout = QHBoxLayout()
        self.btn_apply = QPushButton("➕ افزودن تمام رنگ‌های این طیف به کارت رنگ")
        self.btn_apply.setObjectName("PrimaryButton")
        self.btn_apply.clicked.connect(self.apply_gradient)

        self.btn_close = QPushButton("بستن")
        self.btn_close.clicked.connect(self.reject)

        btn_layout.addWidget(self.btn_apply)
        btn_layout.addWidget(self.btn_close)
        layout.addLayout(btn_layout)

        self.update_button_colors()

    def choose_start_color(self):
        col = QColorDialog.getColor(QColor(*self.start_rgb), self, "انتخاب رنگ ابتدای طیف")
        if col.isValid():
            self.start_rgb = (col.red(), col.green(), col.blue())
            self.update_button_colors()
            self.update_gradient()

    def choose_end_color(self):
        col = QColorDialog.getColor(QColor(*self.end_rgb), self, "انتخاب رنگ انتهای طیف")
        if col.isValid():
            self.end_rgb = (col.red(), col.green(), col.blue())
            self.update_button_colors()
            self.update_gradient()

    def update_button_colors(self):
        sr, sg, sb = self.start_rgb
        self.btn_start.setText(f"RGB: ({sr}, {sg}, {sb})")
        self.btn_start.setStyleSheet(f"background-color: rgb({sr},{sg},{sb}); color: {'#fff' if (sr*0.299+sg*0.587+sb*0.114)<130 else '#000'}; font-weight: bold; border-radius: 4px;")

        er, eg, eb = self.end_rgb
        self.btn_end.setText(f"RGB: ({er}, {eg}, {eb})")
        self.btn_end.setStyleSheet(f"background-color: rgb({er},{eg},{eb}); color: {'#fff' if (er*0.299+eg*0.587+eb*0.114)<130 else '#000'}; font-weight: bold; border-radius: 4px;")

    def update_gradient(self):
        algo = self.combo_algo.currentData()
        steps = self.spin_steps.value()

        self.gradient_result = ColorProcessingEngine.generate_gradient(
            self.start_rgb, self.end_rgb, steps=steps, algorithm=algo
        )
        self.preview_widget.set_colors(self.gradient_result)

    def apply_gradient(self):
        if not self.gradient_result:
            return
        self.gradient_ready.emit(
            list(self.gradient_result),
            self.combo_thread.currentText(),
            self.chk_apply_ramp.isChecked()
        )
        self.accept()
