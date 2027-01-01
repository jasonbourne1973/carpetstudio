import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("CARPETSTUDIO_NO_DIALOGS", "1")

import numpy as np
from PySide6.QtWidgets import QApplication

from core.carpet_model import CarpetModel
from ui.canvas import KnotCanvas


class EditMaskGuardIntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_work_area_and_color_lock_are_enforced_by_canvas_delete(self):
        model = CarpetModel(8, 8)
        model.matrix[:, :] = 2
        model.matrix[0:4, 0:4] = 1

        for color in model.palette:
            color["checked"] = color["id"] == 1
        model.guard.lock_to_checked_colors = True

        work_area = np.zeros((8, 8), dtype=bool)
        work_area[2:4, 2:4] = True
        model.layers.active.work_area = work_area

        canvas = KnotCanvas()
        canvas.model = model
        canvas.selection_start = (0, 0)
        canvas.selection_end = (3, 3)
        canvas.has_active_selection = True
        canvas.sync_guard_region()
        canvas.delete_selection()

        self.assertTrue(np.all(model.matrix[2:4, 2:4] == 0))
        self.assertTrue(np.all(model.matrix[0:2, 0:4] == 1))
        self.assertTrue(np.all(model.matrix[2:4, 0:2] == 1))

    def test_locked_layer_blocks_all_guarded_writes(self):
        model = CarpetModel(8, 8)
        model.layers.active.locked = True
        self.assertFalse(model.guard.allows(3, 3))
        target = np.ones((8, 8), dtype=bool)
        self.assertEqual(model.guard.write_masked(target, 1), 0)
        self.assertTrue(np.all(model.matrix == 0))

    def test_selection_transform_is_blocked_if_source_leaves_work_area(self):
        model = CarpetModel(6, 6)
        model.matrix[1:3, 1:3] = 1
        work_area = np.zeros((6, 6), dtype=bool)
        work_area[1:2, 1:3] = True
        model.layers.active.work_area = work_area

        canvas = KnotCanvas()
        canvas.model = model
        canvas.selection_start = (1, 1)
        canvas.selection_end = (2, 2)
        canvas.has_active_selection = True
        canvas.sync_guard_region()
        before = model.matrix.copy()

        canvas.rotate_selection(1)
        self.assertTrue(np.array_equal(model.matrix, before))

    def test_fill_selection_and_frame_border_are_work_area_limited(self):
        model = CarpetModel(6, 6)
        work_area = np.zeros((6, 6), dtype=bool)
        work_area[1:3, 1:3] = True
        model.layers.active.work_area = work_area

        canvas = KnotCanvas()
        canvas.model = model
        canvas.active_color_id = 2
        canvas.selection_start = (0, 0)
        canvas.selection_end = (3, 3)
        canvas.has_active_selection = True
        canvas.sync_guard_region()
        canvas.fill_selection_with_active_color()

        self.assertTrue(np.all(model.matrix[1:3, 1:3] == 2))
        self.assertEqual(int(np.count_nonzero(model.matrix == 2)), 4)

        canvas.clear_selection()
        model.layers.active.work_area = np.zeros((6, 6), dtype=bool)
        model.layers.active.work_area[0, 0] = True
        canvas.active_color_id = 3
        canvas.frame_border(1, top=True, bottom=False, left=False, right=False)
        self.assertEqual(int(model.matrix[0, 0]), 3)
        self.assertTrue(np.all(model.matrix[0, 1:] == 0))

    def test_explicit_import_write_still_respects_work_area(self):
        model = CarpetModel(8, 8)
        for color in model.palette:
            color["checked"] = False
        model.guard.lock_to_checked_colors = True
        model.guard.set_region_rect(0, 0, 1, 1)

        work_area = np.zeros((8, 8), dtype=bool)
        work_area[4:6, 4:6] = True
        model.layers.active.work_area = work_area
        patch = np.full((2, 2), 1, dtype=np.uint8)

        self.assertEqual(
            model.guard.write_region(0, 0, patch,
                                     respect_color=False,
                                     respect_selection=False), 0)
        self.assertEqual(
            model.guard.write_region(4, 4, patch,
                                     respect_color=False,
                                     respect_selection=False), 4)
        self.assertTrue(np.all(model.matrix[4:6, 4:6] == 1))

    def test_region_write_obeys_work_area(self):
        model = CarpetModel(8, 8)
        work_area = np.zeros((8, 8), dtype=bool)
        work_area[6:8, 6:8] = True
        model.layers.active.work_area = work_area

        patch = np.full((2, 2), 3, dtype=np.uint8)
        self.assertEqual(model.guard.write_region(0, 0, patch), 0)
        self.assertTrue(np.all(model.matrix[0:2, 0:2] == 0))
        self.assertEqual(model.guard.write_region(6, 6, patch), 4)
        self.assertTrue(np.all(model.matrix[6:8, 6:8] == 3))


if __name__ == "__main__":
    unittest.main()
