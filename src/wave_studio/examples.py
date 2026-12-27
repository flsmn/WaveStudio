"""Catalog only: packaged JSON remains the single source of example physics."""
from dataclasses import dataclass
from importlib.resources import files


@dataclass(frozen=True)
class ExampleInfo:
    name: str
    slug: str
    category: str
    guide: str
    observe_until: float


EXAMPLES=(
    ExampleInfo('Double slit','double-slit','Classic','Legacy point-source/slit demonstration; the broad historical tolerance is not an accuracy certificate.',84),
    ExampleInfo('Refraction','refraction','Classic','Legacy bilateral line illumination at a material interface.',104),
    ExampleInfo('Biconvex lens','biconvex-lens','Classic','Legacy contour and finite-line illumination are retained exactly.',96),
    ExampleInfo('Painted aperture','painted-aperture','Masks','Select Editable double slit to Paint/Erase. Binary pixels are embedded; no original image is needed.',56),
    ExampleInfo('Uniform beam','uniform-beam','Beams','A finite aperture directed 15° from +x; its edges can diffract. Compare with Gaussian beam.',56),
    ExampleInfo('Gaussian beam','gaussian-beam','Beams','A 15° Gaussian beam. Handles show the 1/e field waist; dashed extent shows the injection support.',56),
    ExampleInfo('Converging biconvex','lens-biconvex','Lenses','Positive two-surface lens under uniform illumination. Compare with Diverging biconcave. A02-04 field accuracy remains open.',64),
    ExampleInfo('Plano-convex','lens-plano-convex','Lenses','An explicit front plane and negative back radius. Radius signs follow the local optical axis.',64),
    ExampleInfo('Diverging biconcave','lens-biconcave','Lenses','Negative two-surface lens under the same illumination as Converging biconvex. A02-04 field accuracy remains open.',64),
    ExampleInfo('Plano-concave','lens-plano-concave','Lenses','An explicit front plane and positive back radius; inspect signed surface settings in Edit.',64),
    ExampleInfo('Meniscus','lens-meniscus','Lenses','Two positive signed radii; optical power depends on both radii and thickness, not the template name.',64),
    ExampleInfo('Point pulse propagation','pulse-point','Pulses','One Hann pulse, start 8, duration 32. Detector window 24–72 includes travel time; mean u² is not pulse energy.',72),
    ExampleInfo('Line pulse propagation','pulse-line','Pulses','Bilateral line forcing with the same Hann timing and explicit detector window. Its amplitude is per length.',72),
    ExampleInfo('Uniform pulse propagation','pulse-uniform','Pulses','A directed finite-aperture Hann pulse. Finished excitation leaves the wave packet propagating.',72),
    ExampleInfo('Gaussian pulse propagation','pulse-gaussian','Pulses','A retarded Gaussian angular pulse; source support can finish after its centre. Detector window 24–72 is finite mean u².',72),
)


def example_info(name):
    try:return next(item for item in EXAMPLES if item.name==name)
    except StopIteration:raise ValueError('Unknown example.') from None


def example(name,*,validate_runtime=True):
    from .persistence.projects import decode
    item=example_info(name)
    return decode(files('wave_studio').joinpath('data','examples',item.slug+'.wave.json').read_bytes(),validate_runtime=validate_runtime)
