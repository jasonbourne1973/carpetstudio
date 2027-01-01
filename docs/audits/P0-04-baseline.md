# P0-04 — Automated Health Baseline

**Repository:** https://github.com/jasonbourne1973/carpetstudio  
**Branch:** `chore/p0-03-scope-cleanup`  
**Environment:** GitHub Actions, Ubuntu 26.04, Python 3.11.18, PySide6 6.12.1, Qt offscreen  
**Result:** Automated baseline passed.

## Executed checks

| Check | Result |
|---|---:|
| Python source compilation (`python -m compileall -q .`) | PASS |
| Application health script | 24 / 24 PASS |
| End-to-end QA scenario | 20 / 20 PASS |
| Menu action exercise | 67 actions clicked without exceptions |
| Panel menu consistency | 6 panel entries found |
| Project save/open and layer restoration | PASS |
| Undo/Redo and layer-history scenario | PASS |
| Checkered PDF generation | PASS |
| Color/knot XLSX generation | PASS |
| Area report PDF generation | PASS |
| Customer design sheet PDF generation | PASS |
| Autosave and recovery | PASS |
| Palette conversion/reduction and crop | PASS |

The health script includes the new P0-03 scope regression test: design reports exclude cost/material/order/workshop fields, Print Studio no longer exposes workshop advertising, the numeric reverse-coding label is not audio-related, and the Excel workbook exposes only knot/color statistics.

## End-to-end workflow exercised

1. Create a carpet project.
2. Add palette colors.
3. Paint on the base layer.
4. Create a second layer and paint.
5. Verify composite rendering and opacity.
6. Move a selected region to a new layer.
7. Exercise color locks.
8. Rotate and flip the canvas.
9. Exercise Undo/Redo.
10. Save and reopen the project.
11. Generate checkered PDF.
12. Generate color/knot Excel workbook.
13. Generate area report PDF.
14. Generate customer design sheet PDF.
15. Exercise autosave and recovery.
16. Exercise master-palette conversion/reduction.
17. Exercise smart crop.

## Important limitations

- These are automated tests in Qt offscreen mode. They do not validate visual appearance, DPI behavior, layout at different window sizes, or actual mouse interaction on Windows.
- No Windows desktop run was performed.
- Passing this baseline does not close the static-review findings that are not covered by the current scripts.

## Known risks still requiring targeted remediation

1. Several selection/motif/transform operations were identified in P0-02 as potentially bypassing `EditMaskGuard`.
2. `replace_color_masked` requires a dedicated Undo/Redo regression check.
3. Layer `work_area` metadata is not consistently preserved by project serialization and cloning.
4. Project loading needs a dedicated malformed/missing-layer recovery test to ensure it never silently opens an empty design.
5. Structural layer metadata changes need dedicated history coverage.

These risks are not declared fixed by this baseline. They should be addressed before beginning major P1 feature work.

## Conclusion

The current automated baseline is green and reproducible. P0-04's automated checks are complete for the scenarios listed above. Manual Windows GUI verification and targeted tests for the known P0-02 risks remain outstanding.
