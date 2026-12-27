# Wave Studio 0.2 qualification policy v1 — 19 October 2026

Established in V02-00 before product acceptance runs. This is a future test policy,
not a claim that unimplemented features pass. The CPU injection pilot has its
own frozen policies and narrower scope. Failures remain recorded; changing a
criterion requires a new policy identity, rationale and requalification.

## Numerical scenes and limits

All quantities use reference speed 1, x right/y up, arrays [y,x], float32 state.
Compare raw fields/complex amplitudes without fitting gain, phase or arrival.
Use λ=2, A=1, phase=.3, n=1 outside the named optics, Courant=.5. Qualify dx=1/12
and 1/24 (24/48 carrier cells), and independently halve dt at fixed dx. The
pilot's 24/36-cell pair only establishes feasibility. Product gates apply at
both production resolutions. A third resolution is justified only by an
unresolved deviation. Larger-domain and doubled-aperture runs measure truncation
and boundary sensitivity separately; numerical refinements never resize the
physical objects or measurement windows.
For the T=4 shortest-pulse case, use dx=1/18 and 1/36 instead, retaining
12/24 cells at its effective upper-band wavelength; do not underresolve it at
the nominal carrier-only grids.

| Check | Scene, reference and metric | Frozen gate |
| --- | --- | --- |
| A02-02 uniform direction/profile | Domain 64², centre (24,32), aperture 40; θ=0°,30°; central r=3..7, \|s\|≤2, t=0..24. Continuum plane with retarded carrier; analytic central solution valid before aperture/boundary arrivals. Relative space-time field L2 and gradient-tensor angle. | L2≤5%; angle≤1°; backward/forward RMS≤2%; fine error < coarse error |
| A02-02 Gaussian | Domain 80², centre (24,40), w0=4, θ=0°,30°; truncate \|s\|=4w0. Independent scalar angular-spectrum integration from exp(-(s/w0)²) at r=0, propagating components; profiles at r=4,8,12 over \|s\|≤3w0, t=16..32 for continuous. | Complex profile L2≤5%, absolute peak amplitude error≤3%, 1/e radius error≤5%, angle≤1°, backward RMS≤2% |
| A02-02 linearity/pass-through | Each profile; A=1 and 2 plus a reverse packet crossing the numerical strip. Compare all cells/every step against separately evolved component fields. | Scaling L2≤2e-5; combined-minus-components L2≤2e-4; nonzero transmitted reverse packet required |
| A02-03 pulse | Point/line/uniform/Gaussian; start=8, duration=8 (4 carrier periods), phase=.3; second phase=.3+π/2; additional shortest allowed duration=4. Local time function analytic; beam angular spectrum applies delays to carrier and envelope. | Exact zero forcing outside local pulse; waveform L2≤5%; arrival-centroid error≤.1λ; same time ⇒ same source status, including delayed strip endpoints |
| A02-03 bandwidth | N=T/λ≥2; relevant f_hi=1/λ+4/T, verify analytic Hann-carrier spectrum, all phases. | Integrated spectral power above f_hi≤.001; reject unsupported N<2; use λ_eff=1/f_hi for quality/dispersion |
| A02-03 controls/backend | All eight profile/time combinations: Run→Pause→Step→Run, Reset, fresh Run; fixed simulation times, not wall-clock times. CPU against MPS in identical scenes. | Exact step count/status/support; CPU/MPS relative field L2≤1e-3; no pulse retrigger on Resume |
| A02-04 geometry | Five lens presets from CONTRACT_0.2; rotation 0°,30°,90°; legacy contour uses the unchanged old generator; dx independent. | Surface positions/thickness within 1e-10 in project units for analytic sample checks; chord error≤1e-4 aperture; no crossed surfaces; old contour and prepared arrays unchanged |
| A02-04 wave optics | Domain 64×48; uniform illumination along +x; lens centre (28,24), aperture=8,n=1.5; positive R1=12,R2=-12,t=2 and negative R1=-12,R2=12,t=2. Compare complex field on x=34,38,42, y=20..28 to a separately converged scalar Helmholtz volume-integral reference. | Reference cylinder calibration≤1%; independent reference grid change≤1% complex L2 and residual≤1e-6; FDTD/reference L2≤5%; fine/coarse FDTD difference≤2%; dt/domain/window sensitivity each≤1% |

Reference scope: the existing outgoing Hankel point reference remains useful for
local sources. The finite-line window/border and lens-volume reference studies
currently fail their broader qualifications. Their old PASS demonstrations
cannot release A02-02/A02-04. V02-03 must implement the independent scalar angular
spectrum (including numerical integration refinement ≤.5%); V02-05 must first
qualify the volume reference above. If those prerequisites fail, the respective
product criterion stays open. A paraxial Gaussian or lensmaker formula alone is
not the quantitative field reference. Gaussian scope is w0/λ≥2; hard aperture
edge diffraction is allowed outside the central uniform comparison region.

Pulse metadata must preserve field-square finite-window averaging. It must not
label this value as integrated energy or infer transmission from a window
without pulse passage. Export the activation time, settling, window, overlap
weighting, dt, sample count and source time definition. Late physical ringing
is separate from nonzero source force.

## Files, geometry and native workflows

- A02-01: deterministic asymmetric 3×2 and 5×3 masks, all right-angle rotations
  and one 30° rotation; boundary cell centres; empty/full pixels; overlapping
  vector/material masks followed by walls; erase/undo/redo; crossing a source
  rejects the complete stroke. Identical canonical masks must produce bitwise
  identical prepared arrays. Thin walls and openings must be detected before Run.
- A02-05: v1 examples and frozen references migrate without changing old prepared
  n/gamma/wall/source arrays; all v2 objects roundtrip. Reference assets survive
  edits/deletion. Remove original PNG/JPEG before reopen and simulation. Test
  invalid versions, duplicate/missing hashes, padding, length, compressed bombs,
  oversize dimensions/counts/files, interrupted saves and recovery. Failure must
  retain the current project and on-disk original. The 32 MiB envelope includes
  reference metadata and embedded assets in project/recovery/scene exports.
- A02-06: M1/8 GiB, at most one import and one queued replacement; no stale result
  after cancel/project switch. Include max decoded image, aggregate masks,
  history eviction and two views. Retain the existing ≤250 ms GUI-gap criterion;
  history counts 100 transactions and 64 MiB distinct retained mask bytes.
  Record measured RSS and numerical estimates separately. CPU/MPS and native
  paint/import workflows remain required even after a passing CPU pilot.
- A02-07: actual pinned wheels and macOS bundle, offline decoder/import/save/run/
  export with no Python/network needed; source-only checks do not qualify this.
  Preserve MAC-01..06 limitations and human VoiceOver/second-machine gaps.

The existing 512 MiB estimated numerical / 4096 cells-axis defaults and interaction
budgets are unchanged. See CONTRACT_0.2 for admission accounting and the V02-00
resource report for the initial allocation probe. Native decoder performance and
combined solver/GUI memory belong to A02-06, not this standalone allocation probe.
