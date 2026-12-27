# V02-04 source editor — 20 October 2026

Source pair: **Wave Studio 0.2.0.dev4 / WaveSimulator2D 0.2.0.dev2**.
The editor integration is implemented. The engine's ten runtime modules match
the V02-03 final-runtime hashes; no numerical method or qualification tolerance
was changed. **The V02-03 coarse continuous beam field gate remains open.**

## Implemented behavior

- Dedicated source dialog for point/line/uniform/Gaussian × Continuous/Pulse.
  Phase/direction use degrees; physical pulse duration and the carrier-period
  helper stay consistent. Spatial-profile changes preserve time. Changes between
  integrated forcing, forcing/length and incident field require amplitude
  re-entry or explicit acknowledgement; accessible amplitude names follow units.
- Numeric and direct beam centre/direction/width editing. Uniform handles show
  the aperture, Gaussian handles the 1/e field waist, with a separate dashed ±4w0
  injection extent. Valid drags commit once; invalid support/timing leaves the
  paused field, project identity, scene and history intact.
- Worker-owned immutable source states share frame identity/time with field and
  profiles. Stale generations cannot roll back states. Waiting/Emitting/Finished
  includes late angular support; Pause/Step/Resume does not retrigger; Reset and
  a fresh Run start at zero. Finished excitation leaves propagating fields alive.
- Actual detector activation/window bounds and pulse offsets in Measurements.
  The value is explicitly finite-window mean u², not pulse energy/transmission.
  Revisions restart only changed detectors. Removed/revised detector frames cannot
  restore obsolete profiles or export windows. Held references remain frozen.
- Source/time/amplitude/Hann/support/Gaussian-model provenance and explicit
  activation/window/sample/quadrature definitions in reference/CSV metadata;
  PNG additionally stores source schedules, detector definitions and actual
  windows, with application/engine versions. Offline project reopen retains them.
- Bandwidth-aware wavelength `1/(1/lambda+4/T)` and aperture/waist feature checks.
  Advanced source preparation uses one active plus one replaceable pending task,
  rejects cancelled/stale candidates and counts retained CPU geometry, actual
  live solver/source reservation (including pending Reset) and new workspaces.
  Budget-only reductions below prepared-source requirements are rejected.
  Default 512 MiB / 4096-axis limits and the 128-MiB source ceiling are unchanged.

## Regression and programmatic native checks

The [JUnit report](results/v02-04/pytest.xml) records **273 passing Studio/engine
regressions**, including 21 source-editor cases. Tests cover all dialog/profile
roundtrips, amplitude acknowledgement, invalid pulses/waists, beam transactions,
paused-run preservation, off-GUI preparation/cancel/stale completion, old/live
resource admission, full Gaussian status delays, actual detector reactivation,
stale/deleted measurements, reference/CSV/PNG provenance and minimum-window layout.
Former future-source fixtures now exercise the still-deferred two-surface lens
guard; format-2 tests now compile the eight source combinations.

The [native workflow report](results/v02-04/source-workflow-results.json) records
**16 passing cases: eight combinations on CPU and eight on MPS**, on Apple M1 /
8 GiB / macOS 27.0.1 arm64, Qt Cocoa. Every case uses the actual source dialog,
editor and worker, then checks t=0 Waiting, Step, Emitting, Pause/Resume, finite
window completion, pulse Finished/continuous Emitting, nonzero surviving field,
frozen reference/CSV/PNG, save/reopen, fresh Run and Reset. Uniform/Gaussian pulse
cases additionally use actual viewport translation and endpoint rotation/resize.
A changed Gaussian detector activates at the acknowledged worker time without
resetting source timing or the held reference. Screenshots support the dialog,
finished field and 980×660 layout at 100%/150%; wrapped measurement controls and
timing text do not overlap, and the short panel scrolls to the plot.

The runner also compares matched two-source fields after 160 steps, checking a
π/2 relative phase by linear superposition for all eight combinations. Maximum
relative L2 error is **1.245e-6** (gate 1e-4). Maximum CPU/MPS relative L2 error is
**3.253e-6** (gate 1e-3). These are adapter/backend consistency checks on a 128²
Custom grid (dx=.25, dt=.125, lambda=1), **not independent accuracy qualification**.
Final runtime source hashes match the report and stayed unchanged during the run.

The [existing editor workflow](results/v02-04/existing-workflow-results.json) also
passes offscreen: existing examples, field/intensity profiles, references,
revisions, history, file/recovery roundtrips and exports. An initial source
workflow also passed all eight CPU cases offscreen; the selected native report
is the final runtime evidence. Visual inspection found a 150% measurement-bar
collision in an earlier native pass; wrapping height reservation and a scrolling
measurement container corrected it before the selected run. Source-dialog hints likewise reserve their full wrapped height inside the scroll area.

## Reproduction and retained scope

```sh
QT_QPA_PLATFORM=offscreen MPLCONFIGDIR="$PWD/local-results/v02-04/mpl-cache" \
  .venv/bin/python -m pytest tests ../WaveSimulator2D/tests -q --junitxml=local-results/v02-04/pytest.xml
.venv/bin/python -m wave_studio --check-source-workflow local-results/v02-04/native
QT_QPA_PLATFORM=offscreen .venv/bin/python -m wave_studio --check-workflow local-results/v02-04/existing-workflow
```

A writable cached Matplotlib font list was reused for the optional legacy engine
visualizer subprocess; its unchanged 60-second test timeout was not relaxed.
The [manifest](results/v02-04/manifest.json) records selected artifacts, SHA-256,
source/test identities and commands. Full local screenshots/CSV/projects remain
under ignored `local-results/v02-04/`; selected self-contained artifacts accompany
this report. Historical V02-03 reports and hashes remain unchanged.

This completes functional source-editor integration. It does not close the
[V02-03 5% coarse field failure](V02_03_RESULTS.md), arbitrary-grid pulse accuracy,
maximum-resource GUI latency, human/VoiceOver acceptance, clean-machine or bundle
release gates. Native widget checks are programmatic. The remaining lens work is
V02-05; integrated physics/resource/accessibility acceptance and packaging remain
V02-06/07. See [source guide](../docs/SOURCES.md) and [roadmap](../docs/ROADMAP.md).
