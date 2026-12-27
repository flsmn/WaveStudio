from __future__ import annotations
from dataclasses import dataclass, field, replace
import math
from uuid import uuid4
from .colors import FIELD_SCHEMES,INTENSITY_SCHEMES
from .profiles import SourceTime,LensSurface,LENS_SHAPES
from .assets import asset_table,object_asset_hashes,reference_asset_hashes
from wave_sim2d.config import finite,Grid,Material,Wall,Source


def identifier():
    return str(uuid4())


@dataclass(frozen=True)
class SourceObject:
    id: str = field(default_factory=identifier)
    name: str = 'Point source'
    start: tuple[float, float] = (16.0, 16.0)
    end: tuple[float, float] | None = None
    wavelength: float = 2.0
    amplitude: float = 1.0
    phase: float = 0.0
    profile: str | None = None
    time: SourceTime = field(default_factory=SourceTime)
    angle: float = 0.0
    aperture: float = 8.0
    waist_radius: float = 4.0

    def __post_init__(self):
        if self.profile is None:
            object.__setattr__(self,'profile','point' if self.end is None else 'line')

    @property
    def amplitude_semantics(self):
        return 'integrated_forcing' if self.profile=='point' else 'forcing_per_length' if self.profile=='line' else 'incident_field'

    def validate(self):
        if self.profile not in ('point','line','uniform','gaussian'):
            raise ValueError('Unknown spatial source profile.')
        if not isinstance(self.start,tuple) or len(self.start)!=2:
            raise ValueError('A source needs a start coordinate pair.')
        if (self.profile=='line') != (self.end is not None):
            raise ValueError('Only a line source has an end coordinate.')
        Source(self.start,self.end,self.wavelength,self.amplitude,self.phase)
        if not isinstance(self.time,SourceTime):
            raise ValueError('Source time definition is invalid.')
        self.time.validate(self.wavelength)
        finite(self.angle,'Source angle')
        finite(self.aperture,'Source aperture',positive=True)
        finite(self.waist_radius,'Gaussian waist radius',positive=True)
        if self.profile=='gaussian' and self.waist_radius<2*self.wavelength:
            raise ValueError('Gaussian waist radius must be at least two wavelengths.')
        return self


@dataclass(frozen=True)
class RasterMaskObject:
    id: str = field(default_factory=identifier)
    name: str = 'Raster mask'
    asset_hash: str = ''
    x: float = 16.0
    y: float = 16.0
    width: float = 8.0
    height: float = 8.0
    angle: float = 0.0
    mode: str = 'wall'
    refractive_index: float = 1.5
    damping_rate: float = 0.0
    lock_aspect: bool = True

    def validate(self):
        if self.mode not in ('wall','material') or type(self.lock_aspect) is not bool:
            raise ValueError('Invalid mask mode or aspect lock.')
        if not isinstance(self.asset_hash,str) or len(self.asset_hash)!=64 or any(c not in '0123456789abcdef' for c in self.asset_hash):
            raise ValueError('Mask asset hash must be a lowercase SHA-256 digest.')
        for name in ('x','y','angle'):
            finite(getattr(self,name),'Mask '+name)
        for name in ('width','height'):
            finite(getattr(self,name),'Mask '+name,positive=True)
        material_values(self.refractive_index,self.damping_rate)
        return self


@dataclass(frozen=True)
class MaterialObject:
    id: str = field(default_factory=identifier)
    name: str = 'Material'
    vertices: tuple[tuple[float,float], ...] = ((18.,8.),(24.,8.),(24.,24.),(18.,24.))
    refractive_index: float = 1.5
    damping_rate: float = 0.0


@dataclass(frozen=True)
class WallObject:
    id: str = field(default_factory=identifier)
    name: str = 'Wall'
    x: float = 20
    y: float = 0
    width: float = 1
    height: float = 32


@dataclass(frozen=True)
class SimulationSettings:
    width: float = 32
    height: float = 32
    dx: float = .125
    courant: float = .5
    border_width: float = 3
    border_rate: float = 2
    device: str = 'cpu'
    quality: str = 'Custom'
    buffer_limit_mib: int = 512
    max_axis_cells: int = 4096


@dataclass(frozen=True)
class DisplaySettings:
    view: str = 'Field'
    contrast: float = .25
    intensity_range: float = .0002
    theme: str = 'Dark'
    secondary_view: str = 'Intensity'
    secondary_visible: bool = False
    text_scale: float = 1.0
    field_scheme: str = 'Classic'
    intensity_scheme: str = 'Classic'
    probe_view: str = 'Intensity'


@dataclass(frozen=True)
class Project:
    id: str = field(default_factory=identifier)
    name: str = 'Point source experiment'
    reference_length: float = 1.0
    settings: SimulationSettings = field(default_factory=SimulationSettings)
    objects: tuple[SourceObject | MaterialObject | WallObject | RasterMaskObject | LensObject, ...] = field(default_factory=lambda: (SourceObject(),))
    display: DisplaySettings = field(default_factory=DisplaySettings)
    detectors: tuple = ()
    references: tuple = ()
    compute_mode: str = 'Economical'
    assets: tuple = ()
    loaded_format: int = field(default=2,compare=False,repr=False)

    def validate(self):
        if any(not isinstance(v,tuple) for v in (self.objects,self.detectors,self.references)):
            raise ValueError('Project objects, detectors and references must be immutable tuples.')
        def number(v, name, positive=False):
            if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or positive and v <= 0:
                raise ValueError(f'{name} must be a finite' + (' positive number.' if positive else ' number.'))
        if not isinstance(self.id,str) or not self.id or not isinstance(self.name,str) or not self.name.strip() or len(self.name)>200:
            raise ValueError('Project ID and name must be nonempty strings; names are limited to 200 characters.')
        for obj in self.objects+self.detectors:
            if not isinstance(obj.id,str) or not obj.id or not isinstance(obj.name,str) or not obj.name.strip() or len(obj.name)>200:
                raise ValueError('Object IDs and names must be nonempty strings; names are limited to 200 characters.')
        if type(self.display.secondary_visible) is not bool: raise ValueError('Second view visibility must be a boolean.')
        number(self.reference_length, 'Reference length', True)
        s = self.settings
        for name in ('width','height','dx','courant'):
            number(getattr(s,name),name,True)
        for name in ('border_width','border_rate'):
            number(getattr(s,name),name)
            if getattr(s,name) < 0: raise ValueError(f'{name} must be nonnegative.')
        if s.quality not in ('Custom','Preview','Balanced','High Quality'):raise ValueError('Unknown quality setting.')
        if s.device not in ('cpu','mps','auto'):
            raise ValueError('This prototype offers CPU and MPS only.')
        if any(abs(v/s.dx-round(v/s.dx)) > 1e-7 for v in (s.width,s.height)):
            raise ValueError('Domain dimensions must be integer multiples of grid spacing.')
        from .resources import rejection
        reason=rejection(s,round(s.width/s.dx),round(s.height/s.dx))
        if reason:raise ValueError(reason)
        from .resources import project_rejection
        reason=project_rejection(self,round(s.width/s.dx),round(s.height/s.dx))
        if reason:raise ValueError(reason)
        Grid(round(s.width/s.dx),round(s.height/s.dx),s.dx,s.dx*s.courant,s.border_width,s.border_rate,s.max_axis_cells)
        if not self.id or len({o.id for o in self.objects}) != len(self.objects) or any(not o.id for o in self.objects):
            raise ValueError('Every object must have a distinct nonempty ID.')
        for obj in self.objects:
            if isinstance(obj,SourceObject):
                obj.validate()
                for p in (obj.start,obj.end):
                    if p is not None and not (0<=p[0]<=s.width and 0<=p[1]<=s.height):
                        raise ValueError('Source coordinates must lie inside the domain.')
            elif isinstance(obj,MaterialObject):
                Material(obj.vertices,obj.refractive_index,obj.damping_rate)
                if any(not 0<=x<=s.width or not 0<=y<=s.height for x,y in obj.vertices):
                    raise ValueError('Material vertices must lie inside the domain.')
            elif isinstance(obj,WallObject):
                Wall(obj.x,obj.y,obj.width,obj.height)
                if obj.x<0 or obj.y<0 or obj.x+obj.width>s.width or obj.y+obj.height>s.height:
                    raise ValueError('Walls must lie inside the domain.')
            elif isinstance(obj,LensObject):
                obj.validate()
            elif isinstance(obj,RasterMaskObject):
                obj.validate()
                c,si=math.cos(obj.angle),math.sin(obj.angle)
                for a,b in ((-obj.width/2,-obj.height/2),(obj.width/2,-obj.height/2),(obj.width/2,obj.height/2),(-obj.width/2,obj.height/2)):
                    x,y=obj.x+c*a-si*b,obj.y+si*a+c*b
                    if not -1e-10<=x<=s.width+1e-10 or not -1e-10<=y<=s.height+1e-10:
                        raise ValueError('The entire rotated mask must lie inside the domain.')
            else:
                raise ValueError('Unsupported scene object.')
        table=asset_table(self.assets)
        used=object_asset_hashes(self.objects)|reference_asset_hashes(self.references)
        if not used<=table.keys():raise ValueError('A scene or frozen reference refers to a missing mask asset.')
        if len(self.objects)>256 or len(self.detectors)>16 or len(self.references)>4:
            raise ValueError('Limit: 256 scene objects, 16 detectors and 4 reference profiles.')
        ids=[o.id for o in self.objects]+[d.id for d in self.detectors]
        if len(ids)!=len(set(ids)): raise ValueError('Object and detector IDs must be unique.')
        if self.display.view not in ('Field','Intensity','Material') or self.display.secondary_view not in ('Field','Intensity','Material') or self.display.theme not in ('Dark','Light'):
            raise ValueError('Unsupported display settings.')
        if self.display.text_scale not in (1.,1.25,1.5):raise ValueError('Text size must be 100%, 125% or 150%.')
        number(self.display.contrast,'Display range',True)
        number(self.display.intensity_range,'Intensity display range',True)
        if self.display.field_scheme not in FIELD_SCHEMES or self.display.intensity_scheme not in INTENSITY_SCHEMES:
            raise ValueError('Unsupported field or intensity color scheme.')
        if self.display.probe_view not in ('Intensity','Field'):
            raise ValueError('Unsupported probe display quantity.')
        if self.compute_mode not in ('Economical','Performance'): raise ValueError('Unknown compute mode.')
        return self


def with_source(project, **changes):
    source = next(o for o in project.objects if isinstance(o,SourceObject))
    updated = replace(source, **changes)
    return replace(project,objects=tuple(updated if o.id == source.id else o for o in project.objects))


@dataclass(frozen=True)
class LensObject:
    id: str = field(default_factory=identifier)
    name: str = 'Biconvex lens'
    x: float = 18
    y: float = 16
    radius: float | None = 12
    aperture: float = 10
    angle: float = 0
    refractive_index: float = 1.5
    damping_rate: float = 0
    geometry_version: str = 'legacy_biconvex_v1'
    shape: str = 'biconvex'
    thickness: float | None = None
    front: LensSurface | None = None
    back: LensSurface | None = None

    @classmethod
    def general(cls,shape='biconvex',**changes):
        if shape not in LENS_SHAPES:raise ValueError('Unknown lens shape.')
        front,back=LENS_SHAPES[shape]
        values=dict(radius=None,aperture=8.,geometry_version='two_surface_v1',shape=shape,
                    thickness=2.,front=front,back=back)
        values.update(changes)
        return cls(**values)

    @property
    def engine_lens(self):
        from wave_sim2d.lenses import Lens
        return Lens(self.x,self.y,self.aperture,self.angle,self.refractive_index,self.damping_rate,
                    self.geometry_version,self.radius,self.thickness,self.front,self.back)

    def validate(self):
        if self.shape not in LENS_SHAPES:raise ValueError('Unknown lens shape.')
        if self.geometry_version=='legacy_biconvex_v1' and self.shape!='biconvex':
            raise ValueError('Invalid legacy biconvex lens geometry.')
        self.engine_lens
        return self


def material_values(index,damping):
    finite(index,'Refractive index',minimum=1)
    if index>4:raise ValueError('Refractive index must be between 1 and 4.')
    finite(damping,'Damping rate',minimum=0)


@dataclass(frozen=True)
class DetectorObject:
    id: str = field(default_factory=identifier)
    name: str = 'Detector line'
    start: tuple[float,float] = (26,6)
    end: tuple[float,float] | None = (26,26)
    samples: int = 161
    settling: float = 32
    window: float = 16
