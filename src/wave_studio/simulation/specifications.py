"""Validated numerical boundary for V02-02/03/05, independent of Qt/device state.

These descriptions are deliberately separate from PreparedScene. The engine
supports masks, all sources and shared lens geometry.
"""
from dataclasses import dataclass
from wave_sim2d.config import Grid,Material,Wall,Source
from wave_studio.domain.project import SourceObject,MaterialObject,WallObject,LensObject,RasterMaskObject
from wave_studio.domain.profiles import SourceTime,LensSurface
from wave_studio.domain.assets import asset_table


@dataclass(frozen=True)
class SourceSpecification:
    profile: str
    start: tuple
    end: tuple | None
    wavelength: float
    amplitude: float
    amplitude_semantics: str
    phase: float
    time: SourceTime
    angle: float
    aperture: float
    waist_radius: float


@dataclass(frozen=True)
class MaskSpecification:
    pixel_width: int
    pixel_height: int
    packed: bytes
    center: tuple
    width: float
    height: float
    angle: float
    mode: str
    refractive_index: float
    damping_rate: float


@dataclass(frozen=True)
class LensSpecification:
    center: tuple
    angle: float
    aperture: float
    geometry_version: str
    legacy_radius: float | None
    thickness: float | None
    front: LensSurface | None
    back: LensSurface | None
    refractive_index: float
    damping_rate: float


@dataclass(frozen=True)
class SceneSpecification:
    grid: Grid
    # Keep vector and mask materials in one ordered stream.
    objects: tuple[Material | Wall | SourceSpecification | MaskSpecification | LensSpecification,...]


def describe_project(project):
    project.validate()
    s=project.settings
    grid=Grid(round(s.width/s.dx),round(s.height/s.dx),s.dx,s.dx*s.courant,s.border_width,s.border_rate,s.max_axis_cells)
    assets=asset_table(project.assets)
    objects=[]
    for o in project.objects:
        if isinstance(o,SourceObject):
            objects.append(SourceSpecification(o.profile,o.start,o.end,o.wavelength,o.amplitude,
                           o.amplitude_semantics,o.phase,o.time,o.angle,o.aperture,o.waist_radius))
        elif isinstance(o,RasterMaskObject):
            asset=assets[o.asset_hash]
            objects.append(MaskSpecification(asset.width,asset.height,asset.packed,(o.x,o.y),o.width,o.height,
                           o.angle,o.mode,o.refractive_index,o.damping_rate))
        elif isinstance(o,LensObject):
            objects.append(LensSpecification((o.x,o.y),o.angle,o.aperture,o.geometry_version,o.radius,
                           o.thickness,o.front,o.back,o.refractive_index,o.damping_rate))
        elif isinstance(o,MaterialObject):objects.append(Material(o.vertices,o.refractive_index,o.damping_rate))
        elif isinstance(o,WallObject):objects.append(Wall(o.x,o.y,o.width,o.height))
    # Detectors are passive, but malformed detector files must fail on load too.
    from .compiler import detector_spec
    for d in project.detectors:detector_spec(d,0).validate(grid)
    return SceneSpecification(grid,tuple(objects))


def runtime_unavailable(project):
    # Kept as the loader's forward-feature hook; every format-2 model now executes.
    return ''
