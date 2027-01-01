# P0 Remediation — Edit Guard and Layer Work-Area Integrity

**Base:** `chore/p0-03-scope-cleanup`  
**Working branch:** `fix/p0-edit-guard-integrity`  
**Status:** Implementation, automated regression checks, and Phase 7 acceptance passed.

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

## 9. Phase 7 — History / Undo / Redo integrity (first pass)

**Status: partial; do not treat Phase 7 as complete.**

### Findings and fixes applied

- display_labels() previously added an extra current-state row when no operation was pending. This made the list longer than total_steps and could expose a row that jump_to() could not reach.
- current_index and total_steps did not account consistently for a pending operation that had already modified the model but had not yet been committed.
- A new operation cleared the redo stack in do() before it was known whether the operation changed anything. A no-op attempted after Undo therefore destroyed a valid redo branch.
- The byte-cap pruning only removed entries from past; it did not account for the redo stack after Undo.
- Undo could move an inverse entry into future without re-applying the configured memory cap.
- Dropping old entries did not advance the displayed base label to the oldest still-reachable state.

Changes in this pass:

- History labels now map one-to-one to reachable states; the pending operation is included in the current index and state count.
- Redo entries are displayed in the order in which they can be replayed.
- The redo branch is cleared only after a real matrix, layer, dimension, or palette change has been detected.
- Memory pruning now considers both undo and redo entries, and runs after Undo as well as after commit/Redo.
- The base label advances when old undo entries are pruned.

### New regression coverage

Added tests/test_history_manager_integrity.py with coverage for:

- History labels and current index across commit, Undo and Redo.
- Pending-operation display semantics.
- Active-layer Undo/Redo.
- Layer metadata (visibility, opacity and lock) snapshots.
- Add, duplicate, move and remove layer round-trips.
- Work-area snapshot restoration.
- Redo-branch invalidation after a real new edit.
- Preservation of the redo branch after a no-op.
- No-op history suppression.
- Entry-cap baseline labels.
- Memory-cap enforcement after Undo.

### Verification

Latest tested branch head: 73929990135774947532e5b1c788dbda012c795e

- GitHub Actions push run #92: success.
- GitHub Actions pull-request run #93: success.
- Python compile: passed.
- Focused unit tests: 36/36 passed.
- Application health checks: 24/24 passed.
- End-to-end QA: 20/20 passed.

### Remaining Phase 7 audit work

This is not a complete proof of HistoryManager memory safety. memory_usage() currently sums committed past and future entries; it does not include the full pre-operation capture retained in _pending, nor the retained base snapshot/palette metadata. Those allocations can therefore make actual history-related memory higher than the reported byte count. The lifetime and necessity of those retained copies, as well as large-project stress behavior and full snapshot-versus-differential transitions, still require a dedicated pass and tests.

The GUI HistoryDock also still requires manual interaction testing on Windows. Offscreen CI is not a substitute for that verification.


### Phase 7 — second pass: retained-memory accounting

The previous memory report omitted the pre-operation capture held in `_pending`, its copied palette, and the retained baseline snapshot/palette/dimensions. This made the reported byte count materially understate the memory owned by HistoryManager.

Changes in this pass:

- `memory_usage()` now traverses the retained Undo/Redo steps and pending capture, counting NumPy arrays, palettes, Python containers and step metadata. Shared object references are counted once.
- The empty history stack containers are excluded from the payload budget; an empty history therefore reports zero retained payload bytes.
- The unused `_base_snapshot`, `_base_palette` and `_base_dims` copies were removed. The reachable baseline is represented by the model's current state and `_base_label`; those extra copies were never used for restoration.
- `memory_report()` now identifies a pending operation and explicitly flags when the currently retained payload exceeds the configured byte budget.
- A pending capture is not discarded merely to satisfy the byte cap: doing so would silently destroy the ability to undo an operation already in progress. If the pending capture alone exceeds the budget, the over-budget state is reported; after commit, normal pruning applies to committed Undo/Redo entries.

New regression tests cover pending-capture accounting, explicit over-budget reporting without losing the pending Undo data, and removal of unused baseline copies.

The byte count is an object-graph estimate based on Python object sizes and NumPy array allocations, not a measurement of process RSS or Qt/native allocations. Large-project stress testing and GUI validation remain outstanding.


### Phase 7 — large-map transition regression

Added a 1200×800-node history regression that exercises a differential edit, a broad edit that crosses the full-snapshot threshold, and another differential edit. It then walks all three operations backward and forward, asserting the complete matrix at every state. This verifies a representative large-map diff → full snapshot → diff transition chain, not just isolated small edits.

This test is included in the latest focused suite; broader randomized stress, peak process-RSS profiling, and GUI testing are still separate remaining checks.


### Phase 7 — third pass: randomized history, Jump-to, and reference release

Added deterministic regression coverage for the remaining model-level history behaviors:

- `test_jump_to_every_reachable_state_and_reject_invalid_indices` visits every retained state in forward and reverse order, checks the full matrix and index/label cardinality, and verifies that invalid indices leave the model unchanged.
- `test_deterministic_random_edit_undo_redo_jump_sequence` runs 220 seeded actions over a 32×24 map. The oracle tracks expected matrix snapshots across edits, Undo, Redo, branch truncation, and random Jump-to operations; every action is checked against the oracle.
- `test_reset_releases_pending_capture_arrays` uses a weak reference to prove that Reset releases the pending full-capture array.
- `test_clear_releases_committed_full_snapshot_arrays` uses a weak reference to prove that Clear releases a committed structural snapshot array.

These tests validate Python object-reference release for the arrays owned by the history entries. They do not measure operating-system RSS reclamation, which may be delayed by Python/NumPy allocators. A separate process-RSS profile and Windows desktop/HistoryDock interaction test remain open.


### Phase 7 — process RSS profiling harness

Added `scripts/profile_history_memory.py`, a cross-platform standalone profile for Windows and Linux. It records current/peak process resident memory alongside `HistoryManager.memory_usage()` at baseline, while a full pending capture is retained, after committing a full snapshot, after Undo, and after Clear plus garbage collection. Windows uses `GetProcessMemoryInfo`; Linux reads `/proc/self/status`; other POSIX platforms fall back to `resource.getrusage` peak RSS.

The QA workflow now runs this profile and preserves its JSON measurements in the Actions log. RSS is observational rather than a hard threshold: Python/NumPy allocators may retain memory arenas after references are released. Weak-reference regression tests separately verify that the history no longer retains the cleared snapshot arrays.

This profile validates the HistoryManager/model scenario in CI, not the full GUI application's Windows working set. A Windows run and interactive HistoryDock test remain necessary for desktop acceptance.


Profiler CI follow-up: the first run exposed a script import-path issue because Python sets `sys.path[0]` to the `scripts/` directory when a file is launched by path. The harness now explicitly adds the repository root before importing `core`. The corrected workflow run is the verification gate for the profiler.


#### Linux CI profile result (latest corrected harness)

The corrected profile ran successfully in GitHub Actions on the 1200×800 model scenario:

| Stage | History payload | Current RSS |
|---|---:|---:|
| Baseline | 0 B | 32.36 MiB |
| Pending capture retained | 1,924,980 B | 34.19 MiB |
| Full snapshot committed | 1,924,040 B | 37.34 MiB |
| After Undo | 1,924,040 B | 35.68 MiB |
| After Clear + GC | 0 B | 35.70 MiB |

Peak RSS observed: **42.73 MiB**.

The retained history payload returns to zero after Clear, while process RSS does not return to baseline in this short run. This is consistent with allocator arena retention and is not, by itself, proof of a leak. The weak-reference tests independently verify that the HistoryManager releases its references to the pending/committed snapshot arrays. Repeat profiling and Windows process measurements remain part of desktop acceptance.


The final branch-head CI profile was repeated on commit `33a83348c19ba482a0ecfc93df9fd88fd0909c98` in run #131 (push) and run #130 (pull request): both passed. The latest run measured 32.36 MiB baseline RSS, 34.19 MiB pending, 37.34 MiB committed, 35.68 MiB after Undo/Clear, and 42.73 MiB peak.


### Phase 7 — Windows acceptance and layer metadata history closure

The project owner manually exercised Undo/Redo in the Windows desktop application and confirmed that the 40-step history capacity operated correctly. This is recorded as a user-performed Windows GUI check; it is not represented as an automated CI result.

A follow-up source audit found that the Layers Dock directly changed layer visibility, opacity, name, lock state and active-layer selection without opening a history operation. These UI mutation paths have now been routed through a shared history transaction helper. Opacity dragging is grouped into one history step from slider press to release; keyboard/wheel single-value changes are committed individually. Creating a layer with a custom or selection-derived work area is now committed as one operation so Undo removes the layer and its work-area assignment together.

Regression coverage now explicitly round-trips all layer metadata fields (name, visibility, opacity, lock and work area), and checks that a no-op metadata transaction preserves the redo branch.

The Windows 40-step check covers the general desktop Undo/Redo capacity. It does not independently prove every Layers Dock control; those controls are covered by source-level routing and model-level regression tests. A final manual smoke check of layer metadata controls remains recommended if the application is rebuilt from this branch.

## 10. Phase 7 — final acceptance (2027-01-01)

**Status: COMPLETE — automated verification and owner-reported Windows GUI acceptance passed.**

This section supersedes earlier “remaining/outstanding” statements in the historical notes above.

### Final automated verification
- Branch head: `26ed20d474a6ee647504ab3c38c6ffa6013f6bb0`.
- GitHub Actions run #135: **success**.
- Python compilation: passed.
- Focused unit tests: passed (including the new layer-metadata history regressions).
- Application health checks: passed.
- End-to-end QA: passed.
- History process-memory profiling step: passed.

### Windows desktop acceptance
The project owner confirmed successful manual Windows GUI checks:
- Undo/Redo operation sequence (up to 40 steps).
- Layer rename.
- Layer visibility toggle.
- Layer opacity change, with grouped slider interaction.
- Layer lock/unlock.
- Active-layer switching.
- Layer creation and its work-area behavior.
- Undo/Redo restoration for the tested layer operations.

These are owner-performed desktop checks, not automated Windows CI results. GitHub Actions remains an Ubuntu/offscreen workflow; it does not independently validate Windows rendering, DPI or all native mouse interactions.

### Phase 7 closure
The combined model-level regression suite, deterministic randomized sequence, Jump-to coverage, Reset/Clear reference-release tests, large-map snapshot/differential transition test, cross-platform RSS profiling harness, and owner-reported Windows GUI acceptance satisfy the Phase 7 exit criteria for this remediation branch.

No further Phase 7 implementation work is currently identified. Future regressions should be handled as separate issues rather than keeping this phase open.
