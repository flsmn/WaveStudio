# Application / engine contract 0.2 — V02-00, revision 1

Status: implementation contract established 19 October 2026. Studio 0.2.0.dev6 pins engine 0.2.0.dev3, which implements the source/pulse API in V02-03. Source editor integration is implemented in V02-04; coarse-grid beam field qualification remains open. See [source implementation](../../WaveSimulator2D/docs/SOURCES_0.2.md).
The base stencil/lifecycle behavior still follows [contract v1](CONTRACT.md);
V02-04 implements source editing/status/measurement timing; V02-05 implements the shared lens geometry/editor; its wave-field gates remain open. [MASKS.md](MASKS.md) specifies the implemented import, raster, resolution and resource bounds. See [PROJECT_FORMAT_2.md](PROJECT_FORMAT_2.md)
for implemented APIs and runtime validation. The engine stays Qt-free.
[Qualification policy v1](../validation/plans/V02_ACCEPTANCE_V1.md) fixes scenes,
metrics and acceptance before those implementations are measured. The [engine
source pilot](../../WaveSimulator2D/docs/V02_SOURCE_PILOT.md) derives the injection.
Current work status lives only in ROADMAP.md.

## Sources: spatial profile and temporal definition

`SourceObject` will contain explicit `profile` (`point`, `line`, `uniform`,
`gaussian`) and an immutable shared time specification: `mode` (`continuous`,
`pulse`), `start_time`, `duration` (positive for Pulse). Wavelength, amplitude and
phase remain source properties; phase is in radians and wavelength in reference
lengths. Start is finite and nonnegative. Continuous uses local time
`τ=t-start_time`, zero before start and `A*sin(2π τ/λ+phase)` from start onward.
At start=0 this reproduces the old evaluation, including arbitrary phase.
Pulse is `A*sin(2π τ/λ+phase)*sin²(π τ/T)` for `0<τ<T`, exactly zero otherwise.
All values must be finite, amplitude≥0 and λ>0. The pilot's continuous phase-zero
onset uses τ>0; the zero endpoint is identical for that measured phase.

| Profile | Geometry | Meaning of amplitude |
| --- | --- | --- |
| point | start coordinate; no end | Integrated delta forcing; bilinear weights sum to 1/dx² |
| line | distinct start/end | Forcing per arc length; existing trapezoidal integration and normalization |
| uniform | centre, angle (radians), finite aperture width>0 | Relative incident displacement inside the aperture in empty n=1 reference medium |
| gaussian | centre, angle, waist radius w0>0 | Relative waist-centre displacement; waist field exp(-(s/w0)²), w0 is the 1/e field radius |

Angles are counterclockwise from +x. The direction `d=(cos θ,sin θ)` points
**away from** the injection plane; `s` increases along `(-sin θ,cos θ)`. Line
sources remain bilateral. The UI distinguishes **Forcing amplitude** from
**Incident field amplitude**. Crossing those amplitude families on a profile
switch requires an explicit new amplitude entry/acknowledgement; no silent
reinterpretation or claim of a universal conversion. A valid time definition
survives all profile changes.

Engine preparation compiles profile and time into immutable CPU arrays/specs;
solver construction transfers once. Local sources sum dt²*force at t[n] into
the centred update. Beam sources add the scalar commutator over every axial
**and diagonal** crossing link, using incident v_j at t[n]; they never replace
field values. All strip targets, neighbours and interpolation support must lie
in n=1, zero material/border gamma and outside walls/fixed boundary. Validate the
whole strip, including Gaussian truncation at ±4w0. A later material can be in
the beam's path. Multiple incident sources superpose. The qualified Gaussian
range starts at w0/λ≥2 and uses diffracting angular-spectrum propagation.

Beam `τ=t-start_time-r_j` applies to carrier **and** envelope at each support
coordinate. Earliest/latest times derive from the complete prepared support;
Waiting precedes its first active contribution, Emitting includes the interval
through its last contribution, Finished begins at its last pulse end. Zero
amplitude still has the same scheduled status. A local Pulse is Waiting for
t≤start, Emitting for start<t<start+T, Finished for t≥start+T; a continuous source
is Waiting before start, Emitting from start (never Finished). For a beam use
min/max retarded support times, including finite delays; reject schedules whose
earliest support activity would be before t=0. Pause/Step/Resume preserve time;
Reset/new run begins at zero. A Finished source does not stop propagation.

## Pulse bandwidth and quality

The supported initial range is T/λ≥2. Define the relevant upper frequency
`f_hi = 1/λ + 4/T` and effective vacuum wavelength `λ_eff=1/f_hi`. Use this
wavelength divided by max(n), together with actual geometry, for resolution
and Fourier-symbol phase-drift preflight. Existing quality presets continue to
have their own wavelength/phase gates; 12 cells per λ_eff is a minimum warning
threshold, not an accuracy certificate. The CPU pilot showed that 12 cells per
**carrier** wavelength failed its 8% field gate, while finer grids are measured
separately. Product field accuracy still requires the frozen A02 checks.

For audit, the Hann transform is
`W(f)=T exp(-iπ fT)[.5 sinc(fT)+.25 sinc(fT-1)+.25 sinc(fT+1)]`,
with sinc(x)=sin(πx)/(πx). The real carrier spectrum is
`[exp(i phase)W(f-f0)-exp(-i phase)W(f+f0)]/(2i)`.
The allocation/bandwidth runner checks short pulses, fractional cycle counts
and quadrature phases against Parseval. The cutoff means omitted spectral
**power**≤.1%, not compact spectral support. For |a|≥4,
`|W(a/T)|≤T/[2π |a|(a²-1)]`; integrating the squared two-side bound gives
out-of-band power≤1.13e-5 T. Hann² has cosine coefficients 3/8,-1/2,1/8;
the triangle bound on its shifted sinc terms at a=2N≥4 is
`T/[π(a-2)]≤T/(2π)`. Total signal power is therefore at least
`3T/16-T/(4π)>.1T`. The tail fraction is <1.13e-4, below .001 for every phase.
No spectral criterion permits ignoring unresolved mask features or lens necks.

## Raster masks and ordered materials

A canonical asset is a binary array [row,column], row 0 at the **top** of the
unrotated object. It has no Qt image or tensor. A mask object holds asset hash,
centre (x,y), positive physical width/height, counterclockwise angle and mode
`wall` or `material`. A material mask has constant n in [1,4], gamma≥0. Empty
pixels are transparent to underlying objects; there is no coefficient blending.

For a world cell centre p, inverse-rotate p-centre to local (a,b). Select only
`-w/2<=a<w/2` and `-h/2<b<=h/2`. Then
`column=floor((a/w+.5)*pixel_width)`,
`row=floor((.5-b/h)*pixel_height)`.
This half-open convention maps top/left boundaries to pixel zero and excludes
bottom/right; it also fixes the y-up/image-row inversion. Nearest pixel only;
no antialiasing or resampling when the solver grid changes. Conversion from
source images first applies orientation, then a user-confirmed binary alpha
selection and grey threshold/inversion. The resulting canonical mask is truth;
original filenames and images are unnecessary for simulation or reopening.

Walk vector/lens/material-mask objects in one scene order; a later occupied
material replaces **both** n and gamma. Union all wall pixels and old walls
independently and impose u=0 on both time levels. Use the same geometry and
ordering in preview and compilation. Validate source support before committing a change. Unresolved wall pixels/openings
and diagonal-only contacts remain editable but block Run with concrete diagnostics;
see the conservative resolution rule in [MASKS.md](MASKS.md). One stroke is one immutable-asset
history transaction. Escape/invalid stroke preserves the last valid model and
run. Paint only before Run or after Pause; transient strokes never invalidate
physics until confirmed. Asynchronous imports/preparation carry project ID and
generation; discard cancelled/stale completions. Only one active decode and one
replaceable pending job; no unbounded image/job queue.

## Lenses: two surfaces and explicit thickness

Local optical axis a points along local +x, b along +y. Rotation maps these to
world x/y. Surface 1 is the left/front surface at a=-t/2 on the axis; surface 2
is the right/back surface at a=+t/2. Radius is signed **toward the centre of
curvature in +a**. Planes use `kind=plane`, no radius and no Infinity sentinel.
Spherical surfaces use `kind=spherical`, finite nonzero R with |R|>aperture/2.
For |b|≤aperture/2:

`sag(R,b)=R-sign(R)*sqrt(R²-b²)` (evaluate stably via `b²/(R+sign(R)*sqrt(R²-b²))`),
`a1(b)=-t/2+sag(R1,b)`, `a2(b)=+t/2+sag(R2,b)`; a plane's sag is zero.

```text
                  b ↑          R>0: curvature centre to the right
 front surface 1    |    back surface 2
                 (  |  )       example biconvex: R1>0, R2<0
              -t/2  +t/2  ───→ a (local optical axis)
```

Examples (aperture=8, n=1.5, gamma=0, lengths in project units):

| Template | R1/type | R2/type | t | Edge thickness |
| --- | --- | --- | --- | --- |
| biconvex | +12 | -12 | 2 | ≈.6274 |
| plano-convex | plane | -12 | 2 | ≈1.3137 |
| biconcave | -12 | +12 | 2 | ≈3.3726 |
| plano-concave | plane | +12 | 2 | ≈2.6863 |
| meniscus | +12 | +16 | 2 | ≈1.8218 |

Front/back are geometric names, independent of illumination direction. Flipping
an asymmetric lens requires rotating it or transforming both surfaces, not
changing one sign. Meniscus power depends on both radii and t. Validate positive
axis **and all-aperture** thickness, no surface intersections or self-crossing
contour; close at the aperture endpoints. The sag difference is monotonic in
|b| for these circular/plane surfaces, so axis and edge minima suffice. Adaptive
arc subdivision has maximum chord error 1e-4*aperture, capped at 4096 segments
per surface; reject rather than silently exceed the error budget. Geometry is
dx-independent; preview and engine share the same contour. Quality uses actual
minimum thickness and openings, not just aperture/radius.

Legacy biconvex objects explicitly use `geometry_version=legacy_biconvex_v1`:
retain the old radius/aperture and existing `lens_vertices()` contour exactly,
including its allowed zero edge thickness and fixed subdivision. An explicit
conversion to the general shape can be offered later. No implicit retessellation
on load. General new shapes require strictly positive edge thickness.

## Format 2, migration and provenance

JSON envelope remains `{format:"wave-studio",version:2,project:{...}}`. Assets
live once in `project.assets`, keyed by SHA-256 of the canonical uncompressed
representation: ASCII `wave-mask-v1\n{width}\n{height}\n` followed by row-major
bits packed MSB-first (`numpy.packbits(bitorder="big")`), zero tail padding.
Asset entries carry width/height, `encoding="bitpack-zlib-base64-v1"` and payload.
Use zlib (not arbitrary archives); validate Base64 strictly, reject duplicates,
unknown encoding, trailing compressed streams, nonzero pad bits, mismatched
hashes or any decompressed length other than ceil(width*height/8). Bounded
streaming decompression reads at most expected length+1; never trust a claimed
uncompressed size. References point to the same asset table and freeze their
own complete scene. Garbage collect only assets unreachable from BOTH current
scene and frozen references. Exported scenes/references include required assets.

V1 migration happens in memory only: infer point vs line from end, set
Continuous/start=0, preserve amplitude/wavelength/phase and line normalization;
mark lenses legacy without changing the old contour or prepared coefficients.
Historical references retain their engine version and measurement provenance;
they are not labelled as measured with 0.2 pulse/beam semantics. No live field is
migrated. Do not rewrite the file merely by opening it. Before the first save of
a v1 file, explain older Studio cannot read format 2; use the existing atomic
save path, including recovery. Every newly saved file uses format 2 after V02-01.

Source exports include profile, amplitude meaning, complete temporal definition,
beam angle/width/truncation and actual grid/dt/backend. Measurement exports
include the actual mean-u² window definition and frozen scene/assets. PNG/CSV
scene metadata uses the same version and budgets; do not emit dangling hashes.

## Resource admission, fixed initial budgets

These limits are global per project, including frozen reference assets. Count
unique canonical hashes once; UI sharing is not permission to skip accounting.

| Resource | Hard initial limit |
| --- | --- |
| Original PNG/JPEG file | 16 MiB; read at most limit+1 |
| Decoded source | each axis≤4096 AND total≤4096² pixels; estimate RGBA before decode |
| Canonical asset | each axis≤2048 AND total≤2048² binary pixels |
| Assets over scene and references | ≤16,000,000 pixels, ≤256 unique assets |
| Project/recovery/embedded-scene export | 32 MiB serialized envelope; read/write checked |
| History | 100 transactions AND 64 MiB distinct retained mask contents; undo+redo combined |
| Import/stroke/asset working buffers | 128 MiB aggregate reservation; one active decode |
| Numerical admission | Existing 512 MiB / 4096 cells-axis defaults; explicitly count new workspaces inside that budget |

Larger source images require explicit downscaling in the import UI; never
silently alter the canonical confirmed mask. A 16,000,000-pixel bitpacked asset
set is ≤2,000,000 bytes; editable bool representation is ≤16,000,000 bytes.
4096² RGBA is 64 MiB and grey staging 16 MiB. Budget serialized JSON as UTF-8
bytes, plus live parse/base64/decompression buffers; bound allocations **before**
creating them. History accounts actually distinct backing allocations (packed
or byte-mask), not a repeated reference per transaction. Evict oldest complete
transactions until both limits hold; an individually oversized edit cannot be
retained as history. Current project/reference assets are accounted separately
and remain valid if old history is evicted.

Keep conservative `72*nx*ny` existing numerical estimate and add all extra CPU/
device mask rasters, incident arrays, sparse support/coefficient arrays, transfer
staging and backend workspace before allocation. Include simultaneous old/new
prepared generations in peak accounting; if the reservation cannot fit, release
obsolete work or reject preparation. Never raise the default automatically. No
full field history or full-grid time-dependent source stack. Runtime/Qt/torch/
driver/render memory remains additional and must be measured on M1/8 GiB in
A02-06. The standalone V02-00 allocation probe reviews these initial limits;
it is not a native decoder or integrated GUI performance qualification.

## V02-03 implementation clarification

The [engine source contract](../../WaveSimulator2D/docs/SOURCES_0.2.md) specifies
Gaussian angular quadrature, finite spectral/spatial truncation and component
support timing. For each Gaussian component, the retarded coordinate is its
plane projection `r*cos(alpha)+s*sin(alpha)`; both carrier and envelope use it.
The carrier angular density is fixed; this is not a frequency-independent
Gaussian waist for every off-carrier pulse frequency. The full propagating
reference is integrated independently and its quadrature is refined. The
[V02-03 results](../validation/V02_03_RESULTS.md) preserve the original coarse
field gate failures. No acceptance threshold in the frozen policy is revised.

V02-05 contour hardening uses a common union of transverse arc sample heights on both faces, retaining the chord bound and segment cap while preventing polygon crossings for very thin menisci. Legacy contours are exempt from retessellation. See [lens guide](LENSES.md).
