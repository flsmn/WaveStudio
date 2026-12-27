# V02-05 lens family — 20 October 2026

Source pair: **Wave Studio 0.2.0.dev5 / WaveSimulator2D 0.2.0.dev3**.
Shared geometry, editor integration and validation are implemented. **A02-04
production optical qualification remains failed/open**; the fixed gates were
not relaxed. The V02-03 source-field finding also remains open.

## Implemented geometry and editor

- Five new templates: biconvex, plano-convex, biconcave, plano-concave, meniscus.
  Explicit plane/spherical front/back surfaces, signed radii, centre thickness,
  aperture, centre, rotation, index and damping. Template is a hint; actual
  surfaces determine geometry and meniscus optics.
- One engine-owned Lens/LensSurface specification with stable sag, all-aperture
  positive-thickness checks, bounded angular subdivision and a common transverse
  partition. Chord error ≤1e-4 aperture, ≤4096 segments per face; no crossing
  polygon chords for a very thin valid meniscus. No dependence on dx.
- Preview, editor outlines, compiler and quality use that specification. Engine
  rasterization accepts certified lenses in the normal ordered material stream
  without a quadratic generic-polygon topology scan. Later materials replace
  both n and damping; walls retain priority. Numerical recurrence is unchanged.
- Dedicated scrolling properties/preview and direct translation/rotation/aperture
  grips. Invalid, cancelled or stale candidates preserve the paused project/run.
  New lenses use bounded background preparation with existing memory admission.
  Quality uses minimum centre/edge thickness and aperture; thin lenses warn.
- Legacy mode retains its exact old contour and coefficients, including zero
  edge thickness, endpoint ordering and former quality feature. No-op properties
  preserve original precise numeric values, including radians/degrees conversion.
  No conversion or retessellation on load/edit. Format 2 and frozen scenes remain
  compatible; both geometry modes now execute without the old V02-05 guard.

## Software and native evidence

[JUnit](results/v02-05/pytest.xml): **306 passing Studio/engine regressions**,
including 24 shared-geometry cases and 9 lens-editor cases. Geometry tests cover
all five templates × 0°/30°/90°, analytic surfaces to 1e-10, signed/flat limits,
chord error, cap rejection, topology of a very thin meniscus, ordered coefficients,
domain rejection and exact old contour/prepared n/gamma/border/wall/source arrays.
Editor tests cover preview/compiled geometry, degree/plane semantics, precision,
format-2 roundtrip, minimum thickness, paused rejection, one drag per transaction,
Undo/Redo and off-GUI cancelled preparation. Existing file/recovery failure tests
now use unexecutable out-of-domain lenses instead of the removed feature guard.

[Native Cocoa report](results/v02-05/lens-workflow-results.json): **10 passing
cases, all five forms on CPU and MPS**, Apple M1 / 8 GiB / macOS 27.0.1 arm64.
Every form goes through the real dialog, actual viewport translation and endpoint
rotation/resize, duplicate/delete/Undo/Redo, Run/Pause/Step/Resume, completed
measurement/reference, CSV/PNG, invalid-dialog cancellation, offline save/reopen,
fresh Run and Reset. A legacy no-op dialog preserves project/scene identity.
Dialog scroll/hint/preview visibility is checked and pictured. Backend fields
at 192 matched steps agree within **1.682e-6 relative L2** (gate 1e-3); this is
consistency, not optical accuracy. Runtime hashes remain unchanged during the
selected run. The [existing offscreen editor workflow](results/v02-05/existing-workflow-results.json)
also passes, including all three migrated examples, recovery and exports.

## Independent optical validation — retained failures

The [frozen policy](../../WaveSimulator2D/validation/v02-lenses-v1.json) instantiates
the original A02-04 limits before measurement. λ=2, n=1.5, aperture=8, t=2,
R1/R2=+12/−12 and −12/+12, lens centre (28,24), domain 64×48. Uniform production
incidence is at (12,24), aperture 40, phase .3, start 8. Probes are x=34,38,42,
y=20..28; unfitted complex projection over t=64..80. Coarse/fine dx=1/12,1/24,
Courant .5; separate half-dt, translated 80×64 domain and t=80..96 windows keep
physical geometry/probes unchanged.

The independent outgoing Helmholtz volume potential uses analytic circular
contains/area fractions, integrated singular self-cell and GMRES. It does not
reuse production contours, rasterization, sources or stencil. Its full-plane
incident field uses the declared global carrier phase; no gain, phase or arrival
fit is allowed. Cylinder calibration against the exact penetrable-cylinder
series passes at **0.0192%** complex L2. Reference grids 1/12,1/24,1/48 give last
changes **0.1208% / 0.2164%**, below 1%. Increasing area subcells 8→16 changes
**0.00682% / 0.00782%**. Lens residuals remain below **9.54e-10**, below 1e-6.
The reference prerequisites pass for these two cases. This does not supersede
the older larger λ=.8 lens reference failure under its different 0.5% policy.

[Raw optical report](../../WaveSimulator2D/validation/results/v02-05/lens-qualification.json):

| Relative complex-field metric | Positive | Negative | Gate |
| --- | ---: | ---: | ---: |
| Coarse / independent reference | 23.17% | 25.82% | ≤5% |
| Fine / independent reference | 9.25% | 12.25% | ≤5% |
| Coarse / fine grid change | 16.84% | 16.41% | ≤2% |
| Half dt / original dt | 4.58% | 4.65% | ≤1% |
| Larger domain / original | 1.22% | 1.65% | ≤1% |
| Later window / original | 13.16% | 6.74% | ≤1% |

**Every production gate in this table fails.** Refinement improves both absolute
field errors, but this does not release the current grid range. Finite source
aperture, boundaries/transients and spatial/time discretization are combined
here; these runs do not establish one cause or an error correction. A visible
focus or a thin-lens formula is not replacement field evidence. Further physics
and sensitivity work remains open in A02-04/V02-06.

## Provenance and reproduction

The initial runner completed and saved the independent reference, then its
production setup rejected NumPy integer coordinates. The repair converts those
coordinates to Python floats; it changes no reference calculation. The completed
reference was reused by hash, with its original runner preserved. After optical
runs, shared arc sample heights were added to prevent very thin meniscus chord
crossings. For the ±12 qualification cases both faces already had identical
heights. The [equivalence bridge](../../WaveSimulator2D/validation/results/v02-05/geometry-equivalence.json)
verifies **bitwise identical contours, every prepared coefficient/source array and
source scalar** for eight configurations (two lenses × coarse/fine/half-dt/larger
domain); later-window cases share coarse arrays. It also records final runtime
hashes; the only other runtime difference from those optical runs removes two
blank EOF lines. Original reports, failed gates and import-time sources remain
unchanged. Current native/regression runs use the final shared geometry.

```sh
# Studio checkout
QT_QPA_PLATFORM=offscreen MPLCONFIGDIR="$PWD/local-results/v02-05/mpl-cache" \
  .venv/bin/python -m pytest tests ../WaveSimulator2D/tests -q --junitxml=local-results/v02-05/pytest.xml
.venv/bin/python -m wave_studio --check-lens-workflow local-results/v02-05/native
QT_QPA_PLATFORM=offscreen .venv/bin/python -m wave_studio --check-workflow local-results/v02-05/existing-workflow
# Engine checkout; returns nonzero on the retained optical failures
../WaveStudio/.venv/bin/python validation/lens_qualification.py --output local-results/v02-05/lenses.json
```

Selected [Studio manifest](results/v02-05/manifest.json) and
[engine manifest](../../WaveSimulator2D/validation/results/v02-05/manifest.json)
record artifact/source/test hashes and provenance. This is source validation,
not a new wheel/bundle, maximum concurrent GUI resource run or human/VoiceOver
acceptance. V02-06/07 and earlier open release findings remain separate.
[Editor guide](../docs/LENSES.md), [engine API](../../WaveSimulator2D/docs/LENSES_0.2.md),
[roadmap](../docs/ROADMAP.md).
