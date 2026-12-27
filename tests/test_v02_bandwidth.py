"""Check the proposed pulse quality cutoff against an independent time integral."""
import importlib.util
from pathlib import Path

import numpy as np

spec = importlib.util.spec_from_file_location('v02_foundation',Path(__file__).resolve().parents[1]/'scripts/check_v02_foundation.py')
foundation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(foundation)


def test_hann_spectrum_matches_direct_complex_quadrature():
    duration = 3.7
    times = np.linspace(0,duration,65537)
    frequencies = np.array([0.,.13,1/duration,2/duration,1.33,-.71])
    expected = np.array([np.trapezoid(np.sin(np.pi*times/duration)**2*
                                    np.exp(-2j*np.pi*f*times),times) for f in frequencies])
    np.testing.assert_allclose(foundation.hann_transform(frequencies,duration),expected,atol=1e-12)


def test_upper_band_cutoff_preserves_short_pulse_power_and_phase():
    cases = foundation.bandwidth_check({'upper_bandwidth_offsets':4.,'spectral_tail_fraction':.001})
    assert all(c['passed'] for c in cases),cases
    # Guard the analytic spectrum's absolute scale through Parseval, not a fitted gain.
    assert max(c['parseval_relative_error'] for c in cases)<1e-8
