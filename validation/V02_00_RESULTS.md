# V02-00 evidence — 19 October 2026

Baseline: Wave Studio **0.1.0**, WaveSimulator2D **0.1.0.dev5**; macOS arm64,
8 GiB target. V02-00 adds a validation prototype and implementation contracts;
it does not yet change the installed model, project format or editor tools.
The sole ongoing-work tracker is [ROADMAP.md](../docs/ROADMAP.md).

## Contracts and predeclared qualification

[CONTRACT_0.2.md](../docs/CONTRACT_0.2.md) fixes source profile/time semantics,
forcing versus incident-field amplitude, retarded pulses, mask orientation and
material/wall precedence, signed lens surfaces with examples, legacy contour
preservation, format-2 assets/migration and bounded resource accounting.
[V02_ACCEPTANCE_V1.md](plans/V02_ACCEPTANCE_V1.md) fixes product scenes, independent
references, numerical limits, file-error cases and native/resource gates before
those later acceptance runs. The scalar [derivation and pilot](../../WaveSimulator2D/docs/V02_SOURCE_PILOT.md)
uses the actual production recurrence, including all eight neighbouring links;
there is no second FDTD implementation or compensating volume source.

## Directional feasibility: failed coarse run retained

The initial [v1 report](../../WaveSimulator2D/validation/results/v02-00/pilot-v1-underresolved.json)
fails its unchanged 8% forward-field limit at **12 carrier cells**: 12.76–14.60%
relative field L2. Direction, backward leakage, linearity and refinement pass.
At 24 cells the errors fall to 3.17–4.20%. This is a measured resolution limit,
not a passing source certification at 12 carrier cells.

[v2 policy](../../WaveSimulator2D/validation/v02-pilot-v2.json) retains **all** v1
metric limits but admits 24/36 carrier cells (12/18 cells at the selected upper
pulse-band frequency). Its [final report](../../WaveSimulator2D/validation/results/v02-00/pilot-v2.json)
contains eight passing cases and four passing refinement pairs:

| Mode / angle | Forward field L2, 24 → 36 cells | Backward RMS, worst of pair | Direction error, worst of pair |
| --- | --- | --- | --- |
| Continuous / 0° | 3.879% → 2.131% | .158% | <.001° |
| Pulse / 0° | 3.168% → 1.402% | .116% | <.001° |
| Continuous / 30° | 4.204% → 2.279% | .141% | .166° |
| Pulse / 30° | 3.570% → 1.578% | .129% | .158° |

Fine/coarse errors are .442–.549 (limit .8). Pulse amplitude-scaling L2 is
≤6.83e-7 (limit 2e-5), and counterwave superposition L2≤2.20e-5 (limit 2e-4).
The reverse packet reaches the backward probes. The prescribed pulse contribution
is exactly zero before/after all retarded support intervals; the total field
is not cleared. These are central, wide-aperture, homogeneous CPU results;
backward RMS is a windowed field ratio, not energy flux. Gaussian profiles,
finite-aperture edge sensitivity, product detector timing, MPS and native UI
remain later qualification scopes.

## Pulse bandwidth and initial resource budgets

The [foundation report](results/v02-00/foundation-v1.json) checks the analytic
Hann-carrier spectrum against time-domain power for durations from 2 to 16
carrier cycles, including fractional cycles and four phases. The largest
measured fraction above `f_hi=f0+4/T` is **9.397e-6** (limit .001). The contract
also gives a conservative all-phase tail bound <1.13e-4 for N≥2. Quality must
use `λ_eff=1/f_hi`, not the carrier alone. N<2 is outside the initial support.

The standalone allocation probe touches max-sized RGBA/grey/input buffers,
16,000,000 mask pixels, packing/compression/base64 staging, a 64 MiB history
reservation and 32 MiB file-envelope buffer. Recorded peak RSS is **279.9 MiB**
(limit 384 MiB); import/staging reservation is **106.4 MiB** (limit 128 MiB).
This supports the initial 16 MiB input, 4096² decoded, 2048² canonical,
16,000,000 aggregate pixels, 64 MiB history and 32 MiB file limits. Asset count
is capped at 256. Numerical defaults remain 512 MiB and 4096 cells/axis;
new numerical buffers must be added within the selected budget.

No real decoder, Qt loop or simultaneous solver is part of this allocation
probe. Native combined RSS, responsiveness (unchanged 250 ms GUI-gap gate),
import cancellation, asynchronous preparation and maximum-history interactions
must still be measured in A02-06. Historical failures are not closed by this
standalone result.

## Software verification and reproduction

The combined source regression passed **128 tests**, including four directional
pilot checks (pulse timing, axial/diagonal commutator and reverse-wave passage)
and two spectral checks (direct complex quadrature and absolute Parseval power).
Command, from WaveStudio:

```sh
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest tests ../WaveSimulator2D/tests -q
.venv/bin/python scripts/check_v02_foundation.py --output local-results/v02-foundation.json
```

From WaveSimulator2D:

```sh
../WaveStudio/.venv/bin/python validation/directional_pilot.py --output local-results/v02-pilot.json
```

The second command needs access to `sysctl hw.memsize` for actual target RAM
metadata. Reports include platform, package versions, source and policy hashes;
the pilot also includes the engine Git base and verifies no source changes
during its final run. [Evidence hashes](results/v02-00/manifest.json) bind the
selected reports; the retained v1 runner reconstruction patch reproduces the
original failed-run source hash. Regression tests are not physics acceptance.

## Estimate after the pilot

The additive injection mechanism is feasible in the measured range. V02-03 still
needs scalar angular-spectrum incidents, finite-aperture/Gaussian qualification,
backend preparation and product sampling integration; V02-05 still requires a
qualified independent lens-field reference. No existing failed reference study
is treated as passed. Keep their original package allowances rather than
reducing them on the basis of this narrow pilot.

Remaining V02-01..07: **25–40 concentrated person-days**, or about **30–48 days**
with 20% reserve (roughly 6–10 full-time weeks). This replaces the original
33–52-day estimate only for the remaining work after V02-00; it is not a delivery
date. V02-01 is the next package: model, shared mask assets and format-2 migration.
