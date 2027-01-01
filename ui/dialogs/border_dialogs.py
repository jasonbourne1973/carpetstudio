# -*- coding: utf-8 -*-
"""دیالوگ‌های فاز ۱۱: حاشیه موتیف‌دار."""
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout,
    QHBoxLayout, QLabel, QMessageBox, QSpinBox, QVBoxLayout,
)
from core import motif_library


class MotifBorderDialog(QDialog):
    """گفت‌وگوی حاشیه موتیف‌دار: انتخاب موتیف، فاصله، حاشیه و ضلع‌ها."""

    def __init__(self, lib_path, parent=None):
        super().__init__(parent)
        self.setWindowTitle("حاشیه موتیف‌دار")
        self.lib_path = lib_path
        self.motifs = motif_library.list_motifs(lib_path)

        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.cmb_motif = QComboBox()
        for m in self.motifs:
            self.cmb_motif.addItem(f"{m['name']} ({m['width']}×{m['height']})", m["name"])
        self.cmb_motif.currentIndexChanged.connect(self._refresh_dims)
        form.addRow("موتیف:", self.cmb_motif)
        self.lbl_dims = QLabel("—")
        form.addRow("ابعاد موتیف:", self.lbl_dims)

        self.spin_gap = QSpinBox()
        self.spin_gap.setRange(0, 200)
        self.spin_gap.setValue(2)
        self.spin_gap.setSuffix(" گره")
        form.addRow("فاصله بین موتیف‌ها:", self.spin_gap)
        self.spin_margin = QSpinBox()
        self.spin_margin.setRange(0, 500)
        self.spin_margin.setValue(0)
        self.spin_margin.setSuffix(" گره")
        form.addRow("حاشیه از لبه:", self.spin_margin)
        layout.addLayout(form)

        row = QHBoxLayout()
        self.chk_top = QCheckBox("بالا")
        self.chk_bottom = QCheckBox("پایین")
        self.chk_left = QCheckBox("چپ")
        self.chk_right = QCheckBox("راست")
        for c in (self.chk_top, self.chk_bottom, self.chk_left, self.chk_right):
            c.setChecked(True)
            c.toggled.connect(self._update_ok)
            row.addWidget(c)
        layout.addLayout(row)

        self.chk_transparent = QCheckBox("پس‌زمینه موتیف شفاف باشد")
        self.chk_transparent.setChecked(True)
        layout.addWidget(self.chk_transparent)
        self.chk_clean = QCheckBox("گوشه تمیز (ستون‌ها با سطرها تداخل نکنند)")
        self.chk_clean.setChecked(True)
        layout.addWidget(self.chk_clean)
        self.chk_rotate = QCheckBox("چرخش ۹۰ درجه موتیف‌های ستون چپ/راست")
        self.chk_rotate.setChecked(False)
        layout.addWidget(self.chk_rotate)

        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.btn_ok = self.buttons.button(QDialogButtonBox.Ok)
        self.btn_ok.setText("تأیید")
        self.buttons.button(QDialogButtonBox.Cancel).setText("انصراف")
        self.buttons.accepted.connect(self._on_accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)

        self._refresh_dims()
        self._update_ok()

    def _refresh_dims(self):
        data = motif_library.get_motif(self.lib_path, self.current_name())
        self.lbl_dims.setText(f"{data[1]}×{data[2]} گره" if data else "—")

    def current_name(self):
        return self.cmb_motif.currentData()

    def _update_ok(self):
        if self.btn_ok is not None:
            self.btn_ok.setEnabled(self.cmb_motif.count() > 0)

    def _sides(self):
        return (self.chk_top.isChecked() or self.chk_bottom.isChecked()
                or self.chk_left.isChecked() or self.chk_right.isChecked())

    def _on_accept(self):
        if self.cmb_motif.count() == 0:
            QMessageBox.warning(self, "کتابخانه خالی", "هیچ موتیفی در کتابخانه نیست.")
            return
        if not self._sides():
            QMessageBox.warning(self, "بدون ضلع", "حداقل یک ضلع را انتخاب کنید.")
            return
        self.accept()

    def get_values(self):
        return {
            "name": self.current_name(),
            "gap": self.spin_gap.value(),
            "margin": self.spin_margin.value(),
            "top": self.chk_top.isChecked(),
            "bottom": self.chk_bottom.isChecked(),
            "left": self.chk_left.isChecked(),
            "right": self.chk_right.isChecked(),
            "transparent": self.chk_transparent.isChecked(),
            "rotate_vertical": self.chk_rotate.isChecked(),
            "clean_corners": self.chk_clean.isChecked(),
        }