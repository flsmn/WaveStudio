"""Immutable source timing and two-surface lens parameters for project format 2."""
from dataclasses import dataclass
import math
from wave_sim2d.config import finite


@dataclass(frozen=True)
class SourceTime:
    mode: str = 'continuous'
    start_time: float = 0.0
    duration: float = 8.0

    def validate(self, wavelength):
        if self.mode not in ('continuous','pulse'):
            raise ValueError('Unknown source time mode.')
        finite(self.start_time,'Source start time',minimum=0)
        finite(self.duration,'Pulse duration',positive=True)
        if self.mode=='pulse' and self.duration<2*wavelength:
            raise ValueError('Pulse duration must cover at least two carrier periods.')
        return self


# The engine owns the shared surface definition and validation.
from wave_sim2d.lenses import LensSurface


LENS_SHAPES = {
    'biconvex': (LensSurface('spherical',12.),LensSurface('spherical',-12.)),
    'plano_convex': (LensSurface(),LensSurface('spherical',-12.)),
    'biconcave': (LensSurface('spherical',-12.),LensSurface('spherical',12.)),
    'plano_concave': (LensSurface(),LensSurface('spherical',12.)),
    'meniscus': (LensSurface('spherical',12.),LensSurface('spherical',16.)),
}
