# -*- coding: utf-8 -*-
"""
پنجره مدیریت کلیدهای میانبر — فاز ۶
=======================================
جدولی از همه کارهای برنامه که می‌توانید کلید میانبر هرکدام را عوض کنید.
تداخل‌ها با رنگ قرمز مشخص می‌شوند.
"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QTreeWidget, QTreeWidgetItem,
    QPushButton, QLabel, QLineEdit, QMessageBox, QKeySequenceEdit, QWidget
)
from PySide6.QtGui import QKeySequence, QColor
from PySide6.QtCore import Qt

from core.shortcut_manager import ShortcutManager


class ShortcutDialog(QDialog):

    def __init__(self, manager: ShortcutManager, parent=None):
        super().__init__(parent)
        self.setWindowTitle("مدیریت کلیدهای میانبر")
        self.resize(680, 620)
        self.setLayoutDirection(Qt.RightToLeft)
        self.mgr = manager
        self._map = manager.current_map()
        self._items = {}
        self._build()
        self.reload()

    # =================================================================
    def _build(self):
        v = QVBoxLayout(self)

        info = QLabel(
            "روی ستون «کلید میانبر» دوبار کلیک کنید و کلید دلخواه را فشار دهید.\n"
            "برای پاک کردن یک میانبر، کادر را خالی بگذارید."
        )
        info.setStyleSheet("color:#8b949e; padding:4px;")
        v.addWidget(info)

        self.edit_filter = QLineEdit()
        self.edit_filter.setPlaceholderText("🔍 جستجو در نام کارها...")
        self.edit_filter.textChanged.connect(self._apply_filter)
        v.addWidget(self.edit_filter)

        self.tree = QTreeWidget()
        self.tree.setColumnCount(2)
        self.tree.setHeaderLabels(["کار", "کلید میانبر"])
        self.tree.setColumnWidth(0, 400)
        self.tree.itemDoubleClicked.connect(self._edit_item)
        v.addWidget(self.tree, 1)

        self.lbl_conflict = QLabel("")
        self.lbl_conflict.setWordWrap(True)
        self.lbl_conflict.setStyleSheet(
            "color:#f85149; padding:4px; font-size:12px;")
        v.addWidget(self.lbl_conflict)

        row = QHBoxLayout()
        b_apply = QPushButton("✔ ذخیره و اعمال")
        b_apply.setObjectName("PrimaryButton")
        b_apply.clicked.connect(self.apply_all)
        row.addWidget(b_apply)

        b_reset = QPushButton("↺ بازگشت به حالت کارخانه")
        b_reset.clicked.connect(self.reset_factory)
        row.addWidget(b_reset)

        b_close = QPushButton("بستن")
        b_close.clicked.connect(self.reject)
        row.addWidget(b_close)
        v.addLayout(row)

    # =================================================================
    def reload(self):
        self.tree.clear()
        self._items.clear()
        groups = {}
        for name, action in self.mgr.iter_actions():
            g = self.mgr.group_of(name)
            groups.setdefault(g, []).append((name, action))

        for gname in sorted(groups):
            parent = QTreeWidgetItem([gname, ""])
            f = parent.font(0)
            f.setBold(True)
            parent.setFont(0, f)
            parent.setFlags(Qt.ItemIsEnabled)
            self.tree.addTopLevelItem(parent)
            for name, action in sorted(groups[gname],
                                       key=lambda t: t[1].text()):
                label = action.text().replace("&", "")
                it = QTreeWidgetItem([label, self._map.get(name, "")])
                it.setData(0, Qt.UserRole, name)
                parent.addChild(it)
                self._items[name] = it
            parent.setExpanded(True)
        self._check_conflicts()

    def _apply_filter(self, text: str):
        text = text.strip().lower()
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            visible_any = False
            for j in range(top.childCount()):
                ch = top.child(j)
                ok = (not text) or (text in ch.text(0).lower())
                ch.setHidden(not ok)
                visible_any = visible_any or ok
            top.setHidden(not visible_any)

    # =================================================================
    def _edit_item(self, item, column):
        name = item.data(0, Qt.UserRole)
        if not name:
            return
        dlg = _KeyGrabDialog(item.text(0), item.text(1), self)
        if dlg.exec() == QDialog.Accepted:
            seq = dlg.result_sequence()
            self._map[name] = seq
            item.setText(1, seq)
            self._check_conflicts()

    def _check_conflicts(self):
        conflicts = self.mgr.find_conflicts(self._map)
        for name, it in self._items.items():
            it.setForeground(1, QColor("#c9d1d9"))
        if not conflicts:
            self.lbl_conflict.setText("")
            return
        msgs = []
        for key, names in conflicts.items():
            labels = []
            for n in names:
                if n in self._items:
                    self._items[n].setForeground(1, QColor("#f85149"))
                    labels.append(self._items[n].text(0))
            msgs.append(f"«{key}» برای: {' و '.join(labels)}")
        self.lbl_conflict.setText(
            "⚠ تداخل کلید — این‌ها با یک کلید تعریف شده‌اند:\n" +
            "\n".join(msgs))

    # =================================================================
    def apply_all(self):
        conflicts = self.mgr.find_conflicts(self._map)
        if conflicts:
            ans = QMessageBox.question(
                self, "تداخل کلید",
                "چند کلید تکراری وجود دارد و ممکن است درست کار نکنند.\n"
                "با این حال ذخیره شود؟",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if ans != QMessageBox.Yes:
                return
        n = self.mgr.apply_map(self._map, save=True)
        QMessageBox.information(
            self, "ذخیره شد",
            f"{n} کلید میانبر ذخیره و اعمال شد.\n"
            "این تنظیمات دفعه بعد هم به خاطر می‌ماند.")
        self.accept()

    def reset_factory(self):
        ans = QMessageBox.question(
            self, "بازگشت به حالت کارخانه",
            "همه کلیدهای میانبر به حالت اولیه برمی‌گردند. مطمئنید؟",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if ans != QMessageBox.Yes:
            return
        self.mgr.reset_to_factory()
        self._map = self.mgr.current_map()
        self.reload()


# ===========================================================================
class _KeyGrabDialog(QDialog):
    """پنجره کوچک گرفتن کلید از کاربر."""

    def __init__(self, action_label: str, current: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("انتخاب کلید میانبر")
        self.setLayoutDirection(Qt.RightToLeft)
        self.resize(380, 170)

        v = QVBoxLayout(self)
        v.addWidget(QLabel(f"کار: <b>{action_label}</b>"))
        v.addWidget(QLabel("کلید یا ترکیب کلید دلخواه را فشار دهید:"))

        self.grab = QKeySequenceEdit()
        if current:
            self.grab.setKeySequence(QKeySequence(current))
        v.addWidget(self.grab)

        row = QHBoxLayout()
        b_ok = QPushButton("تأیید")
        b_ok.setObjectName("PrimaryButton")
        b_ok.clicked.connect(self.accept)
        row.addWidget(b_ok)

        b_clear = QPushButton("پاک کردن میانبر")
        b_clear.clicked.connect(lambda: self.grab.setKeySequence(QKeySequence()))
        row.addWidget(b_clear)

        b_cancel = QPushButton("انصراف")
        b_cancel.clicked.connect(self.reject)
        row.addWidget(b_cancel)
        v.addLayout(row)

    def result_sequence(self) -> str:
        return self.grab.keySequence().toString()
