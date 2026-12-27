# V02-03 engine sources — 20 October 2026

Source pair: **Wave Studio 0.2.0.dev3 / WaveSimulator2D 0.2.0.dev2**.
The engine implementation is delivered; **A02-02 coarse continuous beam field
qualification remains open**. The original 5% gate is unchanged. The
[roadmap](../docs/ROADMAP.md) distinguishes implementation from this remaining
acceptance. Dedicated source editor controls/native status presentation remain
V02-04. The [engine API](../../WaveSimulator2D/docs/SOURCES_0.2.md) documents
configuration, waveform, amplitude families and numerical/resource constraints.

## Implemented behavior

- Uniform finite-aperture and diffracting Gaussian incident fields, using the
  scalar commutator over every crossing axial/diagonal stencil link. The existing
  solver stencil/time update is unchanged; sources add before wall enforcement,
  finiteness checks and detector sampling. Counterwaves are not overwritten.
- One immutable SourceTime for continuous, delayed and compact Hann-pulse timing
  across point, line, uniform and Gaussian profiles. Point/line weights and
  forcing amplitude meanings are preserved. Beam amplitude means relative
  incident displacement. Carrier and envelope share each angular component's
  delay; the Gaussian pulse model is specified explicitly in the API document.
- Read-only CPU support/phasor arrays, once-transferred solver tensors, bounded
  sparse preparation and transient waveform reservations. Full strip/stencil
  halo checks reject walls, non-vacuum coefficients, damping and boundary overlap.
  Invalid schedules before t=0 and pulses shorter than two periods are rejected.
- Scheduled Waiting/Emitting/Finished states use the complete support, including
  late angular components and zero amplitude. Chunked stepping does not retrigger
  a pulse. Reset restores time/field/measurement state; Finished does not stop waves.
- Qt-free Studio source adapter and effective-bandwidth quality preflight. The
  editor still guards execution of new source types until V02-04 controls exist.
  Source preparation receives its remaining numerical budget; defaults remain
  512 MiB / 4096 cells per axis, with a 128-MiB source workspace ceiling.

## Regression and lifecycle checks

| Check | Result | Evidence |
| --- | --- | --- |
| Final application/engine regressions | **252 passed**, 37.75 s | [JUnit](results/v02-03/pytest.xml) |
| Existing offscreen Qt/worker workflow | **Pass**, 24 checks | [Raw result](results/v02-03/existing-workflow-results.json) |
| Native CPU/MPS, all eight profile/time combinations | **Pass**, maximum relative field L2 **3.137e-6**, gate 1e-3 | [Raw result](../../WaveSimulator2D/validation/results/v02-03/backend-final.json) |
| Preparation equivalence across final hardening | **54/54 identical** per recorded earlier snapshot | [Admission bridge](../../WaveSimulator2D/validation/results/v02-03/admission-equivalence.json), [cardinal bridge](../../WaveSimulator2D/validation/results/v02-03/cardinal-equivalence.json) |

The 44 new engine regression cases cover exact waveform endpoints, delayed
continuous onset, all eight step/chunk/reset schedules, zero-amplitude status,
immutable supports, independent dense-commutator equality, full medium/halo
checks, early allocation admission, wrapped cardinal planes, old continuous
line field equality, pulse bandwidth, detector sampling order and reverse waves.
For all eight combinations, global every-step scaling error stays within 2e-5
and combined-minus-components error within 2e-4; a nonzero reverse packet crosses
the strip. Nine adapter/quality cases preserve all geometry/time/phase/amplitude
fields and verify the V02-04 execution guard.

An earlier regression run caught an outdated positional-only preparation mock;
it was adapted to check the new source-budget keyword. Its optional legacy
visualizer also timed out rebuilding a temporary Matplotlib font cache during
concurrent qualification jobs. A writable cached MPLCONFIGDIR passes that test
and the complete final suite with the original timeout. No numerical assertion
or timeout was relaxed.

## Continuous beam field qualification

Policies: [parent acceptance v1](plans/V02_ACCEPTANCE_V1.md) and the pre-run
[engine protocol v1](../../WaveSimulator2D/validation/v02-sources-v1.json).
Both use lambda=2, amplitude=1, phase=.3 and Courant=.5, without fitted gain,
phase or arrival. The continuous source starts at 8 to admit every retarded
support point; causal startup is included in the declared windows.

| Profile / angle | Coarse field L2, dx=1/12 | Fine field L2, dx=1/24 | 5% gate |
| --- | ---: | ---: | --- |
| Uniform / 0° | 5.332% | 2.899% | Coarse fails; fine passes |
| Uniform / 30° | 6.058% | 3.340% | Coarse fails; fine passes |
| Gaussian / 0° | 5.562% | 1.403% | Coarse fails; fine passes |
| Gaussian / 30° | 6.175% | 1.560% | Coarse fails; fine passes |

[Uniform raw cases](../../WaveSimulator2D/validation/results/v02-03/uniform.json)
compare space-time fields in r=3..7, |s|<=2 through t=24. [Gaussian raw cases](../../WaveSimulator2D/validation/results/v02-03/gaussian.json)
compare complex transverse profiles at r=4,8,12 and |s|<=12 over t=16..32.
Their complex amplitudes use an unfitted Fourier projection of the **causal
window** for both FDTD and reference. This is not a separately demonstrated
steady-state/window-sensitivity qualification.

The independent Gaussian reference integrates the full propagating scalar
angular spectrum with composite Simpson quadrature, independently of the
runtime's 64 Gauss nodes and truncated spectrum. It integrates the temporal
projection analytically. Reference refinement L2 is 3.20e-8, below .005.
All defined direction, backward-RMS, Gaussian peak and radius gates pass:
maximum angle error .203°, backward/forward RMS 1.047%, absolute peak error
.01075 for unit amplitude, radius relative error .077%. These are scoped field
metrics, not energy-flux or general optical-accuracy certificates.

At fixed coarse dx, halving dt yields uniform field errors 6.25–6.80% and
Gaussian complex errors 6.90–7.53%; the coarse field gate still fails.
[Uniform half-dt](../../WaveSimulator2D/validation/results/v02-03/uniform-half-dt.json),
[Gaussian half-dt](../../WaveSimulator2D/validation/results/v02-03/gaussian-half-dt.json).
The [combined larger-domain/doubled-aperture diagnostic](../../WaveSimulator2D/validation/results/v02-03/uniform-domain-aperture.json)
(domain 96, aperture 80) changes uniform field-error metrics by less than
1.4e-6 absolute and does not remove the failure. This supports a discretization/
startup limitation rather than an aperture-return explanation for these central
cases; it is an inference, not a separate sweep isolating all boundary effects.
Further Gaussian truncation/window sensitivity and a complete field release
remain open. No alternative tolerance or retuned amplitude/phase is substituted.

## Pulse field matrix

The pre-run [pulse protocol v1](../../WaveSimulator2D/validation/v02-pulses-v1.json)
keeps the parent gates. Each profile uses start=8, T=8 and T=4, phases .3 and
.3+pi/2, and both prescribed spacings: 1/12 and 1/24 for T=8; 1/18 and 1/36 for
the shortest pulse. Beam cases use 30°. Centreline samples at r=3,5,7 are compared
through t=24 without gain, phase or time fitting. Lines use their midpoint.

| Profile | Cases passed | Maximum waveform L2 | Maximum field-square time-centroid error |
| --- | ---: | ---: | ---: |
| Point / line | 16/16 | 3.795% | .04556 |
| Uniform | 8/8 | 4.707% | .05217 |
| Gaussian | 8/8 | 4.687% | .05211 |

[Point/line results](../../WaveSimulator2D/validation/results/v02-03/pulses-local.json),
[uniform results](../../WaveSimulator2D/validation/results/v02-03/pulses-uniform.json),
[Gaussian results](../../WaveSimulator2D/validation/results/v02-03/pulses-gaussian.json).
Every case passes L2<=5%, centroid error<=.2 (=.1 lambda) and reference
refinement<=.005. The largest reference refinement is 2.456e-5. Local references
quadrature-integrate the retarded 2D Green function, with its arrival singularity
removed by a cosh substitution; line integration is independent of production
trapezoidal forcing. Gaussian pulses use the full propagating angular integral
with the same defined retarded plane waveforms; uniform central waveforms are
analytic. The pre-existing analytic Hann bandwidth checks also pass in the
combined regression. Pulse detector values remain finite-window mean field
square, not integrated energy or automatic transmission measurements.

## Provenance, reproduction and limits

[Engine manifest](../../WaveSimulator2D/validation/results/v02-03/manifest.json)
and [application manifest](results/v02-03/manifest.json) retain source/test/policy
hashes, Git bases, original paths, commands and unchanged raw artifact hashes.
Both repositories contain uncommitted work; a base revision alone is insufficient.
The [development guide](../docs/DEVELOPMENT.md#engine-sources-and-pulse-qualification)
gives commands. Qualification runners intentionally return nonzero for retained
coarse failures. CPU jobs used one Torch thread and overlapped; elapsed times
are not performance acceptance. Native MPS comparisons use the final runtime.

Python imports modules once, without reload. Some longer field/pulse runs record
on-disk source drift while final preparation admission and cardinal normalization
were hardened. Those flags are retained. Two small reconstruction patches
([admission](../../WaveSimulator2D/validation/results/v02-03/pre-admission-to-final.patch),
[cardinal](../../WaveSimulator2D/validation/results/v02-03/pre-cardinal-to-final.patch))
recover the exact earlier modules and hashes when reverse-applied to a temporary
copy of the final engine tree. `source_admission_equivalence.py` compares **every
prepared array/scalar** against the final runtime for all 54 field, pulse,
backend and sensitivity configurations. Both bridges pass bitwise. Solver,
configuration and waveform code hashes are identical across these snapshots.
The manifests identify each report's snapshot and bridge; raw files are not
relabelled as unchanged-source runs.

Platform: Apple M1 / 8 GiB / macOS 27.0.1 arm64, local editable sources. This
qualifies scoped engine behavior, not new Qt source controls, human/AX access,
a new bundle, concurrent maximum-resource GUI response or CUDA hardware. Those
remain V02-04/06/07 or existing open findings. V02-03's engine code is usable;
the frozen coarse continuous beam field criterion remains explicitly open.
