# Architecture and development boundaries

Wave Studio (`0.2.0.dev6`) is a Qt desktop workbench using the independently versioned WaveSimulator2D engine (`0.2.0.dev3`). [Requirements](REQUIREMENTS.md) define product scope; [ROADMAP.md](ROADMAP.md) is the single list of open work. [CONTRACT.md](CONTRACT.md) defines identities and lifecycle behavior.

## Components

| Location | Responsibility |
| --- | --- |
| `src/wave_studio/domain/` | Immutable project data, history/change classification, quality and resource admission |
| `src/wave_studio/simulation/` | Compile project geometry to engine configuration; worker, mailbox, commands, lifecycle and scoped activity |
| `src/wave_studio/persistence/` | Validated versioned JSON, recovery and atomic PNG/CSV/project operations |
| `src/wave_studio/ui/` | Editor, dialogs, visual controls and plots |
| `src/wave_studio/data/examples/` | Authoritative packaged editable examples, loaded through importlib.resources |
| `src/wave_studio/checks.py` | Real Qt editor/worker workflow check |
| `src/wave_studio/performance.py` | Explicit production-loop performance diagnostic |
| `packaging/` | Build from supplied application/engine wheels, not neighbouring editable sources |
| `scripts/run_app.py` | PyInstaller entry point; required by the build spec |

The numerical stencil, forcing, damping, geometry rasterization and detector integration belong to the engine. Scene editing, run orchestration, project files and exports belong here. Each repository has its own Git history and version.

## Runtime contracts

A physical edit invalidates the current run and requires another manual Run. Detector-only revisions restart only the changed measurement. Display edits do not alter physical state. Run/Pause preserves run identity; Step requires an initialized paused run; Reset releases solver state while retaining held references. See the full [contract](CONTRACT.md).

One worker owns the solver. A separate preparation thread handles image decoding, mask/beam/pulse compilation and project/recovery loading, with one active and one replaceable pending request. Cancelled or stale completions cannot mutate the active project. A candidate becomes one history transaction only after successful validation; a failed or cancelled stroke preserves the paused run. See [mask contracts](MASKS.md). Commands and frame delivery are bounded; the latest-only mailbox discards obsolete display frames without discarding measurement samples. Live large-grid previews are downsampled for transfer/display, while paused frames, solver state and detectors retain numerical detail.

Project resource checks run before raster allocation. Limits are admission rules, not guarantees about hardware capacity. Increasing them does not change the physical grid or numerical method. Presets are advisory; see [QUALITY_PRESETS.md](QUALITY_PRESETS.md).

## Files and distribution

Projects store geometry, settings, detectors and references, not resumable fields. Invalid files must not replace an active project. Saves/exports use temporary siblings and atomic replacement. The [development guide](DEVELOPMENT.md) documents bounds and build commands.

The desktop bundle excludes SciPy, OpenCV and Matplotlib; these are optional engine development/example dependencies. Version 0.1 publishes an experimental arm64 ZIP on GitHub. Minimum-OS acceptance, Developer ID signing, licensing and clean-machine acceptance remain open in the [roadmap](ROADMAP.md).

## Checks and evidence

Fast regressions live in `tests/`; static inputs live in `tests/fixtures/`. Hardware diagnostics are separate from software Qt regressions and from human/native accessibility acceptance. The [validation index](../validation/README.md) defines how to run checks and interpret selected historical evidence. Local output belongs under ignored `local-results/`, not in documentation.

## Source engine boundary

Engine `config.SourceTime`/`Source` and `sources.py` own waveform evaluation,
retarded angular fields, sparse correction strips and scheduled states. The
adapter `compiler.source_spec` preserves model amplitude/time semantics without
Qt. Sources are added before wall enforcement and detector sampling in the same
solver. `ui/source_dialog.py` owns profile/time/unit input; `ui/sources.py` owns
beam handles, scheduled status presentation and pulse/window context. Immutable
`Frame.source_states` comes from the same solver time and identity as the field.
The normal stale-frame gate applies before either display changes.
`simulation/source_timing.py` describes run-owned source schedules and actual
measurement definitions for references/CSV/PNG; these never derive from wall time.
Preparation admission includes the old prepared scene and the worker's scalar
live reservation, including pending Reset, before allocating new source buffers. The [source API](../../WaveSimulator2D/docs/SOURCES_0.2.md)
and [numerical evidence](../validation/V02_03_RESULTS.md) state current limits.

## Shared lens boundary

`wave_sim2d.lenses` owns immutable Lens/LensSurface, analytic validity, stable sag
and bounded common-partition arc contours. Studio re-exports the same surface
class and maps LensObject to Lens. Compiler, dialog preview, overlays and quality
all consume that specification; the engine rasterizer accepts certified lenses
in the existing ordered material stream. The legacy generator remains exported
from geometry and retains exactly its old vertices. `ui/lens_dialog.py` and
`ui/lenses.py` own templates and interactions. New lens compilation joins the
bounded background preparation path. Shape is a template hint; explicit surfaces
are authoritative. [Guide](LENSES.md), [open optical qualification](../validation/V02_05_RESULTS.md).

## Integrated experiments and acceptance

`examples.py` contains catalog names, grouping and observation hints only. The
15 packaged JSON files own all physical definitions; the three v1 inputs remain
unchanged. Menu selection decodes and compiles through the bounded preparation
queue, then installs a clean project without a save path. Stale or failed example
loads preserve the previous experiment.

`integrated_checks.py` exercises the new projects through widgets, simulation,
held references and offline files. `integrated_resources.py` uses native Qt exec
for the separate maximum-mask/history/two-view MPS resource run.
`validation_support.py` records runtime/data identity and independent overlapping
RSS/MPS observations. The standard-library-only `scripts/run_v02_suite.py`
launches each job sequentially in a fresh process, avoiding retained Torch state
in the parent. The acceptance ledger keeps functional results, retained physics,
resource findings and deferred human/package scopes distinct.

Aspect-locked secondary viewport resize can change its visible range without a
new target camera. The link records requested target ranges and uses the primary
camera for those layout changes; explicit range changes still propagate in either
direction. Secondary automatic image ranging is disabled. This prevents repeated
project/dock transitions from feeding their aspect expansion back into the main
view and making small paint features unclickable.
