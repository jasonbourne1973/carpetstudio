# P0 Remediation — Edit Guard and Layer Work-Area Integrity

**Base:** `chore/p0-03-scope-cleanup`  
**Working branch:** `fix/p0-edit-guard-integrity`  
**Status:** Implementation and automated regression checks passed.

## 1. Central edit guard

`EditMaskGuard.active_mask()` now combines:
- active-layer lock,
- per-layer work-area mask,
- checked-color restriction,
- active selection restriction.

Malformed work-area or selection mask dimensions fail closed instead of accidentally making the whole canvas editable.

New guarded APIs:
- `allows_mask`
- `preview_write_mask`
- `write_masked`
- `preview_write_region`
- `write_region`

Trusted import operations can explicitly ignore color/selection locks when creating a new layer, but the write API still enforces layer lock and work-area restrictions.

## 2. Canvas write paths

Direct matrix writes in `ui/canvas.py` were replaced with guarded writes. This covers:
- cut and delete selection,
- move, rotate, flip and resize selection,
- text baking,
- paste and motif insertion,
- motif borders and repeated motifs,
- frame borders,
- selection fill,
- grouped operations using `operation_mask`.

Move/rotate/resize operations now validate both source and destination masks before changing the map. If either side falls outside the allowed region, the operation is rejected instead of partially bypassing the guard.

Selection guard masks are resynchronized after transforms and moves.

## 3. Phase-six integration

- Master-palette remapping now refuses to run when edit restrictions are active or when a multi-layer project would be partially remapped.
- Global and selection-only color replacement now use the central guard, record Undo/Redo, and preserve a palette color while any layer still owns nodes using it.
- The replacement preview now uses the active-layer matrix and the same effective guard mask as execution.
- Image-to-layer insertion uses the guarded region-write API. It explicitly ignores color/selection locks for the newly created layer, but still honors layer/work-area constraints.
- The composite preview is no longer assigned back into the active layer during image insertion or full-canvas rotation; this avoids flattening layer content into the active layer.
- Whole-canvas rotation carries each layer's work-area mask along with its matrix and ownership mask.

## 4. Work-area persistence and history

- `Layer.clone()`, resize and geometric transforms preserve the work-area mask.
- Layer merge/flatten and region extraction preserve work-area semantics.
- `LayerStack.snapshot/restore` includes work-area data.
- `HistoryManager` treats work-area and layer metadata changes as structural snapshots, so Undo/Redo restores them.
- Undo/Redo no longer assigns the composite image back into the active layer.
- Project format is now version 3. Work-area masks are saved as packed `layer_N_work_area.npy` arrays.
- Version 2 projects remain loadable with `work_area=None`.
- Missing layer data, missing required work-area data, invalid packed-mask sizes and matrix/layer composite mismatches now raise explicit errors instead of silently opening a blank or inconsistent project.

## 5. Automated verification

The GitHub Actions workflow runs:
- `python -m compileall -q .`
- `python -m unittest discover -s tests -v` — 25 focused tests.
- the 24-check application health script
- the 20-step end-to-end QA scenario

Focused tests cover:
- color lock + selection + work-area interaction,
- locked-layer rejection,
- guarded region writes,
- explicit import writes still honoring work areas,
- blocked transforms outside allowed regions,
- guarded fill and frame border,
- clone/resize/transform preservation,
- work-area and metadata Undo/Redo,
- project v3 round-trip and v2 compatibility,
- project v2 compatibility,
- rejection of missing layer payloads,
- guarded color replacement and Undo/Redo, including color retention when another layer still uses it.

## 6. Remaining items

The previously identified `replace_color_masked` Undo/Redo issue is addressed by this branch. Manual Windows GUI verification is also still required; Qt offscreen tests do not validate visual layout, DPI or real mouse behavior.


## 7. Follow-up whole-repository mutation audit

A follow-up static scan covered all 66 Python files in the working branch. It searched for direct matrix assignments, indexed writes, array mutation helpers and likely matrix aliases. Matches were manually classified as production writes, guarded APIs, layer-stack internals, history/project restoration, temporary result arrays, or tests/QA scripts.

The follow-up scan found and fixed these additional production issues:

- **Layer selection/work-area collision:** `LayersDock.add_layer()` copied a new layer's work-area into `EditMaskGuard._region_mask`. That field represents the user's current selection, not a layer work-area. The call was removed; the work-area remains on the layer and the existing selection remains independent.
- **Stale selection after free rotation:** full-canvas rotation cleared only the visual `selection_mask`, leaving the guard's selection region and selection state behind. It now calls `canvas.clear_selection()` and refreshes active-layer edit tracking after the transform.
- **Lost first edit after structural layer changes:** `CarpetModel.on_layers_changed()` previously set the ownership shadow to `None`. On a partially-owned active layer, the first write after duplication, removal, reordering, merge, region extraction, project load or history restore could therefore fail to become part of the layer ownership mask. The method now starts a fresh edit baseline with `begin_layer_edit()`.
- **Ownership loss in unrestricted matrix operations:** `EditMaskGuard.apply_matrix()` previously used the `CarpetModel.matrix` setter when no restrictions were active. That setter marks the entire active layer as owned, destroying transparency on partially-owned layers. It now updates only changed, permitted cells in place and synchronizes layer ownership.

Five regression tests were added in `tests/test_edit_guard_routing_regressions.py` for work-area/selection separation, free-rotation selection cleanup, first edit after duplication, Undo ownership restoration, and partial-mask preservation by `apply_matrix`.

The scan did not find further direct matrix writes in the remaining production UI modules beyond the classified/controlled paths above. This is a source-level audit, not a proof against dynamic aliases or external/native code; runtime and Windows GUI verification remain separate gates.


## 8. Multi-layer merge/flatten integrity pass

A focused regression suite was added at `tests/test_layer_merge_flatten_integrity.py` (5 tests). It covers:

- Merge-down precedence, resulting design composite, ownership mask and merged work-area semantics.
- Full structural Undo/Redo of merge-down, including active layer, matrix, ownership mask, work area, name, opacity and lock metadata.
- Rejection of merge-down when the two layers have different visibility. A single resulting layer cannot preserve both visibility states without either exposing hidden content or discarding visible content. Validation occurs before history is opened, so a rejected merge leaves no pending Undo entry.
- Flattening from the visible design composite and deriving the flattened work area from visible source layers only.
- Full Undo/Redo of flatten, restoring hidden layers and their work areas.

Implementation changes in this pass:

- `LayerStack.merge_down()` now validates the selected index and rejects mismatched visibility before mutating either layer.
- `CarpetModel.layer_merge_down()` performs the same preflight before creating a history entry, avoiding a stale pending history operation after a rejected merge.
- `LayerStack.flatten()` now derives the resulting work area from visible layers, matching the visibility semantics of the composite used to produce the flattened matrix.

Opacity remains a display-only property; the stored design matrix/composite remains discrete palette IDs. Merge/flatten therefore preserve the design matrix, not a blended RGB preview.

GitHub Actions run **#74** passed on code commit `53ca7d863bb8a08f6ddbe981104471f4ced0645c`: compileall passed, focused unit tests **25/25**, application health checks **24/24**, and end-to-end QA **20/20**.
