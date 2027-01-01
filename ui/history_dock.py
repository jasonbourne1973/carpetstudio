"""
پنل تاریخچه عملیات با امکان پرش مستقیم به هر قدم (فاز ۲)
"""
from PySide6.QtWidgets import (
    QDockWidget, QWidget, QVBoxLayout, QHBoxLayout,
    QListWidget, QListWidgetItem, QPushButton
)
from PySide6.QtGui import QColor, QBrush
from PySide6.QtCore import Qt, Signal

_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def _fa_number(n: int) -> str:
    return str(n).translate(_FA_DIGITS)


class HistoryDock(QDockWidget):
    jump_requested = Signal(int)
    undo_requested = Signal()
    redo_requested = Signal()
    clear_requested = Signal()

    def __init__(self, parent=None):
        super().__init__("تاریخچه عملیات", parent)
        self.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea)
        self._refreshing = False

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(6)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(4)

        self.btn_undo = QPushButton("↩️ واگرد")
        self.btn_undo.setToolTip("برگشت یک قدم (Undo)")
        self.btn_undo.clicked.connect(self.undo_requested.emit)
        btn_row.addWidget(self.btn_undo)

        self.btn_redo = QPushButton("بازانجام ↪️")
        self.btn_redo.setToolTip("انجام دوباره قدم برگشته (Redo)")
        self.btn_redo.clicked.connect(self.redo_requested.emit)
        btn_row.addWidget(self.btn_redo)

        self.btn_clear = QPushButton("🗑️")
        self.btn_clear.setToolTip("پاک‌سازی تاریخچه (فقط وضعیت فعلی نگه داشته می‌شود)")
        self.btn_clear.clicked.connect(self.clear_requested.emit)
        btn_row.addWidget(self.btn_clear)

        layout.addLayout(btn_row)

        self.list = QListWidget()
        self.list.setLayoutDirection(Qt.RightToLeft)
        self.list.itemClicked.connect(self._on_item_clicked)
        layout.addWidget(self.list)

        self.setWidget(container)

    def refresh_history(self, history):
        """بازسازی فهرست از روی HistoryManager مدل فعلی."""
        self._refreshing = True
        try:
            self.list.clear()
            labels = history.display_labels()
            cur = history.current_index
            for i, lab in enumerate(labels):
                text = f"{_fa_number(i + 1)}. {lab}"
                if i == cur:
                    text += "  ◀ جاری"
                item = QListWidgetItem(text)
                if i == cur:
                    font = item.font()
                    font.setBold(True)
                    item.setFont(font)
                    item.setBackground(QBrush(QColor("#1f6feb")))
                    item.setForeground(QBrush(QColor("#ffffff")))
                elif i > cur:
                    item.setForeground(QBrush(QColor("#8b949e")))
                self.list.addItem(item)
            if self.list.count() > 0:
                self.list.setCurrentRow(cur)
                current_item = self.list.item(cur)
                if current_item is not None:
                    self.list.scrollToItem(current_item)
            self.btn_undo.setEnabled(history.can_undo)
            self.btn_redo.setEnabled(history.can_redo)
        finally:
            self._refreshing = False

    def _on_item_clicked(self, item):
        if self._refreshing:
            return
        self.jump_requested.emit(self.list.row(item))