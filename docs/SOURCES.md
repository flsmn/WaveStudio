# Source editing and pulse measurements

Studio 0.2.0.dev6 uses engine 0.2.0.dev3. Add **Point source**, **Line source**,
**Uniform beam** or **Gaussian beam** from Edit → Add or the scene panel. Their
shared properties dialog offers **Continuous / Pulse**, reference wavelength,
amplitude, phase in degrees and start time. Pulse duration uses project time;
**Duration / carrier periods** is an additional input helper. Changing wavelength
keeps the physical duration; changing spatial profile keeps the time definition.
A Hann pulse must last at least two carrier periods.

Point amplitude is integrated additive forcing; line amplitude is forcing per
length and radiates to both sides. Uniform/Gaussian amplitude is incident field
displacement in vacuum. Changing between these units requires re-entering the
amplitude or explicitly accepting it. No numerical conversion is inferred.

## Beam geometry and validation

Beam direction is measured counterclockwise from +x in degrees. The centre and
arrow show its direction. Drag the transverse line to translate it; drag its
endpoints to resize and rotate it. Uniform endpoints show aperture width.
Gaussian endpoints show the **1/e field waist diameter**, not intensity width;
the dashed line shows the complete **±4 waist-radius injection extent**. Numeric
centre, angle and width use the same model as these handles. Gaussian waist radius
must be at least two reference wavelengths. Each completed valid drag is one
Undo entry.

The whole injection strip and stencil halo must fit inside undamped, wall-free
vacuum (n=1, material damping=0), including masks. A sufficient start delay is
required so no support would emit before t=0. Invalid candidates leave the
project, history and paused field intact and show the engine's correction hint.
Beam/pulse preparation and file/recovery loading use one background task with one
replaceable pending task. **Cancel preparation**, Reset and project replacement
prevent obsolete results from installing. Only a successfully prepared candidate
becomes a physical edit; the changed scene then needs a manual Run.

Preparation admission includes retained CPU geometry/source buffers, the actual
live solver reservation even during pending Reset, the new scene and its bounded
source workspace. The default 512 MiB / 4096-axis limits remain unchanged. These
estimates exclude runtime/allocator/rendering overhead. Reset must be acknowledged
before its live reservation is released.

## Source clock and detector windows

The scene list shows **Waiting / Emitting / Finished** at the accepted frame's
simulation time. Beam states include all support delays and late Gaussian angular
components. Pause → Run and Step continue the same clock. Reset or a fresh Run
starts at zero; Finished means excitation ended, while existing waves keep
propagating. A continuous source has no Finished state. Before a run the caption
explicitly identifies the scheduled t=0 state.

Detectors remain passive. Settling and window duration are relative to their
worker-acknowledged activation time. Editing one detector during a run starts only
its new measurement revision; source timing, the field, other detectors and held
references continue. The Measurements panel gives actual window bounds, activation
and offsets from pulse start (selected pulse, otherwise up to three). Before a
run it gives the planned fresh-run bounds. Allow for travel time and late waves:
an excitation's Finished state does not establish pulse passage at a detector.

Intensity profiles are finite-window **mean u²**, from bilinear interpolation of
cell field-square samples with endpoint time quadrature and fractional boundary
weights. They are neither pulse energy nor automatic transmission. A window that
misses a pulse cannot establish transmission. The signed Field profile remains
an instantaneous bilinear field snapshot.

Held references and CSV retain the original scene, full source/time/amplitude
semantics, Hann envelope, support-delay bounds, Gaussian truncation/angular model,
actual activation/window/sample definition and engine/run/grid/backend provenance.
PNG includes source schedules, detector definitions and actual window definitions
at capture. The Measurements panel scrolls when enlarged text or a short window
needs more space; wrapped controls and timing text retain separate rows. Display normalization does not change the stored values. Save/reopen
preserves historical reference provenance after later source edits.

## Quality and evidence

Pulse quality uses `lambda_eff = 1 / (1/lambda + 4/T)` before material index and
phase-drift checks. Beam aperture/waist also enter feature resolution. Presets do
not certify arbitrary pulse or beam accuracy. The editor retains the warning that
coarse continuous beam fields fail the unchanged V02-03 5% qualification gate;
finer passing grids do not close that gate. See [engine API](../../WaveSimulator2D/docs/SOURCES_0.2.md),
[V02-03 numerical results](../validation/V02_03_RESULTS.md) and
[V02-04 editor evidence](../validation/V02_04_RESULTS.md).
