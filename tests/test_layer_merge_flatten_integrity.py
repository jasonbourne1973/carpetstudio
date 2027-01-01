import unittest

import numpy as np

from core.carpet_model import CarpetModel


class LayerMergeFlattenIntegrityTests(unittest.TestCase):
    @staticmethod
    def _area(shape, rows, cols):
        area = np.zeros(shape, dtype=bool)
        area[rows, cols] = True
        return area

    def _two_layer_model(self):
        model = CarpetModel(5, 4)
        base = model.layers[0]
        base.matrix[0, 0] = 1
        base.work_area = self._area((4, 5), slice(0, 2), slice(0, 3))

        model.layer_add("Overlay")
        top = model.layers.active
        top.matrix[0, 0] = 2
        top.matrix[2, 3] = 3
        top.mask[0, 0] = True
        top.mask[2, 3] = True
        top.work_area = self._area((4, 5), slice(2, 4), slice(2, 5))
        top.opacity = 0.35
        top.locked = True
        model.history.reset(model, "Initial two-layer state")
        return model

    def test_merge_down_preserves_design_composite_masks_and_work_areas(self):
        model = self._two_layer_model()
        before = model.layers.composite().copy()
        expected_work_area = (
            model.layers[0].work_area | model.layers[1].work_area
        )

        result_index = model.layer_merge_down()

        self.assertEqual(result_index, 0)
        self.assertEqual(len(model.layers), 1)
        np.testing.assert_array_equal(model.matrix, before)
        self.assertTrue(model.layers[0].mask.all())
        np.testing.assert_array_equal(
            model.layers[0].work_area, expected_work_area
        )
        self.assertEqual(model.layers[0].name, "لایه پایه")

    def test_merge_undo_redo_restores_layer_structure_and_metadata(self):
        model = self._two_layer_model()
        before_composite = model.layers.composite().copy()
        top_matrix = model.layers[1].matrix.copy()
        top_mask = model.layers[1].mask.copy()
        top_work_area = model.layers[1].work_area.copy()

        model.layer_merge_down()
        self.assertEqual(len(model.layers), 1)

        self.assertTrue(model.undo())
        self.assertEqual(len(model.layers), 2)
        self.assertEqual(model.layers.active_index, 1)
        self.assertEqual(model.layers[1].name, "Overlay")
        self.assertEqual(model.layers[1].opacity, 0.35)
        self.assertTrue(model.layers[1].locked)
        np.testing.assert_array_equal(model.layers[1].matrix, top_matrix)
        np.testing.assert_array_equal(model.layers[1].mask, top_mask)
        np.testing.assert_array_equal(
            model.layers[1].work_area, top_work_area
        )
        np.testing.assert_array_equal(
            model.layers.composite(), before_composite
        )

        self.assertTrue(model.redo())
        self.assertEqual(len(model.layers), 1)
        self.assertEqual(model.layers.active_index, 0)
        np.testing.assert_array_equal(
            model.layers.composite(), before_composite
        )

    def test_merge_rejects_different_visibility_without_pending_history(self):
        model = self._two_layer_model()
        model.layers[1].visible = False
        model.history.reset(model, "Hidden overlay")
        before = model.layers.composite().copy()

        with self.assertRaisesRegex(ValueError, "نمایش دو لایه یکسان نیست"):
            model.layer_merge_down()

        self.assertEqual(len(model.layers), 2)
        self.assertFalse(model.history.can_undo)
        np.testing.assert_array_equal(model.layers.composite(), before)

    def test_flatten_uses_visible_composite_and_visible_work_areas(self):
        model = self._two_layer_model()
        model.layers[0].visible = False
        visible_area = model.layers[1].work_area.copy()
        expected = model.layers.composite().copy()
        model.history.reset(model, "Hidden base")

        model.layer_flatten()

        self.assertEqual(len(model.layers), 1)
        np.testing.assert_array_equal(model.matrix, expected)
        np.testing.assert_array_equal(model.layers[0].work_area, visible_area)
        self.assertTrue(model.layers[0].visible)
        self.assertTrue(model.layers[0].mask.all())

    def test_flatten_undo_redo_restores_hidden_layers_and_work_areas(self):
        model = self._two_layer_model()
        model.layers[0].visible = False
        model.history.reset(model, "Before flatten")
        expected = model.layers.composite().copy()
        base_area = model.layers[0].work_area.copy()
        top_area = model.layers[1].work_area.copy()

        model.layer_flatten()
        self.assertEqual(len(model.layers), 1)

        self.assertTrue(model.undo())
        self.assertEqual(len(model.layers), 2)
        self.assertFalse(model.layers[0].visible)
        np.testing.assert_array_equal(model.layers[0].work_area, base_area)
        np.testing.assert_array_equal(model.layers[1].work_area, top_area)
        np.testing.assert_array_equal(model.layers.composite(), expected)

        self.assertTrue(model.redo())
        self.assertEqual(len(model.layers), 1)
        np.testing.assert_array_equal(model.matrix, expected)
        np.testing.assert_array_equal(model.layers[0].work_area, top_area)


if __name__ == "__main__":
    unittest.main()
