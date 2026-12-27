# Quality presets

Domain width and height use the existing physical project units. They are not pixel counts. Grid spacing and Time step / grid spacing are editable under Advanced settings. Manual spacing selects Custom; quality changes preserve geometry.

| Preset | Minimum longer-axis cells | Minimum cells / shortest wavelength | Minimum cells / smallest feature | Maximum predicted phase drift |
| --- | ---: | ---: | ---: | ---: |
| Preview | 512 | 10 | 2 | π |
| Balanced | 1,024 | 12 | 4 | π/2 |
| High Quality | 1,920 | 20 | 6 | π/4 |

The selector meets all these requirements while retaining square cells, exact physical dimensions and wall alignment. Actual resolution and cells per wavelength can be higher. Resource budgets can reject a grid; no silent coarsening occurs. Existing saved Custom grids remain unchanged. Historical physical acceptance reports describe their recorded grids, not measurements of the revised resolution floors.

Compute device, compute mode, border damping and resource budgets also remain in the collapsed Advanced settings section.

## Mask pixels and admission

Mask pixel width/height contribute to the smallest feature; material-mask index
contributes to the shortest material wavelength. Independently of the advisory
presets, nonempty wall masks require `dx <= min(pixel_width,pixel_height)/sqrt(2)`.
Diagonal-only contacts also block Run. Material-mask resolution is a warning.
The mask dialog and Run diagnostics explain the required correction. A finer
solver cannot add image detail. See [MASKS.md](MASKS.md).

Memory summaries include mask inputs/copies, raster tiles and the old prepared
scene. Background replacement additionally reserves the old solver at its actual
grid size. Default budgets remain unchanged; a rejected edit preserves the old
experiment. Reset releases the old solver before another attempt.

## Pulse bandwidth

Stored pulse definitions use the effective upper-band vacuum wavelength
`1/(1/lambda+4/duration)`, divided by the maximum scene index. Quality/phase
estimates therefore account for the compact Hann pulse bandwidth. The engine
rejects durations shorter than two carrier periods. Its minimum 12 effective
cells warning and the existing presets are not source-accuracy certificates:
the [V02-03 evidence](../validation/V02_03_RESULTS.md) retains the coarse beam
field failure. The [source editor](SOURCES.md) uses these bandwidth estimates and includes aperture/waist in feature resolution.

## Extended lenses

Two-surface lenses use the minimum of centre thickness, edge thickness and aperture
as their feature; all are computed by the shared engine specification. Legacy
lenses retain their old centre-thickness feature so historical grids are unchanged.
Thin new lenses warn below four axial thickness cells. This is a resolution hint,
not optical qualification: [A02-04 field and sensitivity gates remain open](../validation/V02_05_RESULTS.md).
