import gc
import random
import unittest
import weakref

import numpy as np

from core.carpet_model import CarpetModel
from core.history_manager import HistoryManager


class HistoryManagerIntegrityTests(unittest.TestCase):
    def _edit(self, model, label, x, color_id):
        model.save_undo_state(label)
        model.matrix[0, x] = color_id
        model.history.commit(model)

    def test_history_labels_match_reachable_states_before_and_after_undo_redo(self):
        model = CarpetModel(8, 4)
        model.history.reset(model, "شروع")
        self._edit(model, "رنگ اول", 0, 1)
        self._edit(model, "رنگ دوم", 1, 2)

        expected = ["شروع", "رنگ اول", "رنگ دوم"]
        self.assertEqual(model.history.display_labels(), expected)
        self.assertEqual(model.history.total_steps, len(expected))
        self.assertEqual(model.history.current_index, 2)

        self.assertTrue(model.undo())
        self.assertEqual(model.history.display_labels(), expected)
        self.assertEqual(model.history.current_index, 1)
        self.assertTrue(model.redo())
        self.assertEqual(model.history.display_labels(), expected)
        self.assertEqual(model.history.current_index, 2)

    def test_pending_operation_is_the_current_displayed_state(self):
        model = CarpetModel(5, 4)
        model.history.reset(model, "شروع")
        model.save_undo_state("نقاشی")
        model.matrix[0, 0] = 1

        self.assertEqual(model.history.display_labels(), ["شروع", "نقاشی"])
        self.assertEqual(model.history.current_index, 1)
        self.assertEqual(model.history.total_steps, 2)

        model.history.commit(model)
        self.assertEqual(model.history.display_labels(), ["شروع", "نقاشی"])
        self.assertEqual(model.history.current_index, 1)

    def test_active_layer_change_supports_undo_redo(self):
        model = CarpetModel(5, 4)
        model.layers.add_layer("Overlay")
        model.history.reset(model, "دو لایه")
        model.save_undo_state("تغییر لایه فعال")
        model.layers.set_active(0)
        model.history.commit(model)

        self.assertEqual(model.layers.active_index, 0)
        self.assertTrue(model.undo())
        self.assertEqual(model.layers.active_index, 1)
        self.assertTrue(model.redo())
        self.assertEqual(model.layers.active_index, 0)

    def test_layer_metadata_snapshot_restores_visibility_opacity_and_lock(self):
        model = CarpetModel(5, 4)
        model.layers.add_layer("Overlay")
        model.history.reset(model, "وضعیت اولیه")
        model.save_undo_state("تغییر مشخصات لایه")
        layer = model.layers.active
        layer.visible = False
        layer.opacity = 0.4
        layer.locked = True
        model.history.commit(model)

        self.assertTrue(model.undo())
        layer = model.layers.active
        self.assertTrue(layer.visible)
        self.assertEqual(layer.opacity, 1.0)
        self.assertFalse(layer.locked)

        self.assertTrue(model.redo())
        layer = model.layers.active
        self.assertFalse(layer.visible)
        self.assertEqual(layer.opacity, 0.4)
        self.assertTrue(layer.locked)

    def test_new_operation_discards_redo_branch(self):
        model = CarpetModel(8, 4)
        model.history.reset(model, "شروع")
        self._edit(model, "اول", 0, 1)
        self._edit(model, "دوم", 1, 2)
        self.assertTrue(model.undo())
        self.assertTrue(model.history.can_redo)

        self._edit(model, "شاخه جدید", 2, 3)
        self.assertFalse(model.history.can_redo)
        self.assertFalse(model.redo())
        self.assertEqual(int(model.matrix[0, 2]), 3)
        self.assertEqual(
            model.history.display_labels(),
            ["شروع", "اول", "شاخه جدید"],
        )

    def test_noop_operation_after_undo_preserves_redo_branch(self):
        model = CarpetModel(8, 4)
        model.history.reset(model, "شروع")
        self._edit(model, "اول", 0, 1)
        self._edit(model, "دوم", 1, 2)
        self.assertTrue(model.undo())
        self.assertTrue(model.history.can_redo)

        model.save_undo_state("عملیات بدون تغییر")
        model.history.commit(model)
        self.assertTrue(model.history.can_redo)
        self.assertTrue(model.redo())
        self.assertEqual(int(model.matrix[0, 1]), 2)

    def test_noop_does_not_create_a_history_entry(self):
        model = CarpetModel(5, 4)
        model.history.reset(model, "شروع")
        model.save_undo_state("بدون تغییر")
        model.history.commit(model)

        self.assertFalse(model.history.can_undo)
        self.assertEqual(model.history.total_steps, 1)
        self.assertEqual(model.history.display_labels(), ["شروع"])

    def test_entry_limit_advances_the_reachable_base_label(self):
        model = CarpetModel(8, 4)
        model.history = HistoryManager(max_entries=5)
        model.history.reset(model, "شروع")
        for i in range(1, 7):
            self._edit(model, "عملیات %d" % i, i - 1, i)

        self.assertEqual(model.history.total_steps, 5)
        self.assertEqual(
            model.history.display_labels(),
            ["عملیات 2", "عملیات 3", "عملیات 4", "عملیات 5", "عملیات 6"],
        )
        self.assertEqual(model.history.current_index, 4)

    def test_memory_limit_is_enforced_after_undo_across_redo_stack(self):
        model = CarpetModel(5, 4)
        model.history = HistoryManager(max_entries=5, max_bytes=100_000)
        model.history.reset(model, "شروع")
        self._edit(model, "تغییر", 0, 1)
        self.assertTrue(model.undo())
        self.assertTrue(model.history.can_redo)

        model.history.max_bytes = 1
        model.history._enforce_cap()
        self.assertLessEqual(model.history.memory_usage(), 1)
        self.assertFalse(model.history.can_redo)


    def test_add_duplicate_move_and_remove_layer_round_trip(self):
        model = CarpetModel(5, 4)
        model.history.reset(model, "یک لایه")
        original_names = [layer.name for layer in model.layers]

        model.save_undo_state("افزودن لایه")
        model.layers.add_layer("Overlay")
        model.on_layers_changed()
        model.history.commit(model)
        self.assertEqual(len(model.layers), 2)
        self.assertTrue(model.undo())
        self.assertEqual([layer.name for layer in model.layers], original_names)
        self.assertTrue(model.redo())
        self.assertEqual([layer.name for layer in model.layers], ["لایه پایه", "Overlay"])

        model.save_undo_state("تکثیر لایه")
        model.layers.duplicate_layer(1)
        model.on_layers_changed()
        model.history.commit(model)
        self.assertEqual(len(model.layers), 3)
        self.assertTrue(model.undo())
        self.assertEqual(len(model.layers), 2)
        self.assertTrue(model.redo())
        self.assertEqual(len(model.layers), 3)

        before_move = [layer.name for layer in model.layers]
        expected_move = before_move.copy()
        expected_move[0], expected_move[1] = expected_move[1], expected_move[0]
        model.save_undo_state("جابجایی لایه")
        model.layers.move_layer(0, 1)
        model.on_layers_changed()
        model.history.commit(model)
        self.assertEqual([layer.name for layer in model.layers], expected_move)
        self.assertTrue(model.undo())
        self.assertEqual([layer.name for layer in model.layers], before_move)
        self.assertTrue(model.redo())
        self.assertEqual([layer.name for layer in model.layers], expected_move)

        model.save_undo_state("حذف لایه")
        model.layers.remove_layer(1)
        model.on_layers_changed()
        model.history.commit(model)
        self.assertEqual(len(model.layers), 2)
        self.assertTrue(model.undo())
        self.assertEqual(len(model.layers), 3)
        self.assertTrue(model.redo())
        self.assertEqual(len(model.layers), 2)

    def test_work_area_change_is_restored_with_structural_history(self):
        model = CarpetModel(6, 5)
        model.history.reset(model, "بدون محدوده")
        model.save_undo_state("تعریف محدوده کاری")
        area = np.zeros((5, 6), dtype=bool)
        area[1:4, 2:5] = True
        model.layers.active.work_area = area.copy()
        model.history.commit(model)

        np.testing.assert_array_equal(model.layers.active.work_area, area)
        self.assertTrue(model.undo())
        self.assertIsNone(model.layers.active.work_area)
        self.assertTrue(model.redo())
        np.testing.assert_array_equal(model.layers.active.work_area, area)

    def test_memory_usage_includes_pending_full_capture_and_palette(self):
        model = CarpetModel(80, 60)
        model.history = HistoryManager(max_entries=5, max_bytes=10_000_000)
        model.history.reset(model, "شروع")
        baseline = model.history.memory_usage()

        model.save_undo_state("عملیات در انتظار")
        pending_usage = model.history.memory_usage()

        self.assertGreater(pending_usage, baseline)
        self.assertGreater(pending_usage, model.matrix.nbytes)
        self.assertIn("عملیات در انتظار", model.history.display_labels())
        self.assertIn("در انتظار ثبت", model.history.memory_report())
        model.matrix[0, 0] = 3

        model.history.commit(model)
        committed_usage = model.history.memory_usage()
        self.assertGreater(committed_usage, 0)
        self.assertLess(committed_usage, pending_usage)

    def test_pending_snapshot_over_budget_is_reported_without_losing_undo(self):
        model = CarpetModel(40, 30)
        model.history = HistoryManager(max_entries=5, max_bytes=1)
        model.history.reset(model, "شروع")
        model.save_undo_state("ویرایش بزرگ")
        model.matrix[0, 0] = 4

        self.assertGreater(model.history.memory_usage(), model.history.max_bytes)
        self.assertIn("بالاتر از سقف", model.history.memory_report())
        model.history.max_bytes = 100_000
        model.history.commit(model)
        self.assertTrue(model.history.can_undo)
        self.assertTrue(model.undo())
        self.assertEqual(int(model.matrix[0, 0]), 0)

    def test_reset_releases_unused_base_snapshot_copies(self):
        model = CarpetModel(20, 15)
        model.history.reset(model, "شروع")
        self.assertFalse(hasattr(model.history, "_base_snapshot"))
        self.assertFalse(hasattr(model.history, "_base_palette"))
        self.assertFalse(hasattr(model.history, "_base_dims"))

    def test_large_project_diff_full_diff_transition_round_trip(self):
        model = CarpetModel(1200, 800)
        model.history = HistoryManager(
            max_entries=8, max_bytes=64 * 1024 * 1024
        )
        model.history.reset(model, "نقشه بزرگ")
        initial = model.matrix.copy()

        # Small edit uses the differential representation.
        self._edit(model, "تغییر نقطه‌ای", 0, 1)
        self.assertEqual(model.history.past[-1].kind, "diff")
        after_first = model.matrix.copy()

        # A broad edit crosses the full-snapshot threshold.
        model.save_undo_state("تغییر گسترده")
        model.matrix.ravel()[:400_000] = 2
        model.history.commit(model)
        self.assertEqual(model.history.past[-1].kind, "full")
        after_second = model.matrix.copy()

        # A small edit after a full snapshot must still be differential.
        model.save_undo_state("تغییر نهایی")
        model.matrix[799, 1199] = 3
        model.history.commit(model)
        self.assertEqual(model.history.past[-1].kind, "diff")
        final_state = model.matrix.copy()
        self.assertGreater(model.history.memory_usage(), 0)

        self.assertTrue(model.undo())
        np.testing.assert_array_equal(model.matrix, after_second)
        self.assertTrue(model.undo())
        np.testing.assert_array_equal(model.matrix, after_first)
        self.assertTrue(model.undo())
        np.testing.assert_array_equal(model.matrix, initial)

        self.assertTrue(model.redo())
        np.testing.assert_array_equal(model.matrix, after_first)
        self.assertTrue(model.redo())
        np.testing.assert_array_equal(model.matrix, after_second)
        self.assertTrue(model.redo())
        np.testing.assert_array_equal(model.matrix, final_state)

    def test_jump_to_every_reachable_state_and_reject_invalid_indices(self):
        model = CarpetModel(12, 8)
        model.history = HistoryManager(max_entries=40)
        model.history.reset(model, "شروع")
        states = [model.matrix.copy()]

        for i in range(1, 16):
            self._edit(model, "مرحله %02d" % i, i % 12, (i % 5) + 1)
            states.append(model.matrix.copy())

        for target in list(range(len(states))) + list(reversed(range(len(states)))):
            model.history.jump_to(model, target)
            self.assertEqual(model.history.current_index, target)
            np.testing.assert_array_equal(model.matrix, states[target])
            self.assertEqual(len(model.history.display_labels()),
                             model.history.total_steps)

        before = model.matrix.copy()
        current = model.history.current_index
        self.assertFalse(model.history.jump_to(model, -1))
        self.assertFalse(model.history.jump_to(model, len(states)))
        self.assertEqual(model.history.current_index, current)
        np.testing.assert_array_equal(model.matrix, before)

    def test_deterministic_random_edit_undo_redo_jump_sequence(self):
        rng = random.Random(73021)
        model = CarpetModel(32, 24)
        model.history = HistoryManager(max_entries=220)
        model.history.reset(model, "شروع")
        states = [model.matrix.copy()]
        cursor = 0

        for step in range(220):
            action = rng.random()
            if action < 0.56:
                y = rng.randrange(model.height)
                x = rng.randrange(model.width)
                old = int(model.matrix[y, x])
                color = (old + rng.randrange(1, 6)) % 6
                model.save_undo_state("ویرایش تصادفی %d" % step)
                model.matrix[y, x] = color
                model.history.commit(model)
                if not np.array_equal(model.matrix, states[cursor]):
                    states = states[:cursor + 1]
                    states.append(model.matrix.copy())
                    cursor += 1
            elif action < 0.76 and cursor > 0:
                self.assertTrue(model.undo())
                cursor -= 1
            elif action < 0.91 and cursor < len(states) - 1:
                self.assertTrue(model.redo())
                cursor += 1
            else:
                target = rng.randrange(len(states))
                model.history.jump_to(model, target)
                cursor = target

            self.assertEqual(model.history.current_index, cursor)
            np.testing.assert_array_equal(model.matrix, states[cursor])
            self.assertEqual(len(model.history.display_labels()),
                             model.history.total_steps)

    def test_reset_releases_pending_capture_arrays(self):
        model = CarpetModel(48, 36)
        model.history.reset(model, "شروع")
        model.save_undo_state("pending")
        retained = weakref.ref(
            model.history._pending["before"]["layers"][0]["matrix"]
        )
        self.assertIsNotNone(retained())
        model.history.reset(model, "بازنشانی")
        gc.collect()
        self.assertIsNone(retained())
        self.assertEqual(model.history.memory_usage(), 0)

    def test_clear_releases_committed_full_snapshot_arrays(self):
        model = CarpetModel(24, 18)
        model.history.reset(model, "شروع")
        model.save_undo_state("افزودن لایه")
        model.layers.add_layer("لایه دوم")
        model.on_layers_changed()
        model.history.commit(model)
        retained = weakref.ref(model.history.past[-1].payload[0][0][1])
        self.assertIsNotNone(retained())
        model.history.clear(model, "وضعیت فعلی")
        gc.collect()
        self.assertIsNone(retained())
        self.assertEqual(model.history.memory_usage(), 0)


    def test_all_layer_metadata_fields_round_trip_through_history(self):
        model = CarpetModel(7, 5)
        model.layers.add_layer("Overlay")
        model.history.reset(model, "وضعیت اولیه")
        layer = model.layers.active
        initial = (layer.name, layer.visible, layer.opacity, layer.locked,
                   layer.work_area)

        area = np.zeros((5, 7), dtype=bool)
        area[1:4, 2:6] = True
        model.save_undo_state("تغییر کامل مشخصات لایه")
        layer.name = "Overlay Renamed"
        layer.visible = False
        layer.opacity = 0.35
        layer.locked = True
        layer.work_area = area.copy()
        model.history.commit(model)

        self.assertEqual(layer.name, "Overlay Renamed")
        self.assertFalse(layer.visible)
        self.assertEqual(layer.opacity, 0.35)
        self.assertTrue(layer.locked)
        np.testing.assert_array_equal(layer.work_area, area)

        self.assertTrue(model.undo())
        restored = model.layers.active
        self.assertEqual(
            (restored.name, restored.visible, restored.opacity, restored.locked),
            initial[:4],
        )
        self.assertIsNone(restored.work_area)

        self.assertTrue(model.redo())
        restored = model.layers.active
        self.assertEqual(restored.name, "Overlay Renamed")
        self.assertFalse(restored.visible)
        self.assertEqual(restored.opacity, 0.35)
        self.assertTrue(restored.locked)
        np.testing.assert_array_equal(restored.work_area, area)

    def test_layer_metadata_noop_does_not_destroy_redo_branch(self):
        model = CarpetModel(5, 4)
        model.layers.add_layer("Overlay")
        model.history.reset(model, "شروع")
        model.save_undo_state("تغییر نام")
        model.layers.active.name = "Renamed"
        model.history.commit(model)
        self.assertTrue(model.undo())
        self.assertTrue(model.history.can_redo)

        model.save_undo_state("تغییر بدون اثر")
        model.layers.active.name = "لایه پایه"
        model.layers.active.name = "Overlay"
        model.history.commit(model)
        self.assertTrue(model.history.can_redo)
        self.assertTrue(model.redo())
        self.assertEqual(model.layers.active.name, "Renamed")


if __name__ == "__main__":
    unittest.main()
