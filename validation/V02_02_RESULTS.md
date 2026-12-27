# V02-02 evidence — 19 October 2026

Source pair: **Wave Studio 0.2.0.dev2 / WaveSimulator2D 0.2.0.dev1**.
Implements V02-02 and the free-design milestone M1 from the
[development plan](../docs/DEVELOPMENT_PLAN_0.2.md), following format-2 migration
in V02-01. Current open work remains in [ROADMAP.md](../docs/ROADMAP.md).
[Mask documentation](../docs/MASKS.md) gives the user flow, exact raster rule,
resolution checks, queue ownership and admission limits.

## Implemented behavior

- Immutable canonical binary masks, transformed at cell centres through bounded
  inverse-transform tiles. Vector/mask material order replaces n and damping
  together; wall union takes precedence. No stencil or time-update change.
- Physical drawing layers and round brush/eraser, continuous strokes, one release
  per history transaction, Escape cancellation, exact transforms and aspect lock.
  Imported layers use the same tools and content-addressed format-2 assets.
- PNG/JPEG import with EXIF orientation, grey threshold/inversion, alpha cutoff,
  explicit resizing and asynchronous binary preview. No original file is needed
  after confirmation/save. Bounds precede decode and raster allocation.
- One active/latest-pending preparation queue; cancellation and project/lifecycle
  checks reject stale deliveries. Rejected source overlap preserves project,
  history, paused run identity, scene and frame. Open/recovery preparation runs
  off the GUI thread. Recovery cleanup checks the validated owned fingerprint.
- Conservative wall pixel-resolution and diagonal-contact diagnostics block Run;
  material underresolution warns. Resource estimates include mask inputs,
  temporary tiles and the actual old scene/solver during replacement. Default
  numerical budgets remain 512 MiB / 4096 cells per axis.

## Executed checks

| Check | Result | Retained evidence |
| --- | --- | --- |
| Combined application/engine regression | **199 passed**, 38.34 s | [JUnit](results/v02-02/pytest.xml) |
| Native Cocoa mask workflow | **Pass**, real widget/viewport QTest events | [Raw result](results/v02-02/native-mask-workflow-results.json) |
| Existing Qt/worker workflow | **Pass**, offscreen source run | [Raw result](results/v02-02/existing-workflow-results.json) |
| Maximum admitted decoder dimensions | **Pass**, 4096² RGBA PNG explicitly reduced to 2048² | [Raw result](results/v02-02/mask-resource-results.json) |

The 24 new mask regression cases cover independent asymmetric mapping at five
angles, half-open edges, immutable input, transformed bounds, material ordering,
wall/source overlap, unresolved openings and diagonal contacts; PNG alpha/grey,
JPEG orientation, decode limits, brush interpolation, real viewport events,
history/cancellation, stale project switches, bounded queue replacement,
transforms, recovery and released import caches. Existing tests continue to
cover migration, references/exports and previous editor/worker behavior.

The native workflow defines a physical drawing layer, paints a full wall,
erases two openings, checks Undo/Redo and Escape, then runs/pauses the solver.
It imports the generated identical pixels through the real import dialog,
verifies equal canonical assets and prepared arrays, saves, deletes the original
PNG, reopens asynchronously and runs again. Both CPU fields after 360 steps are
**array-identical**. CPU/MPS relative L2 is **1.537008756713476e-6**, within the
workflow's 1e-3 backend comparison limit. This demonstrates equivalence for this
case, not a new universal diffraction-accuracy bound.

The decoder probe used the [frozen policy](plans/v02-mask-resource-v1.json):
132,272,084 reserved working bytes (126.15 MiB, limit 128 MiB) and 274,251,776
peak RSS bytes (261.55 MiB, limit 384 MiB). It is a separate Qt/NumPy process;
elapsed time is observational, not a latency acceptance metric. Some deep or
less compressible inputs within the axis bounds still fail the byte reservation.

Native screenshots were visually inspected:
[painted editor](results/v02-02/painted-editor.png),
[binary import preview](results/v02-02/import-preview.png),
[reopened imported experiment](results/v02-02/imported-reopened.png).
The [painted](results/v02-02/painted.wave.json) and
[imported](results/v02-02/imported.wave.json) projects contain their own assets.

## Reproduction and provenance

Use the commands in [DEVELOPMENT.md](../docs/DEVELOPMENT.md#mask-implementation-and-checks).
The selected [manifest](results/v02-02/manifest.json) records original local
paths, commands, Git bases, source/test hashes and SHA-256 hashes of the unchanged
raw reports/artifacts. The native report confirms sources stayed unchanged
during its run; all recorded runtime/resource source hashes were checked against
the final implementation before promotion. Both repositories contain uncommitted
work, so Git base revisions alone do not reproduce this source state.

Platform: Apple M1, 8 GiB, macOS 27.0.1 arm64, Qt Cocoa; local editable source
installation. No 0.2 bundle was built or qualified here. Native input is
programmatic, not human or accessibility acceptance. Concurrent maximum-mask,
maximum-history, solver/two-view memory and 250-ms GUI-response qualification
remain V02-06 work; historical MAC01–06 findings are not closed by these checks.
Beam/pulse runtime and two-surface lenses remain guarded for V02-03/05.
