# P0-03 — Scope Cleanup

**Repository:** https://github.com/jasonbourne1973/carpetstudio  
**Target branch:** `main`  
**Working branch:** `chore/p0-03-scope-cleanup`  
**Status:** Implementation and automated offscreen verification passed; manual desktop GUI verification remains pending.

## Product boundary

CarpetStudio remains a specialist application for hand-knotted carpet design and knot-by-knot map production. Workshop operations, production orders, material purchasing, cost accounting, manufacturing estimates, audio knot maps, robot weaving and decorative room/fabric simulation are outside scope.

## Decisions and changes

| Area | Decision | Reason |
|---|---|---|
| Reverse coding action | KEEP, RENAME | Numeric coded-map import is a legitimate map workflow; only the misleading audio-map label and microphone icon were removed. |
| Textile/material report dialog | REMOVE from UI and source | It exposed generic yarn, pile, warp/weft and cost estimates outside the defined product boundary. |
| Excel export | KEEP, REPLACE CONTENT | It now exports design data only: dimensions, palette, color samples, knot counts and percentages. |
| Area report | KEEP, NARROW | It now reports map geometry, area, knot counts, color distribution and maghat only. Material consumption and cost calculations are excluded; silk consumption belongs to P3-04. |
| Customer design sheet | KEEP, NARROW | The design specification sheet remains useful, but order-code and workshop fields were removed. Customer/designer/notes and map details remain. |
| Checkered PDF, coded PDF and PNG | KEEP | These are direct design/map outputs. |

## Files changed

- `ui/main_window.py` — removed the textile-report action and toolbar shortcut; renamed numeric reverse coding; redirected Excel export to design-only statistics.
- `ui/dialogs/export_dialogs.py` — removed `TextileReportDialog` and obsolete imports.
- `core/export_engine.py` — replaced the textile/material Excel report with a knot-and-color statistics workbook.
- `core/area_report.py` — reduced report calculations to geometry and color distribution.
- `ui/dialogs/area_report_dialog.py` — removed yarn/material/cost controls and columns; retained PDF/XLSX design reports.
- `ui/dialogs/customer_report_dialog.py` — removed order-code and workshop fields.
- `core/customer_report.py` — removed order/workshop metadata from generated design sheets.
- `ui/dialogs/print_studio_dialog.py` — removed the workshop-advertising field from Print Studio.
- `core/print_layout.py` — removed advertising text from printed map footers.
- `ui/phase6_integration.py` — renamed the area-report menu entry to match its design-only contents.
- `+¬+▌+¬_+▌+å+¼▌î+▌+ç_+¬+º+à+ä.py` — updated the end-to-end QA scenario to use the new color/knot export, the area-report PDF API and a repository-relative import path; now exits non-zero on failures.
- `╪¿╪▒╪▒╪│█î_╪│┘ä╪º┘à╪¬.py` — added P0-03 scope-boundary regression assertions and included them in the test summary.
- `.github/workflows/qa.yml` — added reproducible offscreen compile, health-check and end-to-end QA execution on GitHub Actions.

## Acceptance checks

- [x] No textile-report action remains in the main menu or toolbar.
- [x] Numeric reverse coding remains available without audio-map wording or audio iconography.
- [x] Excel export now contains only design geometry and color/knot statistics.
- [x] Area report no longer asks for yarn, pile-height, waste or price parameters.
- [x] Customer sheet no longer exposes order-management or workshop fields.
- [x] Print Studio no longer accepts or prints workshop advertising text.
- [x] The existing end-to-end QA script no longer calls the removed textile-export API or assumes `/tmp/v7`.
- [x] Python compile checks — passed in GitHub Actions (Python 3.11).
- [x] Application health checks — 24/24 passed, including P0-03 scope-boundary assertions.
- [x] End-to-end workflow — 20/20 steps passed, including project save/load, PDF, XLSX, area report and customer sheet generation.
- [x] Color/knot workbook headers and exclusion of cost fields — verified by regression test.
- [ ] GUI interaction checks — pending execution on a desktop environment.
- [x] Automated regression checks for save/load, Undo/Redo, layers, color locks, drawing tools and menu actions — passed in offscreen CI.
- [ ] Windows-specific and visual GUI regression checks — tracked under P0-04.

## Safety and scope notes

No project format, map matrix, palette IDs, layer data or user project files were migrated or deleted. No feature from P1 onward was started. This branch is intentionally separate from `main`; merge only after runtime verification and review.
