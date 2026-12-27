# Roadmap and current status

Source pair: **Wave Studio 0.2.0.dev6 / WaveSimulator2D 0.2.0.dev3**. Local test platform: Apple M1, 8 GiB, macOS arm64. Version 0.1 is published as an experimental macOS release. Broader accuracy, accessibility and cross-platform acceptance remain open. Windows/Linux acceptance remains deferred.

This is the single open-work tracker. Product requirements are in [REQUIREMENTS.md](REQUIREMENTS.md), implementation boundaries in [ARCHITECTURE.md](ARCHITECTURE.md), selected evidence in the [validation index](../validation/README.md), and completed changes in [CHANGELOG.md](../CHANGELOG.md). Historical counts and reports describe their recorded versions, not a permanent current test count.

## Version 0.2 — development

The selected scope is free painting/image import, additional beam sources, additional lenses, and pulse operation for every existing and new source. The [0.2 development plan](DEVELOPMENT_PLAN_0.2.md) defines the proposed implementation details, dependencies, milestones, effort ranges and acceptance criteria. V02-00 is complete in its documented feasibility scope. V02-01 implements model/persistence; V02-02 implements masks, painting and image import. V02-03 implements the engine sources/pulses; its coarse-grid field gate remains open. V02-04 integrates all source/time profiles, source status and measurement timing in the editor. V02-05 implements shared lens geometry and editing; A02-04 wave-field gates remain open. V02-06 adds twelve integrated experiments and the A02 acceptance ledger; mandatory accuracy and human/package scopes remain open. Existing release findings below remain open.

| ID | Status | Work | Completion evidence |
| --- | --- | --- | --- |
| V02-00 | Complete | Numerical/API contracts and directional pulse feasibility | [Evidence](../validation/V02_00_RESULTS.md): versioned contracts/policy; 8 CPU cases and refinement pass at 24/36 carrier cells, retained 12-cell failure; bandwidth/resource probe; 128 regressions; remaining estimate 25–40 days before reserve |
| V02-01 | Complete | Project model, embedded mask assets and format 2 | [Evidence](../validation/V02_01_RESULTS.md): all new-model roundtrips; exact v1 prepared-array compatibility; shared reference assets and bounded codec; 175 tests and offscreen Qt/worker workflow; Studio 0.2.0.dev1 |
| V02-02 | Complete | Mask rasterization, painting and PNG/JPEG import | [Evidence](../validation/V02_02_RESULTS.md): 199 tests; programmatic Cocoa paint/import/offline reopen; identical CPU fields, CPU/MPS comparison and bounded maximum decoder probe |
| V02-03 | Implemented; A02-02 field gate open | Engine beam profiles and shared pulse timing | [Evidence](../validation/V02_03_RESULTS.md): all eight engine combinations, additive strips, independent Green/angular references and CPU/MPS; coarse beam fields exceed the unchanged 5% gate, finer fields pass |
| V02-04 | Implemented | Source UI, pulse status and measurement integration | [Evidence](../validation/V02_04_RESULTS.md): all eight editor combinations, run-clock lifecycle, beam handles, actual detector windows, frozen reference/CSV/PNG provenance; V02-03 numerical gate remains open |
| V02-05 | Implemented; A02-04 wave-field gate open | Extended lens family | [Evidence](../validation/V02_05_RESULTS.md): five editor templates, shared contours, exact legacy arrays, native CPU/MPS; independent reference passes, production field/sensitivity gates fail |
| V02-06 | Implemented; acceptance gates open | Integrated examples and acceptance | [Evidence](../validation/V02_06_RESULTS.md): 12 new projects plus 3 unchanged classics, native CPU/MPS workflows, frozen resource policy and A02-01–07 ledger; retained source/lens failures, human/AX and package scopes remain open |
| V02-07 | Candidate packaged; final acceptance open | Version pair and release package | See [candidate evidence](../validation/V02_07_RESULTS.md); final release remains gated by accuracy and independent acceptance |

M4 is **not** reached: implemented V02-06 workflows do not close the failed mandatory A02-02/A02-04 numerical gates or deferred human/package acceptance. V02-07 has a verified local candidate; final release acceptance remains separate.

## Retained release and quality work

| Priority / ID | Open work | Completion evidence |
| --- | --- | --- |
| P1 · MAC-01 | Quantitative source/slit/lens accuracy and quality presets | Independent matched references; spatial/time/domain/window/geometry/peak sensitivity; suitable versioned tolerances and a stated uncertainty/scope |
| P1 · MAC-02 | Context-dependent GUI interruptions | Reproduce and fix remaining production-loop/resource gaps; pass the unchanged interaction budgets with matched power/activity/thermal state |
| P2 · MAC-03 | Native accessibility, keyboard and human usability | Stable scene outline after structural/theme/text edits; actual candidate keyboard/focus checks and human VoiceOver acceptance |
| P2 · MAC-04 | Distribution scope and dependencies | Supported Mac architecture/minimum OS tested on another clean machine; public GitHub ZIP/manual-update model, remaining Developer ID signing decision and complete license/attribution inventory |
| P3 · MAC-05 | Freeze final version pair | Matching source, wheels, bundle, hashes and targeted regression/workflow/physics/resource evidence after the above corrections |
| P3 · MAC-06 | Final delivery and acceptance | Offline launch and core workflow without user Python/network on a clean target; documented installation/update path and remaining limitations |

## Known findings to retain

- Independent point-source subcase passes its defined scope; line-window/border sensitivity and full lens complex-profile refinement remain failed. Historical slit/lens demonstration PASS results do not certify arbitrary presets. See the engine's [quantitative progress](../../WaveSimulator2D/docs/QUANTITATIVE_PROGRESS.md).
- V02-06 selected native-exec resources pass at 1024² plus 16M mask pixels/history/two views (123.187-ms largest gated GUI gap, 784.03-MiB peak RSS); the separate Balanced source run also passes. Phase-end driver observations, tested scenarios and current source scope do not close historical context-dependent gaps, human/AX or package acceptance. See [V02-06](../validation/V02_06_RESULTS.md).
- The rate-display bug was corrected, but the historical 5–8 versus 18–20 FPS difference has no single proven cause. Resource runs retained 500.86-ms (dev8) and 252.316-ms (dev11) interruptions against a 250-ms criterion. See [performance findings](PERFORMANCE_INVESTIGATION.md).
- Native property Undo/Redo retains the scene outline; adding objects still lost the accessibility outline in dev13. Qt 6.8.3 comparison builds crashed. This is not a full accessibility pass. See [accessibility findings](MAC_ACCESSIBILITY_FOLLOWUP.md).
- Selected dev16 historical bundle workflow/build reports exist; distribution and AX checks from dev13 do not automatically qualify the 0.1 release. The default historical `dist/WaveStudio.app` and the local `dist/release-0.1.0/WaveStudio.app` are not equivalent. The first public ZIP is experimental; it does not close the remaining acceptance work. See [distribution status](MAC_DISTRIBUTION.md).

No unsupported platform, arbitrary grid or untested hardware receives an accuracy/performance guarantee from a historical passing report. An automatic updater is not required for an initial manual distribution route.
