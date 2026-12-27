# Lens family and shared geometry

Studio 0.2.0.dev6 / engine 0.2.0.dev3 offer **Biconvex**, **Plano-convex**,
**Biconcave**, **Plano-concave** and **Meniscus lens** from Edit → Add and the scene
panel. Each new lens uses the two-surface model; existing v1/v2 legacy biconvex
lenses keep their original fixed contour, including zero edge thickness.

In **Edit**, choose a template, centre, rotation in degrees, aperture, centre
thickness, index and damping. Front/back surfaces explicitly select **plane** or
**spherical**. A plane has no radius; its radius input is hidden. A spherical
radius is signed and its magnitude must exceed half the aperture. Selecting a
template sets its surface defaults; subsequent actual surface settings determine
the geometry. The stored template/name does not override those settings or certify
the optical power of a meniscus. No Infinity sentinel is used.

Local +x is the optical axis. Front vertex is at a=−t/2, back at a=+t/2; positive
R puts the curvature centre toward +a. A rotated outline, aperture line and dashed
axis use this same convention. Drag the aperture line to translate; drag its
endpoints to rotate and resize. Radii and thickness are edited numerically.
The live dialog preview, editor outline and engine rasterizer share the same
engine contour. A valid release is one history transaction. Duplicate, Undo/Redo,
save/reopen, recovery and frozen reference/CSV/PNG scenes preserve the parameters.
Physical edits require Pause and another manual Run. Invalid, cancelled or stale
preparation leaves the previous project and paused field intact.

## Geometry rules

For |b|≤aperture/2, a spherical sag is
`b² / (R + sign(R)*sqrt(R²−b²))`; a plane has zero sag. Surfaces are
`a1=−t/2+sag(R1,b)` and `a2=+t/2+sag(R2,b)`. Both axis and edge thickness must
be positive for new lenses; the circular sag difference is monotone in |b|.
The dialog displays edge and minimum axial thickness. Crossing surfaces, invalid
radii, nonfinite parameters and out-of-domain compiled contours are rejected.

Arc sampling is independent of dx. Angular subdivision bounds chord error by
`1e-4 × aperture`, with at most 4096 segments per surface. Both faces use the
union of their transverse sample heights: interpolated polygon thickness stays
positive between common vertices, including very thin menisci. Exceeding the
segment budget is rejected. Planes may have collinear intermediate vertices.
`wave_sim2d.lenses.Lens` owns these rules; it avoids the generic polygon's
quadratic intersection scan because lens topology is certified analytically.
Ordered lens/vector/mask materials replace both index and damping. Walls retain
priority. The existing solver stencil, source forcing and measurement recurrence
are unchanged.

Quality selection uses minimum centre/edge thickness and aperture for new lenses.
Legacy lenses keep their former centre-thickness feature estimate, so migration
does not select a different historical grid. Underresolved new lens thickness
produces a warning; geometry validity alone does not establish field accuracy.
Lens preparation uses the existing bounded background queue and numerical budget;
default 512 MiB / 4096-axis limits are unchanged.

## Validation scope

[Engine geometry/API](../../WaveSimulator2D/docs/LENSES_0.2.md) and
[V02-05 evidence](../validation/V02_05_RESULTS.md) document exact legacy-array
compatibility, analytic/chord/topology tests and native editor/backend workflows.

The independent λ=2 Helmholtz volume reference passes cylinder calibration and
its grid/area-fraction/residual checks for the specified positive and negative
lenses. **Production wave-field qualification remains open:** relative field
errors are 23.17% → 9.25% (positive) and 25.82% → 12.25% (negative) at dx=1/12 →
1/24, above the unchanged 5% gate. Grid, dt, domain and window sensitivities also
fail their fixed limits. Source-aperture/boundary/transient and discretization
errors are not separated by these runs. Presets, a lensmaker formula, a visually
plausible focus or a backend agreement do not close that optical gate. Earlier
V02-03 source-field and historical lens-reference findings remain recorded.
