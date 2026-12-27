# Project model and format 2 — V02-01 / V02-02

Studio 0.2.0.dev6 saves format 2 and reads both formats 1 and 2. It pins
`wave-simulator-2d==0.2.0.dev3`. V02-01 introduced the model/persistence boundary;
V02-02 executes masks without changing the solver stencil. The definitive semantics are in
[CONTRACT_0.2.md](CONTRACT_0.2.md).

## Immutable model

- `SourceObject.profile` explicitly names point, line, uniform or gaussian.
  `SourceTime` stores continuous/pulse, nonnegative start and positive duration.
  Pulse duration must cover at least two carrier periods. Gaussian w0 must be
  at least two wavelengths. Angle/aperture/waist parameters persist, and the
  derived amplitude meaning is serialized and checked. Legacy constructors
  still infer point/line when profile is omitted; stored v2 files require it.
- `RasterMaskObject` contains a content hash and physical transform/mode, never
  image/tensor data. `MaskAsset` owns immutable packed bytes, dimensions and a
  SHA-256 digest. Arrays returned for processing are independent and read-only.
- `LensObject` retains the exact legacy biconvex mode. `LensObject.general(shape)`
  creates one of five two-surface templates with immutable `LensSurface` values,
  positive thickness, explicit planes and signed spherical radii. Primitive
  validation rejects invalid radii, intersecting surfaces and nonpositive edge
  thickness. The shared engine surface class, bounded contour and editor preview are implemented in [LENSES.md](LENSES.md).

Example (model and file roundtrip, no original image required):

```python
from wave_studio.domain.assets import MaskAsset, replace_mask_asset
from wave_studio.domain.project import Project, RasterMaskObject
from wave_studio.persistence.projects import encode, decode

asset = MaskAsset.from_array([[1, 0, 0], [0, 1, 1]])
mask = RasterMaskObject(asset_hash=asset.digest, width=6, height=4)
project = Project(objects=(mask,), assets=(asset,))
assert decode(encode(project)) == project
```

`replace_mask_asset` reuses an existing asset for identical content and retains
old content needed by frozen references. It drops unreachable old content before
checking the aggregate pixel limit, so replacing a full-budget asset is possible.
`prune_assets` explicitly removes only assets unused by both current objects and
references. History shares immutable objects, retains at most 100 transactions
and 64 MiB of distinct packed backing allocations across undo/redo together.
Undoing a scene merges assets required by references held after that history
entry. If the resulting project would exceed its limit, the edit is rejected.

## JSON layout and admission

The envelope is `{ "format": "wave-studio", "version": 2, "project": {...} }`.
The project contains tagged objects, settings, display/detectors/references and
one `assets` object keyed by hash. Each asset entry has `width`, `height`,
`encoding="bitpack-zlib-base64-v1"` and `payload`. A repeated mask or frozen
reference does not repeat the asset payload. Asset hashes cover the ASCII
header `wave-mask-v1\n{width}\n{height}\n` plus row-major MSB-first packed bits.
Padding bits are zero. Row zero is the top image row, independent of solver y-up.

Admission is 32 MiB for project/recovery/exports, 2048 cells per mask axis,
16,000,000 aggregate mask pixels including reference assets, and 256 unique
assets. Existing 256 objects / 16 detectors / 2048 detector samples / four
references remain. JSON depth≤40, arrays/maps≤20,000 items, strings≤4 Mi
characters. Duplicate JSON keys, invalid dimensions/types, unknown encodings,
noncanonical Base64, wrong hashes, nonzero padding, incomplete/trailing zlib
streams and oversized output fail with `ValueError`.

All asset dimensions/counts/aggregate pixels are checked **before any asset is
decompressed**. Compressed input is bounded to `2*expected_packed_bytes+1024`
before Base64 allocation. The decompressor may produce at most the expected
length+1 and must end at exactly the expected length with no remaining data.
JSON output is generated incrementally with a cumulative UTF-8 byte budget.
Save first validates/encodes, then writes a sibling temporary file, fsyncs and
atomically replaces. Failures retain the old file and remove the temporary file.

## Migration and frozen references

Opening a v1 file changes memory only. It infers point/line from `end`, assigns
Continuous/start=0 and preserves forcing strength, wavelength and phase. Lenses
get `legacy_biconvex_v1` without changing the old contour generator, subdivision
or zero edge thickness. Numerical defaults for older settings remain intact.
Frozen reference scenes and measurement metadata are kept verbatim, including
their historical engine version and absence of pulse/beam provenance.

`Project.loaded_format` is nonpersistent, excluded from equality and used for
the one-time first-save notice in the editor. Saving a loaded v1 file writes v2;
Studio 0.1 cannot open it. Save as can retain a separate original copy. Automatic
recovery also writes v2, while leaving the manually opened file untouched.
Unreadable or not-yet-restorable recovery files are preserved on clean close.
The three packaged examples stay in v1 as ongoing real migration coverage.

New frozen scenes carry `format="wave-studio-scene", version=2` and reference
the project asset table. `physical_data` produces these references; `scene_data`
produces an independent scene with required assets embedded. `scene_from_data`
validates that standalone scene. CSV and PNG use the same resolver to embed only
the assets needed by their selected scene, including a deleted historical mask.
A missing asset fails export; dangling hashes are never emitted. Old reference
metadata is not relabelled as a new measurement. No live wave field is stored.

## Compiler boundary and runtime validation

`simulation/specifications.py::describe_project` produces a validated ordered
numeric description: grid, vector materials/walls, source profile/time/amplitude
semantics, mask dimensions/packed data/transforms and legacy/two-surface lenses.
Repeated masks share the same bytes; no Qt classes or device tensors cross this
boundary. These Studio-owned adapter records define what later engine adapters
must transfer; the engine itself does not import Studio.

`load`/`decode` validate and roundtrip **all** new models. Executable scenes
also undergo complete compile checks on load. `compile_project` executes masks
and every source/time profile plus both lens geometry versions. No fallback to old geometry is inferred. The
editor asynchronously prepares advanced source candidates and files before
replacing the current scene. `compiler.source_spec` transfers profile, geometry,
amplitude units and time definition without Qt. [Mask controls](MASKS.md) and
[source controls](SOURCES.md) and [lens controls](LENSES.md) are implemented.

New reference/CSV metadata includes full source timing/support bounds and actual
activation-relative mean-u² definitions. PNG includes detector specifications and
actual window definitions too. Historical references retain their original fields;
they are not retroactively assigned pulse provenance.

[Regression and workflow evidence](../validation/V02_01_RESULTS.md) records the
checked scope. A successful file roundtrip does not imply new physical/UI
features are ready for acceptance.
