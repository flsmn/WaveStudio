# V02-01 evidence — 19 October 2026

Source pair: **Wave Studio 0.2.0.dev1 / WaveSimulator2D 0.1.0.dev5**.
The numerical engine and its exact dependency pin are unchanged. V02-01
implements the model/file layer from [CONTRACT_0.2.md](../docs/CONTRACT_0.2.md);
[PROJECT_FORMAT_2.md](../docs/PROJECT_FORMAT_2.md) documents its APIs and schema.
Ongoing package status is maintained only in [ROADMAP.md](../docs/ROADMAP.md).

## Delivered behavior

- Explicit four-profile sources with shared immutable continuous/pulse timing,
  amplitude meaning and beam geometry; five two-surface lens templates plus the
  exact legacy mode; transformed wall/material mask objects.
- Immutable bitpacked, content-addressed assets shared by current objects and
  frozen reference scenes. Edits intern identical content; deleted/overpainted
  content is retained while referenced. History counts distinct actual backing
  allocations across undo and redo, with 100-transaction / 64 MiB limits.
- Atomic format-2 save and recovery, bounded v1/v2 reads and in-memory v1 migration.
  Duplicate JSON keys, malformed/oversized assets, unsupported encodings, wrong
  hashes, nonzero padding and incomplete/trailing/bomb streams are rejected.
  All asset dimensions and aggregate limits precede decompression; each stream
  is limited to expected output+1. File/export limit is 32 MiB.
- Frozen old measurements retain their original scene and metadata. New frozen
  scenes reference the common asset table. Independent scenes and CSV/PNG
  metadata embed the assets needed to resolve that scene, with size admission.
- A numerical scene-description boundary preserves ordered materials and all
  new source/lens/mask parameters without Qt/device objects. Compiler guards
  prevent unsupported features from silently becoming old sources/lenses or
  disappearing. The existing editor preserves its active project/run when such
  a file is selected; model APIs already roundtrip it.
- A first manual save of an opened v1 project explains the incompatibility with
  Studio 0.1. Opening/recovery does not rewrite the original file. New internal
  fields remain outside the old generic editor forms until their UI packages.

## Executed checks

**175 tests passed** across both repositories, including 47 new parameterized
format/migration/asset/history/editor cases. Raw [JUnit results](results/v02-01/pytest.xml)
and [workflow results](results/v02-01/workflow-results.json) are retained with
[source/report hashes](results/v02-01/manifest.json).

The three existing packaged v1 examples were independently reconstructed from
their original numerical parameters. After migration, n, material/border gamma,
walls, source indices/weights, frequency, amplitude and phase match **exactly**.
Old biconvex contours continue to use the unchanged old generator. Historical
reference scene/measurement dictionaries roundtrip unchanged through v2; merely
loading a file leaves its bytes intact. The examples remain v1 for continued
migration coverage.

All eight profile/time combinations, five lens templates and shared masks pass
model roundtrips. Tests cover reference-only asset ownership after deleting a
mask, asset interning/replacement at the pixel budget, standalone scene export,
CSV asset resolution, truncated/trailing streams, decompression bombs, bad
padding/hash/Base64/dimensions, duplicate asset keys and overdeep JSON. Atomic
replace failure and size rejection preserve the prior file and remove temporary
files. History's allocation-count/eviction logic uses a small substituted test
budget; this is not a new native maximum-history memory/performance measurement.

The Qt/worker workflow passed with `QT_QPA_PLATFORM=offscreen`: Run/Pause/Resume,
exact Step, reference freeze, signed field/CSV, PNG origin, reset, undo/redo,
format-2 save/reopen and recovery, all three examples and both themes. Additional
editor regressions exercise the one-time v1 save notice and rejection of future
runtime features without changing the current file/project/run identity. Damaged
or not-yet-restorable recovery files survive a clean close instead of being
deleted as though they belonged to the active project.

Reproduction from WaveStudio with the local Python 3.12 environment:

```sh
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest tests ../WaveSimulator2D/tests -q --junitxml=local-results/v02-01/pytest.xml
QT_QPA_PLATFORM=offscreen .venv/bin/python -m wave_studio --check-workflow local-results/v02-01/workflow
```

## Scope of these results

The offscreen workflow verifies programmatic source integration, not native
accessibility, bundle distribution or physical acceptance. This step does not
rasterize masks, decode images, draw brush strokes, execute beam/pulse sources
or tessellate the new lenses. Their model/file roundtrips are deliberately
separate from numerical compilation. V02-02/03/05 supply those implementations;
V02-04 supplies source controls. No existing numerical tolerance was relaxed.
The next scheduled package is V02-02 (mask rasterization, import and painting).
