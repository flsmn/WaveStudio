# V02-06 — Integrated experiments and acceptance

Source pair: **Wave Studio 0.2.0.dev6 / WaveSimulator2D 0.2.0.dev3**,
20 October 2026, Apple M1 / 8 GiB / macOS 27.0.1 arm64. Engine pin and runtime
remain unchanged from V02-05. No wheel or desktop bundle is built by this package.

## Implementation and scope

Twelve packaged format-2 projects cover Painted aperture, Uniform/Gaussian beam,
five new lens templates and Point/Line/Uniform/Gaussian pulse propagation. The
three Classic format-1 files remain unchanged. All new projects use a 384² grid
and unchanged 512-MiB/4096-axis admission limits. Their JSON files are the sole
physical definitions; the grouped catalog holds only metadata/hints. Example
opening joins bounded background loading/compilation and leaves no save path.
[Experiment guide](../docs/EXPERIMENTS_0.2.md).

Functional widget checks and numerical backend comparisons are separate from
resource measurements, independent field accuracy and human/package acceptance.
The new native resource runner uses Qt exec and the production 33-ms frame poll;
functional runners and the inherited Balanced runner use their explicitly labeled
processEvents loops. The parent suite uses only the standard library and launches
fresh jobs sequentially. Frozen [integrated policy](plans/v02-integrated-v1.json),
[parent acceptance policy](plans/V02_ACCEPTANCE_V1.md) and inherited
[Balanced policy](plans/BALANCED_MAC_PLAN.md) retain their original thresholds.

## Current results and acceptance ledger

All **330 Studio + engine regressions** pass. The selected native suite completes
all six jobs with exit 0 and unchanged runtime/data hashes. It includes:

- **24** new-example editor cases (12 each on CPU/MPS): actual catalog opening,
  completed windows, Pause/Step/Resume, held references, frozen assets after edits,
  raw CSV/PNG provenance, saved project/offline reopen and fresh-clock Reset/Run.
  All 24 CSV metadata records independently confirm their actual backend and
  engine version. Twelve matched fields at 640 steps/t=40 have maximum relative
  CPU/MPS L2 **3.260e-6**, below **1e-3**. This is backend consistency only.
- Native mask painting/erasing, Escape/cancellation, pixel-equivalent import,
  original-image removal, offline reopen and matched prepared arrays/fields.
- **16** source editor cases covering all profiles/time modes and **10** lens
  editor cases covering five templates on both backends. Source superposition
  and matched backend comparisons, live timing, beam/aperture handles and frozen
  measurement provenance pass their scoped checks.
- The existing offscreen editor/worker/recovery/export workflow passes and
  compiles all three unchanged Classic projects. A packaged Classic-file hash
  comparison against the Git base also passes; migration does not rewrite them.

| Criterion | Result | Boundary |
| --- | --- | --- |
| A02-01 Masks | Scoped pass | Current geometry/error regressions and native drawing/import/offline workflow |
| A02-02 Sources | **Failed** | Retained coarse continuous-field error exceeds 5%; current controls/backend checks pass |
| A02-03 Pulses | Scoped pass | Current analytic/lifecycle/native cases plus 32 retained independent pulse cases; no fresh dev3 field study |
| A02-04 Lenses | **Failed** | Five-template geometry/editor passes; production fields and sensitivities remain failed |
| A02-05 Files/provenance | Scoped pass | Migration, errors/recovery, embedded assets and all 24 new reference/export/offline cases |
| A02-06 Interaction/resources | **Partial** | Selected current measured gates pass; human/AX and retained context-dependent resource findings remain open |
| A02-07 Package | **Deferred** | Actual supplied-wheel/bundle/offline/clean-machine acceptance belongs to V02-07 |

The [machine-readable ledger](results/v02-06/acceptance.json) reports
`functional_checks_passed=true`, `measured_resource_gates_passed=true`,
`release_ready=false`. Its intentional **exit 1** means verified open release
gates; invalid/missing/changed evidence uses exit 2. Passing functional tests
cannot turn a failed, partial, missing or deferred mandatory gate into release
readiness. [Manifest](results/v02-06/manifest.json),
[JUnit](results/v02-06/pytest.xml),
[native suite](results/v02-06/native-suite/suite-results.json).

## Native resources and remaining scope

The new Qt-exec run combines a **1024²** numerical grid, Gaussian pulse source,
new lens and two views. It decodes a **4096² RGBA PNG while the paused solver is
still retained**, explicitly resizes to the **2048²** canonical maximum, saves,
removes the original image and reopens offline. Four distinct 2000² material
assets exercise the **16,000,000-pixel aggregate maximum** with unchanged
512-MiB/4096 admission. Numerical estimate including source buffers is about
125.4 MiB; decoder working reservation is **126.1 MiB**, within 128 MiB.

It performs **140 alternating Paint/Erase controller transactions**, including
two actual viewport strokes, with one transaction per stroke. History retains
**100 edits / 52,000,000 distinct packed bytes**. With this history still retained,
it runs two views in Performance mode. A frozen-reference edit that would raise
assets to 20M pixels is rejected without changing the paused project, scene,
frame, run identity or history. A separate real History-kernel workload evicts
older entries at **32 transactions / 66,000,000 bytes**, below **64 MiB**; it is
explicitly not a UI bulk-paint feature.

Run-time source edits are rejected; paused source edits invalidate results and
require manual Run. Repeated Pause/Step/Resume preserves the clock, with exactly
one step and stable paused counts. Preparation peaks at **one active + one latest
pending** job. A controlled barrier holds an actual candidate before compilation
for cancellation/project switching; after release the real cancelled compilation
finishes and its arrays are discarded. Only the latest project installs.

| Observation | Integrated Qt exec | Inherited Balanced pump | Unchanged limit |
| --- | ---: | ---: | ---: |
| Largest gated GUI heartbeat gap | 123.187 ms | 37.851 ms | <250 ms |
| Largest Pause acknowledgement | 57.953 ms | 88.624 ms | <250 ms |
| Process peak RSS | 784.03 MiB | 1004.58 MiB | <2048 MiB |
| Largest sampled stage-end MPS driver allocation | 96.42 MiB | 1117.14 MiB | <2048 MiB, independent |
| First advancing frame | 0.284 s | 1.108 s | <10 s |
| Reset/release acknowledgement | 15.810 ms | 22.288 ms | <2000 ms |
| Active shutdown | 15.971 ms | 154.943 ms | <2000 ms |

The inherited Balanced scene is the unchanged legacy **3780 × 2268** raster,
using its explicit **768-MiB** project budget; this does not change defaults or
certify High Quality. Its preparation takes **0.547 s**, below 5 s. Timed
Reset/shutdown in the integrated sequence follows cancellation and the switch to
the 384² Uniform-beam project; the Balanced check separately times the large
solver. Initial integrated startup (**245.182 ms**) and fixture generation are
reported separately from the operational latency gate. Largest timed handlers
also remain below 250 ms. No timer/pause threshold was relaxed.

The standalone decoder passes its independent **384-MiB RSS** gate at
**261.95 MiB**; it is not a concurrent-editor latency check. MPS driver figures
above are phase-end observations, not a continuous allocator-peak trace. They
and RSS overlap on unified memory and must not be summed. The integrated host
was on AC power, with no recorded thermal/performance warning; system swap was
5300.81 MiB before/after. This is whole-system context, not per-process attribution
or clean-machine acceptance. Detailed timings, rates, retained reservations,
source hashes and scope are in the raw reports:
[integrated](results/v02-06/native-suite/resources-native/integrated-resource-results.json),
[Balanced](results/v02-06/native-suite/balanced-native/resource-results.json),
[decoder](results/v02-06/decoder-results.json).

## Retained initial workflow finding

The first full native example runs completed the twelve CPU cases and stopped at
the first MPS painted-aperture edit. Initial diagnostic improvements (settling
layout and resetting the test cursor) did not fix it. A temporary instrumented
workflow then recorded a visible range of approximately x=-1948…1996,
y=-2503…2551: intended world points (22,24) and (26,24) mapped to the same pixel
and were received near (22.54,16.81). No mask pixels changed.

This exposed cumulative camera expansion through secondary aspect-locked layout
changes. The editor now distinguishes a changed requested camera from a resized
secondary visible range and uses the primary camera for layout changes. Secondary
automatic image ranging is disabled; explicit range changes/pan/zoom remain
bidirectional. A repeated-project/layout regression and the full native example
workflow cover the correction. Failed reports and coordinate diagnostics remain
selected evidence. The numerical solver and tolerances are unchanged.

An early suite was invalidated by editing diagnostic sources during its run;
its `sources_unchanged_during_run=false` remains recorded. Its resource gate observations are not used
as final acceptance. Later selected runs require unchanged hashes throughout.

## Retained independent accuracy evidence

V02-06 changes no engine runtime. The ledger verifies the full final V02-05
engine/reference SHA-256 map, all selected V02-03/V02-05 artifact hashes and the
recorded admission/cardinal/lens equivalence bridges. V02-03 source core files
(config, sources, solver, measurements, dispersion and masks) remain byte-identical.
V02-03 field reports actually ran on engine dev2; dev3 adds lens geometry/version
changes. Their raw drift flags, snapshots and bridges remain intact. Reusing these
studies is **not a new independent field run** on dev3 or a precision certificate
for the new example windows. See [V02-03](V02_03_RESULTS.md) and
[V02-05](V02_05_RESULTS.md) for exact policies and provenance.

- Continuous beams at dx=1/12 (24 carrier cells, wavelength 2) retain approximately
  **5.3–6.2%** field/profile errors, exceeding the unchanged **5%** gate. The
  dx=1/24 subcases improve to approximately **1.4–3.3%** and pass their own field
  gates; this does not release the coarse range.
- All **32** retained independent pulse cases pass their specified waveform,
  centroid and refinement gates. Current controls and analytic regressions are
  checked separately. This does not certify arbitrary pulse duration/bandwidth.
- The positive/negative lens independent reference prerequisites pass: exact
  cylinder final L2 **0.0192%**, lens-reference grid change **0.1208% / 0.2164%**,
  subcell change **0.00682% / 0.00782%**, residual below **9.54e-10**.

Production lens measurements remain failed:

| Relative L2 quantity | Positive lens | Negative lens | Unchanged gate |
| --- | ---: | ---: | ---: |
| Coarse field against reference | 23.17% | 25.82% | 5% |
| Fine field against reference | 9.25% | 12.25% | 5% |
| Spatial refinement | 16.84% | 16.41% | 2% |
| Half time step | 4.58% | 4.65% | 1% |
| Larger/translated domain | 1.22% | 1.65% | 1% |
| Later window | 13.16% | 6.74% | 1% |

These are the V02-05 ±12-radius, aperture-8, thickness-2, wavelength-2 scenes,
window 64–80. The eight-case exact contour/prepared-array/scalar bridge binds
those reports to the final common-partition geometry. Aperture, boundary,
startup/window and discretization effects coexist; no single cause is established.
The older wavelength-0.8 lens reference's **0.9749%** grid change against **0.5%**,
finite-line window/border findings, slit/preset limits and MAC-01 remain open.

## Remaining release boundaries

A selected resource pass cannot erase the historical **500.86-ms** dev8 and
**252.316-ms** dev11 GUI gaps against **250 ms**. Power/activity, accessibility,
thermal state, other system load, long sessions, all simultaneous maxima and
larger configurable budgets need their own matched acceptance. RSS peaks and
MPS allocations overlap on unified memory; they are reported independently and
must not be added. Reset release concerns solver/cache ownership, not a reduction
in historical peak RSS.

The structural scene-outline loss in the retained human VoiceOver follow-up
remains open. Programmatic widget, viewport and timing checks do not close native
keyboard/human usability or AX. Actual pinned-wheel/macOS-bundle example/decoder
checks, offline execution without source/Python and a second clean Mac remain
V02-07/MAC-04–06. No new release candidate or M4 completion is asserted while
mandatory A02-02/A02-04 fields fail and those scopes remain uncompleted.
