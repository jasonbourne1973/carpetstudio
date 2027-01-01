import os
import json
import tempfile
import unittest
import zipfile

import numpy as np

from core.carpet_model import CarpetModel
from core.layers import Layer
from core.project_io import load_project, save_project


class LayerWorkAreaPersistenceTests(unittest.TestCase):
    def test_clone_resize_and_transform_preserve_work_area(self):
        matrix = np.zeros((4, 5), dtype=np.uint8)
        work_area = np.zeros((4, 5), dtype=bool)
        work_area[1:3, 2:4] = True
        layer = Layer("Base", matrix, work_area=work_area)

        clone = layer.clone()
        self.assertTrue(np.array_equal(clone.work_area, work_area))
        self.assertIsNot(clone.work_area, layer.work_area)

        layer.resize(1, 1, 0, 0)
        self.assertEqual(layer.work_area.shape, (5, 6))
        self.assertTrue(np.array_equal(layer.work_area[2:4, 3:5], work_area[1:3, 2:4]))
        self.assertFalse(layer.work_area[0, 0])

        before_flip = layer.work_area.copy()
        layer.transform("fliph")
        self.assertTrue(np.array_equal(layer.work_area, np.fliplr(before_flip)))

    def test_history_undo_redo_preserves_work_area_and_layer_metadata(self):
        model = CarpetModel(6, 6)
        original = np.zeros((6, 6), dtype=bool)
        original[0:3, 0:3] = True
        changed = np.zeros((6, 6), dtype=bool)
        changed[3:6, 3:6] = True
        model.layers.active.work_area = original.copy()
        model.history.reset(model, "initial")

        model.history.do(model, "change work area")
        model.layers.active.work_area = changed.copy()
        model.layers.active.visible = False
        model.history.commit(model)

        self.assertTrue(model.history.undo(model))
        self.assertTrue(np.array_equal(model.layers.active.work_area, original))
        self.assertTrue(model.layers.active.visible)

        self.assertTrue(model.history.redo(model))
        self.assertTrue(np.array_equal(model.layers.active.work_area, changed))
        self.assertFalse(model.layers.active.visible)

    def test_project_round_trip_preserves_each_layer_work_area(self):
        model = CarpetModel(8, 7)
        base_area = np.zeros((7, 8), dtype=bool)
        base_area[:4, :4] = True
        model.layers.layers[0].work_area = base_area.copy()
        model.layers.layers[0].matrix[1, 1] = 1

        model.layer_add("Overlay")
        overlay_area = np.zeros((7, 8), dtype=bool)
        overlay_area[3:7, 4:8] = True
        model.layers.active.work_area = overlay_area.copy()
        model.layers.active.matrix[5, 5] = 2
        model.layers.active.mask[5, 5] = True

        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "work-area.cstudio")
            save_project(model, path)
            loaded = load_project(path)

        self.assertEqual(loaded.layers.active_index, 1)
        self.assertTrue(np.array_equal(loaded.layers.layers[0].work_area, base_area))
        self.assertTrue(np.array_equal(loaded.layers.layers[1].work_area, overlay_area))
        self.assertEqual(loaded.layers.layers[0].matrix[1, 1], 1)
        self.assertEqual(loaded.layers.layers[1].matrix[5, 5], 2)

    def test_version_two_projects_remain_loadable_without_work_areas(self):
        model = CarpetModel(5, 5)
        model.layers.active.work_area = np.ones((5, 5), dtype=bool)
        with tempfile.TemporaryDirectory() as folder:
            current_path = os.path.join(folder, "v3.cstudio")
            legacy_path = os.path.join(folder, "v2.cstudio")
            save_project(model, current_path)

            with zipfile.ZipFile(current_path, "r") as source:
                members = {name: source.read(name) for name in source.namelist()}
            data = json.loads(members["project.json"].decode("utf-8"))
            data["format_version"] = 2
            for layer_meta in data["layers"]:
                layer_meta.pop("has_work_area", None)
            members["project.json"] = json.dumps(
                data, ensure_ascii=False).encode("utf-8")
            members = {name: payload for name, payload in members.items()
                       if not name.endswith("_work_area.npy")}

            with zipfile.ZipFile(legacy_path, "w", compression=zipfile.ZIP_DEFLATED) as target:
                for name, payload in members.items():
                    target.writestr(name, payload)

            loaded = load_project(legacy_path)
            self.assertIsNone(loaded.layers.active.work_area)

    def test_missing_layer_payload_raises_instead_of_opening_blank_project(self):
        model = CarpetModel(5, 5)
        model.layer_add("Overlay")
        with tempfile.TemporaryDirectory() as folder:
            good_path = os.path.join(folder, "good.cstudio")
            bad_path = os.path.join(folder, "missing-layer.cstudio")
            save_project(model, good_path)

            with zipfile.ZipFile(good_path, "r") as source:
                project_json = source.read("project.json")
                matrix = source.read("matrix.npy")

            with zipfile.ZipFile(bad_path, "w", compression=zipfile.ZIP_DEFLATED) as target:
                target.writestr("project.json", project_json)
                target.writestr("matrix.npy", matrix)

            with self.assertRaisesRegex(ValueError, "فایل داده یا ماسک لایه"):
                load_project(bad_path)


if __name__ == "__main__":
    unittest.main()
