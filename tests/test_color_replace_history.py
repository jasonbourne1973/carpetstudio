import unittest

import numpy as np

from core.carpet_model import CarpetModel


class ColorReplaceHistoryTests(unittest.TestCase):
    def test_masked_replace_obeys_guard_and_supports_undo_redo(self):
        model = CarpetModel(6, 6)
        model.matrix[:, :] = 1
        for color in model.palette:
            color["checked"] = color["id"] == 1
        model.guard.lock_to_checked_colors = True

        work_area = np.zeros((6, 6), dtype=bool)
        work_area[:2, :2] = True
        model.layers.active.work_area = work_area

        changed = model.replace_color_masked(1, 2)
        self.assertEqual(changed, 4)
        self.assertTrue(np.all(model.matrix[:2, :2] == 2))
        self.assertTrue(np.all(model.matrix[2:, :] == 1))

        self.assertTrue(model.undo())
        self.assertTrue(np.all(model.matrix == 1))
        self.assertTrue(model.redo())
        self.assertTrue(np.all(model.matrix[:2, :2] == 2))
        self.assertTrue(np.all(model.matrix[2:, :] == 1))

    def test_global_replace_does_not_delete_color_still_used_on_another_layer(self):
        model = CarpetModel(5, 5)
        model.matrix[:, :] = 1
        model.layer_add("Overlay")
        model.layers.active.matrix[0, 0] = 1
        model.layers.active.mask[0, 0] = True

        self.assertTrue(model.replace_color(1, 2, delete_from_palette=True))
        self.assertEqual(int(model.layers.active.matrix[0, 0]), 2)
        self.assertIsNotNone(model.get_color_by_id(1))
        self.assertTrue(np.all(model.layers.layers[0].matrix == 1))

    def test_global_replace_deletes_unused_color_and_undo_restores_palette(self):
        model = CarpetModel(5, 5)
        model.matrix[:, :] = 1
        self.assertTrue(model.replace_color(1, 2, delete_from_palette=True))
        self.assertIsNone(model.get_color_by_id(1))
        self.assertTrue(model.undo())
        self.assertIsNotNone(model.get_color_by_id(1))
        self.assertTrue(np.all(model.matrix == 1))


if __name__ == "__main__":
    unittest.main()
