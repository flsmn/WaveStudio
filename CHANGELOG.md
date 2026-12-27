# Changelog

## 0.2.0rc1 — release candidate

- Package the 0.2 feature set with the exact engine 0.2.0.dev3 wheel.
- Add bundle identity and PNG/JPEG decoder checks. Native CPU/MPS workflow checks pass for all twelve new examples.
- Quantitative source/lens gates and independent distribution/accessibility acceptance remain open. See [V02-07](validation/V02_07_RESULTS.md).


## 0.2.0.dev6 — 20 October 2026

- V02-06: twelve new format-2 experiments for masks, both incident beams, five lenses and all four pulse profiles; three classic inputs remain unchanged. The grouped catalog loads the authoritative packaged JSON through bounded background preparation.
- Fixed cumulative camera expansion when repeated project/dock layouts resized synchronized views. Both views retain common physical units; pan/zoom still links in either direction.
- Added end-to-end example/reference/CSV/PNG/offline checks, isolated native suite orchestration, maximum-mask/history/two-view resource acceptance and an A02 ledger that rejects changed evidence and retains open gates. Default budgets and numerical policies are unchanged; engine pin remains 0.2.0.dev3.
- [Acceptance evidence](validation/V02_06_RESULTS.md) distinguishes current functional/resource runs from retained independent source/lens accuracy failures, historical resource interruptions, human accessibility and deferred V02-07 package acceptance. No new bundle is claimed.

## 0.2.0.dev5 — 20 October 2026

- V02-05: five lens templates with shared engine geometry, explicit plane/spherical surfaces, signed radii and thickness; dedicated live preview/dialog and direct centre/rotation/aperture editing. Legacy contours and prepared coefficients remain exact.
- Bounded common-partition contours prevent thin-meniscus polygon crossings. Minimum-thickness quality and background preparation use existing budgets. Parameter and frozen-scene/export formats remain format 2.
- Pins engine 0.2.0.dev3. Independent positive/negative volume references pass their prerequisite checks; production fields and sensitivities fail the unchanged A02-04 gates and remain open. [Evidence](validation/V02_05_RESULTS.md). No new bundle is claimed.

## 0.2.0.dev4 — 20 October 2026

- V02-04: all four source profiles in Continuous/Pulse mode, explicit amplitude-unit acknowledgement, degrees/period helpers and direct/numeric beam geometry with distinct Gaussian waist/injection extent.
- Immutable frame-timed source states preserve the run clock across Pause/Step/Resume; Finished excitation keeps propagating. Measurement hints expose actual activation/window and pulse offsets, with mean-u² semantics and frozen reference/CSV/PNG provenance.
- Advanced source preparation uses bounded background delivery and peak admission including retained/live source reservations. Defaults remain 512 MiB / 4096 cells per axis. Engine pin remains 0.2.0.dev2; the V02-03 coarse field qualification gate remains open. [Editor evidence](validation/V02_04_RESULTS.md); no new bundle claimed.

## 0.2.0.dev3 — 20 October 2026

- V02-03: pins engine 0.2.0.dev2 with uniform/Gaussian incident sources and shared continuous/Hann-pulse timing for all profiles. Added a Qt-free source adapter and effective-bandwidth quality preflight; dedicated editor execution/controls remain guarded for V02-04.
- Source preparation receives the remaining numerical buffer budget; 512 MiB / 4096-axis defaults are unchanged. Existing mask/file/worker behavior is retained.
- Engine source/backend/reference checks are recorded in [V02-03 evidence](validation/V02_03_RESULTS.md). The frozen coarse beam field gate remains open; finer passing grids do not release the entire range. No new desktop bundle is claimed.

## 0.2.0.dev2 — 19 October 2026

- V02-02: wall/material raster masks in engine 0.2.0.dev1, with ordered materials, wall union, transformed cell-centre sampling and blocking wall-resolution diagnostics.
- Added physical drawing layers, round Paint/Erase tools, numeric transforms, single-stroke Undo/Redo and Escape cancellation. PNG/JPEG import applies orientation, alpha/grey selection, binary preview and explicit resizing. Saved masks work without the original image.
- Bounded background preparation, stale-result rejection, peak-memory admission and asynchronous open/recovery preserve the active experiment on rejected edits.
- 199 regressions pass. Programmatic native Cocoa paint/import/offline reopen passes; identical CPU fields and CPU/MPS relative L2 1.54e-6. Maximum decoder probe passes its frozen resource policy. [Evidence](validation/V02_02_RESULTS.md); source validation, no new bundled release.

## 0.2.0.dev1 — 19 October 2026

- V02-01: explicit source profiles/time definitions, immutable mask assets and transformed mask objects, plus two-surface lens templates with exact legacy geometry mode.
- Saves project/recovery format 2 with shared hash-keyed packed/zlib/Base64 assets and a 32 MiB bound; reads v1 without rewriting it, preserving old source normalization, contours and historical reference provenance.
- Rejects malformed/oversized assets and bounded-decompression failures; preserves old files on failed saves. References retain assets after edits/deletion; CSV/PNG metadata resolves them for independent export.
- Added the numerical scene-description boundary and explicit guards for deferred mask/beam/pulse/lens runtime features, shared-asset history accounting and the first v1-save format notice.
- Keeps engine pin 0.1.0.dev5. Combined regression: 175 passing tests; offscreen Qt/worker workflow passes. New physics/UI and native bundle qualification remain in their scheduled packages.

## V02-00 preparation — 19 October 2026

- V02-00: versioned source/time, mask, signed-lens, migration and resource contracts, with predeclared product qualification scenes and limits.
- Added analytic Hann-bandwidth checks and a bounded allocation probe on the 8 GiB target; native decoder/UI/solver resource acceptance remains separate.
- Directional scalar CPU pilot and retained failed/passing reports live in the engine repository. Runtime versions and v1 files are unchanged at this preparation stage.

## 0.1.0 — 19 October 2026

- First experimental macOS Apple Silicon release with a self-contained ZIP, versioned app metadata and SHA-256 checksums.
- Uses engine `0.1.0.dev5`; no numerical stencil or accuracy-policy change.
- Ad-hoc signed, not notarized; native accessibility, quantitative accuracy and independent clean-Mac acceptance remain open.

### Source preparation

- Consolidated requirements, architecture and open work into `docs/REQUIREMENTS.md`, `docs/ARCHITECTURE.md` and `docs/ROADMAP.md`.
- Moved selected historical evidence into `validation/results/` with provenance; removed redundant intermediate artifacts from the checkout.
- Split editor, display and quality regressions and extracted their historical input grids into small test fixtures.
- Packaged examples are the single source of truth. New diagnostic results default to ignored `local-results/`.
- Replaced outdated status documents and per-build notes with this changelog and the validation index.

## 0.1.0.dev16

- Restored physical domain dimensions, editable grid spacing and time-step ratio after withdrawing dev15's pixel-dimension controls.
- Retained compact English inputs, organized toolbars, independent display controls and signed Field/Intensity probe selection.
- Uses engine `0.1.0.dev5`. Selected build/workflow evidence is under `validation/results/native-dev16/`.

## 0.1.0.dev15 — withdrawn

- Introduced unwanted pixel-dimension controls; replaced by dev16. This is not a supported build target.

## 0.1.0.dev13

- Avoided unnecessary scene-outline restyling during physical edits and restored simpler row reconciliation.
- Native property Undo/Redo preserves the outline; structural accessibility defects remain open. Qt 6.8.3 comparison builds crashed and were rejected.

## Earlier development

Added project persistence/recovery, references, geometry editing, dual views, resource budgets and performance diagnostics. Earlier per-build notes, plans and raw intermediate runs remain in Git history. Historical passing demonstrations do not establish current quantitative or cross-platform release acceptance.
