# Development and native builds

Use Python 3.12. Current application `0.2.0rc1` pins engine `0.2.0.dev3` with raster masks, all continuous/pulse sources and the shared lens family. The distributions are independently versioned. Development uses editable installations from the two neighbouring repositories. Runtime packages use wheels, without a neighbour dependency.

Tested local dependency versions: Torch 2.5.1, NumPy 2.3.4, PySide6 6.12.0, PyQtGraph 0.14.0, PyInstaller 6.22.3, hooks 2026.8, pytest 9.1.1. They were installed in the local `.venv`; its base is the already installed Python 3.12.12 runtime. A fresh isolated wheel environment independently validated the engine's CPU path. New build environments should install PyPI dependencies directly rather than inherit Conda site packages.

Build wheels first:

```sh
python -m build --wheel --no-isolation ../WaveSimulator2D
python -m build --wheel --no-isolation .
python packaging/build_native.py --engine-wheel ../WaveSimulator2D/dist/wave_simulator_2d-0.2.0.dev3-py3-none-any.whl --studio-wheel dist/wave_studio-0.2.0rc1-py3-none-any.whl --distpath dist/v02-07-rc1
```

For a new macOS development build, copy the available dependency notices and re-sign after adding resources:

```sh
python packaging/collect_notices.py dist/v02-07-rc1/WaveStudio.app
codesign --force --deep --sign - dist/v02-07-rc1/WaveStudio.app
codesign --verify --deep --strict dist/v02-07-rc1/WaveStudio.app
```

The notice inventory records missing documents as well as copied files; it is not a completed license audit.

Run this on each native platform. PyInstaller bundles the runtime and numeric engine. The script stages only the supplied wheels into generated `build/wheel-runtime/`, then invokes the spec. Example JSON files are explicitly collected. SciPy (validation only), OpenCV, Matplotlib, TorchVision, TorchAudio and Qt WebEngine are excluded because the application does not use them. The current macOS bundle is ad-hoc signed for local development; Developer ID signing/notarization remains open; public ZIP distribution uses GitHub Releases and manual updates. Windows/Linux native build/start checks remain deferred by the user. macOS was tested on arm64/macOS 27.0.1; minimum OS support has not been independently verified.

A native bundle can run the same integration check without installed Python or either source folder:

```sh
dist/v02-07-rc1/WaveStudio.app/Contents/MacOS/WaveStudio --check-workflow /tmp/wave-studio-native-check
```

The engine core tests stay in the engine repository; project, lifecycle, worker and file tests stay in Studio. `wave_studio.checks` exercises real Qt widgets and the actual worker with programmatic actions; it is not a claim of exhaustive human keyboard/accessibility acceptance. Full numerical T01–T04 is run only after relevant numerical changes. The reference tolerances were frozen before measurement; the retained initial report records the failed narrow border configuration.

## Data and bounds

Project format: JSON envelope `format=wave-studio`, integer `version=2` (read versions 1 and 2; migrate v1 only in memory), project data. Stable IDs and tagged object types; no device tensors or live fields. The loader validates all content before activation. Save and CSV export write a temporary sibling file, flush/fsync, then replace atomically. Maximum project/recovery/scene-export file: 32 MiB; 256 physical objects; 16 detectors; 2048 spatial samples per detector; four held references; 100 undo entries and 64 MiB of distinct retained mask bytes. Hash-keyed, packed/zlib/Base64 mask assets are shared with frozen references; 2048² pixels per asset, 16,000,000 pixels and 256 assets in total. [PROJECT_FORMAT_2.md](PROJECT_FORMAT_2.md) specifies bounded decompression, migration, provenance and the compiler boundary. Recovery: one file, 30-second interval, under Qt's application-data directory; `WAVESTUDIO_RECOVERY_DIR` overrides its directory for isolated checks.

CSV begins with comment lines (including full JSON measurement/origin metadata), followed by distance, x, y and unnormalized mean field-square columns. PNG metadata key is `wave-studio-metadata`. Reference metadata freezes scene content, run/generation, actual backend/dtype, engine version, grid/dt, time/step count, detector path, window, sample count and temporal sampling. Display normalization never changes stored values.

Resource admission is project-configurable: `settings.buffer_limit_mib` defaults to 512; `settings.max_axis_cells` defaults to 4096. Both persist in version-2 JSON; version-1 files retain backward-compatible defaults. Integer editor/import ranges are 1–65536 MiB and 8–65536 cells/axis; these ranges do not certify hardware capacity. Admission happens in `Project.validate` before raster allocation, for presets and Custom alike. The engine receives the explicit axis budget in `Grid` and `WaveSimulator2D`; its default remains 4096. Budget metadata is excluded from physical change classification. Grid spacing remains square, with exact multiples of spacing for domain dimensions. The conservative estimate includes solver/work buffers, live intensity and CPU frames; it does not pretend to predict every backend allocator overhead. CPU has one Torch compute thread. Worker blocks contain up to four CPU steps, one MPS step, and one step on million-cell quality grids. Economical pacing scales with block size to retain the 240-step/s cap, commands are bounded at 32, there is one latest-only frame mailbox. Paused workers wait on a condition and perform no numerical steps. Input changes and identity rules are in `CONTRACT.md`.

Balanced follow-up: `scripts/check_balanced_resources.py` exercises actual MPS editor/worker interaction under `validation/plans/BALANCED_MAC_PLAN.md`. It records RSS, separate overlapping MPS allocations, GUI heartbeat, rates, repeated Pause/Resume, exact Step, Reset/release and active shutdown. The original dev3 physical/512² reports remain historical evidence; higher admission limits alone do not certify optical quality.

Large live field/intensity frames are bilinearly resampled on the worker device to at most 1024 cells per axis before the CPU transfer. Paused/Step frames remain full resolution and read-only; `Frame.preview` and PNG metadata expose the distinction. ImageItem display downsampling remains independent of numerical sampling. Changes in frame shape restore the full physical image rectangle. Reset/shutdown release unused MPS cache. These changes address the retained initial Balanced GUI-gap failures; thresholds in BALANCED_MAC_PLAN.md remain unchanged.

## Comparing source and native performance

Use the same diagnostic in both environments, without other benchmarks/builds running:

```sh
.venv/bin/python -m wave_studio --check-performance /tmp/wave-source --performance-case two_views_performance --performance-warmup 15 --performance-seconds 30 --accessibility-for-check
dist/v02-07-rc1/WaveStudio.app/Contents/MacOS/WaveStudio --check-performance /tmp/wave-native --performance-case two_views_performance --performance-warmup 15 --performance-seconds 30 --accessibility-for-check
```

The check uses the production Qt event loop and 33-ms frame poll, with no fast helper timers. It fixes the lens Balanced raster, display size and compute mode; reports distinguish frame delivery, ImageItem conversion and solver steps. Record application state, accessibility, Low Power Mode and thermal state before comparing. `--event-loop pump` reproduces the older processEvents method; `--without-run-activity` disables both macOS scheduling hints for an A/B probe in the same binary. These flags only affect the diagnostic. A completed report is not a guarantee of 20 FPS. See `PERFORMANCE_INVESTIGATION.md` for retained data and limits.

On macOS, requested computation holds a user-initiated NSProcessInfo activity allowing idle system sleep and selects High QThread service level when available. Pause, Reset, failure and shutdown release the activity and restore Auto. No global power setting is changed. Other platforms use the existing worker behavior. The FPS meter excludes initialization, paused intervals and duplicate step snapshots; after Run/Resume it waits for a full advancing measurement interval.

Checks and selected historical evidence are indexed in [validation/README.md](../validation/README.md). Local runner output goes to ignored `local-results/`. Packaged examples under `src/wave_studio/data/examples/` are authoritative; use `python -m wave_studio --check-workflow local-results/workflow` instead of the removed wrapper script.

The development recipe targets `dist/v02-07-rc1/WaveStudio.app`; the candidate evidence is recorded separately in V02-07. Published 0.1 remains under `dist/release-0.1.0/WaveStudio.app`; the default `dist/WaveStudio.app` preserves historical dev8. Use the exact built path for native workflow checks. Do not overwrite published wheel versions when runtime sources change. Quantitative checks require the engine `validation` extra; SciPy is excluded from the desktop bundle. New criteria and retained failures: [QUANTITATIVE_PROGRESS.md](../../WaveSimulator2D/docs/QUANTITATIVE_PROGRESS.md).

## Mask implementation and checks

`domain/painting.py` owns the round physical brush draft; `persistence/image_import.py`
handles bounded Qt decoding/thresholds; `ui/mask_dialogs.py` and `ui/masks.py` own
interaction. `simulation/preparation.py` provides one active/latest pending job,
separate from the sole solver worker. Engine `masks.py` samples inverse-transformed
cell centres. [MASKS.md](MASKS.md) documents exact bounds and ownership.

```sh
python -m pytest tests ../WaveSimulator2D/tests -q --junitxml=local-results/v02-02/pytest.xml
python -m wave_studio --check-mask-workflow local-results/v02-02/native
python scripts/check_mask_resources.py --output-dir local-results/v02-02/resources
```

Run the mask workflow without `QT_QPA_PLATFORM=offscreen` for Cocoa widgets and
MPS comparison. It paints/erases a two-slit layer through actual viewport events,
checks history/cancellation, imports identical pixels, removes the image and
reopens/runs the saved project. Programmatic native input does not replace human
or accessibility acceptance. The resource script uses the frozen
`validation/plans/v02-mask-resource-v1.json`; it is a separate decoder probe,
not maximum concurrent solver/history or GUI-latency certification.

## Engine sources and pulse qualification

The Qt-free `compiler.source_spec` transfers all profile/geometry/time/amplitude
fields to the engine. The dedicated editor preserves every profile/time definition and requires explicit acknowledgement when amplitude units change. The
engine API and constraints are in [SOURCES_0.2.md](../../WaveSimulator2D/docs/SOURCES_0.2.md).
Pulse preflight uses `1/(1/lambda+4/duration)`; the engine validates the complete
strip and admits new workspaces before allocation. Studio passes only its remaining
numerical buffer budget (with a 128-MiB source ceiling).

From the engine checkout, using the application environment:

```sh
../WaveStudio/.venv/bin/python validation/source_qualification.py --profile uniform --output local-results/v02-03/uniform.json
../WaveStudio/.venv/bin/python validation/source_qualification.py --profile gaussian --output local-results/v02-03/gaussian.json
../WaveStudio/.venv/bin/python validation/source_matrix.py --group local --output local-results/v02-03/pulses-local.json
../WaveStudio/.venv/bin/python validation/source_matrix.py --group uniform --output local-results/v02-03/pulses-uniform.json
../WaveStudio/.venv/bin/python validation/source_matrix.py --group gaussian --output local-results/v02-03/pulses-gaussian.json
../WaveStudio/.venv/bin/python validation/source_backend.py local-results/v02-03/backend.json
```

The field runners intentionally return nonzero on the retained coarse-grid
qualification failures. MPS needs the native host. These engine controls compare
fixed simulation times/chunked steps and reset; native source controls/status
presentation are checked by the V02-04 editor runner below. They do not qualify a desktop bundle or GUI latency.
See [V02-03 results](../validation/V02_03_RESULTS.md) for policies, provenance and
allocation-hardening equivalence. A writable `MPLCONFIGDIR` is useful for the
optional legacy visualizer regression; it avoids rebuilding a temporary font
cache for every subprocess.

## Source editor workflow

```sh
QT_QPA_PLATFORM=offscreen python -m wave_studio --check-source-workflow local-results/source-offscreen
python -m wave_studio --check-source-workflow local-results/source-native
```

The source runner operates all four profiles in both time modes through real
source dialogs and the editor worker on CPU and, when available, MPS. It checks
native viewport beam transforms, Waiting/Emitting/Finished, Pause/Step/Resume,
Reset/fresh Run, offline save/reopen, held reference/CSV/PNG provenance and actual
detector reactivation. Matched two-source phase/superposition and CPU/MPS checks
are separate from independent physics qualification. JSON records exact versions,
source hashes and scope; screenshots are supporting layout evidence, not human or
VoiceOver acceptance. [Source guide](SOURCES.md), [V02-04 results](../validation/V02_04_RESULTS.md).

## Lens workflow and optical qualification

```sh
python -m wave_studio --check-lens-workflow local-results/lens-native
# From the engine checkout; a nonzero optical gate result is retained evidence:
../WaveStudio/.venv/bin/python validation/lens_qualification.py --output local-results/v02-05/lenses.json
```

The widget runner checks all five templates, real aperture drags, duplicate/history,
legacy no-op edits, paused rejection, reference/CSV/PNG, offline reopen and CPU/MPS.
The separate frozen A02-04 runner calibrates/refines the independent Helmholtz
reference, then checks positive/negative lens fields and dx/dt/domain/window
sensitivity. [V02-05 evidence](../validation/V02_05_RESULTS.md) retains failures
and source identities, including the thin-meniscus contour equivalence bridge.
SciPy remains validation-only and excluded from the application bundle.

## Integrated V02-06 acceptance

```sh
QT_QPA_PLATFORM=offscreen python -m pytest tests ../WaveSimulator2D/tests -q --junitxml=local-results/v02-06/pytest.xml
python scripts/run_v02_suite.py --output-dir local-results/v02-06/native-suite
python scripts/check_mask_resources.py --output-dir local-results/v02-06/decoder
python scripts/check_v02_acceptance.py --suite-dir local-results/v02-06/native-suite --junit local-results/v02-06/pytest.xml --decoder local-results/v02-06/decoder/mask-resource-results.json --output local-results/v02-06/acceptance.json
```

Use a new suite output directory; the runner refuses to overwrite one. `--only`
selects named jobs for diagnostics. The six jobs exercise the new catalog,
mask/source/lens workflows, integrated resources and the inherited Balanced
3780 × 2268 scene. They run sequentially in fresh processes with a standard-library
parent. Logs and nonzero gate results are retained; later jobs still run.
No other benchmark/build/test should run during resource measurement.

The new integrated resource runner uses native Qt exec and the production
33-ms frame poll. Frozen policy [v02-integrated-v1.json](../validation/plans/v02-integrated-v1.json)
retains the 250-ms GUI/pause budget, separate 2-GiB RSS/driver limits and 2-s
release/shutdown limits. Initial startup and fixture generation are explicitly
separate. It exercises 4096² PNG decoding while a paused solver remains live,
2048² canonical import/offline reopen, 16M material pixels, 140 Paint/Erase
controller transactions (including real viewport strokes), 100 retained edits,
source edits in Run/Pause, two views, bounded preparation and cancellation. A
separate real History-kernel case checks 64-MiB eviction; it is not a UI bulk-paint
feature. The standalone decoder retains its independent 384-MiB RSS gate.

Functional widget runners use processEvents and do not measure GUI latency.
The inherited Balanced runner also uses its historical event pump; its scope
is labeled separately from the new native-exec measurement. RSS peaks and
current/driver MPS allocations overlap on unified memory and must not be added.
A passing selected run does not close context-dependent historical interruptions,
human VoiceOver, all simultaneous maxima or clean-machine/bundle acceptance.
The ledger returns 1 while mandatory accuracy or deferred release gates remain
open, even when all current functional checks pass. Retained independent physics
is checked by hashes and identified as reused, never presented as a fresh run.
Actual pinned-wheel/bundle checks remain V02-07. See [results](../validation/V02_06_RESULTS.md).
