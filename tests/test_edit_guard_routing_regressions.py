import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("CARPETSTUDIO_NO_DIALOGS", "1")

import numpy as np
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

from core.carpet_model import CarpetModel
from ui.canvas import KnotCanvas
from ui.layers_dock import LayersDock
import ui.phase6_integration as phase6


class EditGuardRoutingRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_custom_layer_work_area_does_not_replace_user_selection(self):
        model = CarpetModel(8, 8)
        selection = np.zeros((8, 8), dtype=bool)
        selection[0:2, 0:2] = True
        model.guard.set_region_mask(selection)

        dock = LayersDock(model)
        with patch("ui.dialogs.new_layer_dialog.NewLayerDialog") as dialog_cls:
            dialog = dialog_cls.return_value
            dialog.exec.return_value = QDialog.DialogCode.Accepted
            dialog.result_data.return_value = {
                "name": "محدوده سفارشی",
                "mode": "custom",
                "box": (4, 4, 6, 6),
            }
            dock.add_layer()

        np.testing.assert_array_equal(model.guard._region_mask, selection)
        self.assertTrue(model.layers.active.work_area[4:7, 4:7].all())
        self.assertFalse(model.guard.active_mask()[4:7, 4:7].any())

    def test_free_rotation_clears_visual_and_guard_selection(self):
        canvas = KnotCanvas()
        canvas.model = CarpetModel(12, 8)
        canvas.selection_start = (1, 1)
        canvas.selection_end = (4, 4)
        canvas.has_active_selection = True
        canvas.sync_guard_region()
        self.assertIsNotNone(canvas.model.guard.active_mask())

        class AcceptedRotateDialog:
            def __init__(self, _model, _parent):
                self.angle = 17.0
                self.expand = True
                self.fill_id = 0

            def exec(self):
                return QDialog.DialogCode.Accepted

        status = SimpleNamespace(showMessage=lambda *_args, **_kwargs: None)
        window = SimpleNamespace(canvas=canvas, statusBar=lambda: status)
        with patch.object(phase6, "FreeRotateDialog", AcceptedRotateDialog):
            with patch.object(phase6.QMessageBox, "question",
                              return_value=QMessageBox.Yes):
                phase6.open_free_rotate(window)

        self.assertFalse(canvas.has_active_selection)
        self.assertIsNone(canvas.selection_mask)
        self.assertIsNone(canvas.model.guard.active_mask())

    def test_first_edit_after_layer_duplication_updates_ownership_mask(self):
        model = CarpetModel(8, 8)
        model.layer_add("Overlay")
        model.set_knot(1, 1, 1)
        model.sync_active_mask()
        self.assertTrue(model.layers.active.mask[1, 1])

        model.layer_duplicate()
        self.assertTrue(model.set_knot(4, 4, 2))
        model.sync_active_mask()

        self.assertTrue(model.layers.active.mask[4, 4])
        self.assertEqual(int(model.composite_matrix[4, 4]), 2)

    def test_undo_does_not_reintroduce_layer_ownership(self):
        model = CarpetModel(8, 8)
        model.layer_add("Overlay")
        model.save_undo_state("paint overlay")
        model.set_knot(3, 3, 2)
        model.sync_active_mask()
        self.assertTrue(model.layers.active.mask[3, 3])

        self.assertTrue(model.undo())
        self.assertFalse(model.layers.active.mask[3, 3])
        self.assertEqual(int(model.composite_matrix[3, 3]), 0)
        self.assertFalse(model.layers.active.mask[3, 3])

    def test_apply_matrix_preserves_partial_layer_ownership(self):
        model = CarpetModel(8, 8)
        model.layer_add("Overlay")
        new_matrix = model.matrix.copy()
        new_matrix[2, 5] = 3

        self.assertEqual(model.guard.apply_matrix(new_matrix), 1)
        self.assertTrue(model.layers.active.mask[2, 5])
        self.assertEqual(int(model.layers.active.mask.sum()), 1)
        self.assertEqual(int(model.composite_matrix[2, 5]), 3)


if __name__ == "__main__":
    unittest.main()
