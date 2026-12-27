# Mask editing and raster contract — V02-02

Implemented by Studio 0.2.0.dev2 / engine 0.2.0.dev1. Masks use the existing
solver and format-2 embedded assets. [Results](../validation/V02_02_RESULTS.md)
record the tested scope; [CONTRACT_0.2.md](CONTRACT_0.2.md) fixes the wider contract.

## Drawing and importing

1. Pause an active run. Choose **Drawing layer…** in the scene panel. Define
   centre, physical width/height, rotation, pixel columns/rows and Wall or
   Material mode. Material also specifies refractive index and damping rate.
   The dialog shows physical pixel size and the wall grid requirement before creation.
2. Select the layer and **Paint** or **Erase**. Diameter is in project reference
   lengths. Drag in the canvas; interpolation fills a round capsule between
   events. Release commits one history entry. Escape cancels the entire draft.
   Undo/Redo restores complete immutable assets, including erased pixels.
3. Choose **Select** to move a mask with its centre handle. **Edit** opens exact
   dimensions, position, rotation and material settings. Physical aspect ratio
   is locked by default and can be unlocked. Existing pixel dimensions stay fixed.
4. **Import image…** accepts PNG/JPEG. Orientation is applied before conversion.
   Select grey threshold, inversion and alpha cutoff; fully transparent pixels
   always stay empty. Check the binary preview, physical dimensions and mode.
   Resizing requires the explicit checkbox. **Set pixels to fit the current grid**
   proposes dimensions compatible with the conservative wall check; confirm
   resizing explicitly. You can paint/erase the imported layer afterward.
5. Save the project. Only the confirmed canonical binary pixels are needed;
   moving or deleting the original image does not affect reopening or Run.

Painting is unavailable during Run or pending preparation. A candidate is
compiled in the background before it replaces the project. Source overlap or
other invalid geometry rejects the whole transaction and preserves the old
project, paused field, run identity and history. **Cancel preparation**, Escape,
Reset, project replacement and shutdown invalidate obsolete results. Successful
physical edits invalidate the old run; start the changed experiment manually.

## Coordinates and ordered coefficients

The canonical array is `[row,column]`, with row zero at the image top. Object
centre is `(x,y)` in project lengths; angle is counterclockwise in radians in
the model (degrees in the dialog). World coordinates point right/up. The full
rotated rectangle must lie inside the domain.

For each solver cell centre, inverse-rotate its offset to local `(a,b)`. Include
`-width/2 <= a < width/2` and `-height/2 < b <= height/2`, then select
`column=floor((a/width+.5)*columns)` and
`row=floor((.5-b/height)*rows)`. Top/left edges are included, bottom/right excluded.
Sampling uses the canonical nearest pixel, without interpolation or antialiasing.
Changing the grid never resamples the stored asset. Engine temporaries operate
inside the bounding box in tiles of at most 64 rows.

Later occupied material pixels replace both index and damping in the same order
as vector materials/lenses. Empty pixels leave previous material untouched.
All opaque walls are unioned independently of material order; both field time
levels are zero there. Existing source interpolation support must avoid walls.
The engine remains independent of Qt, Studio and image decoders.

## Resolution and display

A nonempty wall mask requires
`dx <= min(physical_width/columns, physical_height/rows) / sqrt(2)`.
This conservative per-pixel condition covers translation/rotation and possible
one-pixel wall segments or openings. A violation blocks Run with the object,
pixel size, actual spacing and required spacing. An alternating 2×2 pattern
creates diagonal-only wall/free-space contact: connect walls along an edge or
paint a positive-width opening. Refining the solver cannot repair that contact.
Diagonal-only contacts in the unioned raster wall grid also block Run.
Unresolved material pixels give a warning rather than a Run block.

These guards do not certify optical accuracy. Use convergence checks for oblique
interfaces, diffraction and narrow details. Refining the solver adds no detail
to a coarse source image. Quality presets include mask pixel size and material
index; current resource limits still apply.

The canvas bounds mask previews to 512 pixels per axis for the selected layer
and 128 for others. Large previews are explicitly labelled as reduced. Painting
and physics always operate on the canonical asset; the import binary preview
shows the actual threshold result at a bounded display size.

## Bounds and ownership

- Input file: at most 16 MiB; decoded source axes at most 4096 pixels. Larger
  files/axes are rejected. Explicit resizing can reduce an admitted source to
  at most 2048 pixels per canonical axis; no implicit resize or upscaling.
- Decoder/conversion reservation: 128 MiB, accounting for input/QBuffer,
  source depth, target conversion, cached planes and result/preview headroom.
  Qt's process-wide image allocation limit is also 128 MiB. Some deep images
  below the axis bound can still exceed the reservation and are rejected.
- Project assets: 16,000,000 aggregate pixels including frozen references,
  256 distinct assets, 32 MiB project/recovery/export file bound. History:
  100 transactions and 64 MiB distinct retained mask content across undo/redo.
- One active preparation job and one replaceable pending job. Cancellation
  suppresses delivery; a native decoder already running can finish first.
  GUI callbacks check generation, project object and lifecycle identity.
  Open/recovery reads and preparation also run here; invalid files cannot
  replace an active experiment. Recovery cleanup verifies the owned fingerprint.
- Mask-aware numerical admission reserves old prepared geometry, new rasters,
  immutable inputs/copies and tile temporaries. Replacement also reserves the
  actual old live solver/scene, including different old grid dimensions.
  Default limits stay 512 MiB / 4096 cells per axis. Reset can release an old
  solver before retrying. These estimates exclude runtime/backend overhead.

Closing the import dialog releases source bytes, planes and previews. Stored
assets use immutable packed bytes and content hashes shared by history and
references. No image path or mutable Qt image enters the project model.
