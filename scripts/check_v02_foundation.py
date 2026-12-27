"""V02-00: bounded-mask allocation probe and independent Hann spectral check."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import platform
import resource
import subprocess
import time
import zlib

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def hann_transform(f, duration):
    a = np.asarray(f)*duration
    return duration*np.exp(-1j*np.pi*a)*(.5*np.sinc(a)+.25*np.sinc(a-1)+.25*np.sinc(a+1))


def bandwidth_check(policy):
    # T=1 by scale invariance. Absolute FFT-free spectrum and time Parseval norm.
    tau = np.linspace(0,1,32769)
    cases = []
    for cycles in (2.,2.25,2.5,3.,4.,8.,16.):
        frequency = np.arange(0,cycles+128+1/64,1/64)
        hi = cycles+policy['upper_bandwidth_offsets']
        for phase in (0.,np.pi/4,np.pi/2,3*np.pi/4):
            spectrum = (np.exp(1j*phase)*hann_transform(frequency-cycles,1)-
                        np.exp(-1j*phase)*hann_transform(frequency+cycles,1))/(2j)
            power = np.abs(spectrum)**2
            time_power = np.trapezoid((np.sin(2*np.pi*cycles*tau+phase)*np.sin(np.pi*tau)**2)**2,tau)
            tail = 2*np.trapezoid(power[frequency>=hi],frequency[frequency>=hi])/time_power
            parseval_error = abs(2*np.trapezoid(power,frequency)/time_power-1)
            cases.append({'cycles':cycles,'phase':float(phase),'tail_fraction':float(tail),
                          'parseval_relative_error':float(parseval_error),
                          'passed':bool(tail<=policy['spectral_tail_fraction'] and parseval_error<=1e-8)})
    return cases


def allocation_probe(policy):
    # Touch every page; no decoder is invoked or silently claimed by this probe.
    started = time.perf_counter()
    decoded = np.full((policy['decoded_axis'],policy['decoded_axis'],4),127,dtype=np.uint8)
    grey = np.full(decoded.shape[:2],127,dtype=np.uint8)
    input_file = np.full(16*1024**2,1,dtype=np.uint8)
    rng = np.random.default_rng(20261019)
    masks = []
    remaining = policy['aggregate_pixels']
    while remaining:
        count = min(remaining,policy['canonical_axis']**2)
        masks.append(rng.integers(0,2,count,dtype=np.uint8))
        remaining -= count
    packed = np.packbits(np.concatenate(masks),bitorder='big').tobytes()
    compressed = zlib.compress(packed)
    encoded = base64.b64encode(compressed)
    history = np.full(policy['history_bytes'],1,dtype=np.uint8)
    envelope = np.full(policy['project_bytes'],32,dtype=np.uint8)
    # Simultaneous encode/decode and max file input, a conservative draft reservation.
    draft = np.full(policy['canonical_axis']**2,1,dtype=np.uint8)
    working = decoded.nbytes+grey.nbytes+input_file.nbytes+len(packed)+len(compressed)+len(encoded)+draft.nbytes
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    rss_bytes = int(rss if platform.system()=='Darwin' else rss*1024)
    return {
        'decoded_rgba_bytes':decoded.nbytes,'grey_bytes':grey.nbytes,'input_file_bytes':input_file.nbytes,
        'canonical_bytes':sum(m.nbytes for m in masks),'packed_bytes':len(packed),
        'compressed_bytes':len(compressed),'base64_bytes':len(encoded),
        'history_bytes':history.nbytes,'envelope_bytes':envelope.nbytes,
        'working_bytes':working,'peak_rss_bytes':rss_bytes,
        'elapsed_seconds':time.perf_counter()-started,
        'passed':working<=policy['working_bytes'] and rss_bytes<=policy['standalone_peak_rss_bytes']
                 and len(encoded)<policy['project_bytes'],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    policy_path = ROOT/'validation/plans/v02-resource-v1.json'
    policy = json.loads(policy_path.read_text())
    cases = bandwidth_check(policy)
    allocation = allocation_probe(policy)
    report = {'policy':policy,'platform':platform.platform(),'machine':platform.machine(),
              'python':platform.python_version(),'numpy':np.__version__,
              'physical_memory_bytes':int(subprocess.check_output(['sysctl','-n','hw.memsize'],text=True)) if platform.system()=='Darwin' else None,
              'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
                               for p in (Path(__file__),policy_path)},
              'bandwidth':cases,'allocations':allocation,
              'passed':all(c['passed'] for c in cases) and allocation['passed']}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps({'passed':report['passed'],'maximum_tail_fraction':max(c['tail_fraction'] for c in cases),
                      'allocations':allocation},indent=2))
    return 0 if report['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
