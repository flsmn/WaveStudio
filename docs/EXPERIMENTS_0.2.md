# Integrated experiments for 0.2

Open **File → Examples** and choose a category. Preparation runs in the
background; the experiment opens stopped with no save path. Press Run and allow
the detector window to complete, then Pause and Hold reference before editing.
Save as creates your own format-2 project. CSV and PNG retain the scene, source
timing and actual measurement window.

Use View → Fit experiment (Ctrl+0) or zoom to inspect small features before painting. Both views keep the same physical units per pixel.

The catalog contains 15 editable projects. The three unchanged Classic files
(Double slit, Refraction and Biconvex lens) are format 1 and migrate in memory.
The twelve new format-2 projects use a 48 × 48 domain, dx=0.125 (384² cells),
Custom quality, CPU and Economical mode. Their saved admission limits remain
512 MiB and 4096 cells per axis; neither display contrast nor compute mode
changes numerical quality. Lengths and times are project reference units, c0=1.

| Category | Example | Suggested observation |
| --- | --- | --- |
| Masks | Painted aperture | Select Editable double slit, Pause, then Paint/Erase; compare a held detector reference. The embedded binary layer requires no image file. |
| Beams | Uniform beam | Finite aperture at 15° from +x; inspect diffraction at the edges. |
| Beams | Gaussian beam | Same direction; solid handles indicate the 1/e field waist, dashed extent the injection support. |
| Lenses | Converging biconvex | Positive two-surface lens under uniform illumination. |
| Lenses | Plano-convex | Front plane and negative signed back radius. |
| Lenses | Diverging biconcave | Compare with Converging biconvex under the same illumination. |
| Lenses | Plano-concave | Front plane and positive signed back radius. |
| Lenses | Meniscus | Two positive signed radii; both surfaces and thickness determine optical power. |
| Pulses | Point pulse propagation | Circular propagation after compact forcing ends. |
| Pulses | Line pulse propagation | Bilateral line forcing; amplitude is per length. |
| Pulses | Uniform pulse propagation | Directed finite-aperture packet continues after Finished. |
| Pulses | Gaussian pulse propagation | Retarded angular packet; the support can finish after its centre. |

The new sources use wavelength 2 and start time 8. Pulse duration is 32
(16 carrier periods). The pulse detector integrates 24–72; Painted aperture
and continuous beams integrate 40–56; new lenses integrate 48–64. These are
finite demonstration windows, not assertions of steady state or full packet
collection. Observe to at least the window end. Pause → Run preserves the
clock; Step advances once; Reset or a physical edit requires a fresh manual Run.
A Finished source stops forcing while its field continues propagating.

Detector intensity is mean u² over the stated window, not pulse energy, optical
power or automatic transmission. Point, line and incident-beam amplitudes have
different meanings; equal numeric amplitudes do not imply equal power. Main-view
Intensity is an exponential live preview. Its range (initially 0.5) and Field
contrast (initially 1) affect display only. See [sources](SOURCES.md).

These examples establish usable integrated workflows. They do not certify
quantitative optics: the retained coarse continuous-beam and positive/negative
lens field gates fail. The scalar 2D model, static materials, damped boundary
and finite measurement windows require convergence and sensitivity studies.
[Acceptance results](../validation/V02_06_RESULTS.md) retain the numerical,
resource, accessibility and package findings.
