"""Run native V02 acceptance jobs in isolated, sequential processes.

The parent deliberately imports only the standard library: it must not retain
Torch/Qt allocations while a child measures RSS or MPS memory. A failed gate
does not suppress the remaining jobs. Use a new output directory for each run.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]


def source_hashes():
    paths = (sorted((ROOT / 'src').rglob('*.py'))
             + sorted((ROOT / 'src/wave_studio/data/examples').glob('*.json'))
             + sorted((ROOT.parent / 'WaveSimulator2D/wave_sim2d').glob('*.py'))
             + [ROOT / 'pyproject.toml', ROOT.parent / 'WaveSimulator2D/pyproject.toml'])
    return {str(p.relative_to(ROOT.parent)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def main(argv=None):
    jobs = {'integrated': '--check-integrated-workflow', 'mask': '--check-mask-workflow',
            'source': '--check-source-workflow', 'lens': '--check-lens-workflow',
            'resources': '--check-integrated-resources', 'balanced': None}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', required=True, type=Path)
    parser.add_argument('--only', nargs='+', choices=tuple(jobs), default=list(jobs))
    args = parser.parse_args(argv)
    out = args.output_dir.resolve()
    out.mkdir(parents=True, exist_ok=False)
    env = os.environ.copy()
    env.pop('QT_QPA_PLATFORM', None)
    env['MPLCONFIGDIR'] = str(out / 'mpl-cache')
    report = {'source_sha256': source_hashes(), 'jobs': {},
              'scope': 'Sequential fresh native processes. Functional workflows are not timing or independent physics acceptance.'}
    for name in args.only:
        dest = out / (name + '-native')
        command = ([sys.executable, '-m', 'wave_studio', jobs[name], str(dest)] if jobs[name]
                   else [sys.executable, 'scripts/check_balanced_resources.py', '--output-dir', str(dest)])
        print('START ' + name, flush=True)
        start = time.monotonic()
        with (out / (name + '.log')).open('w') as log:
            try:
                result = subprocess.run(command, cwd=ROOT, env=env, stdout=log,
                                        stderr=subprocess.STDOUT, timeout=900, check=False)
                record = {'returncode': result.returncode}
            except subprocess.TimeoutExpired:
                record = {'returncode': None, 'error': '900 second job timeout'}
        record.update(seconds=time.monotonic() - start, command=command, log=name + '.log')
        report['jobs'][name] = record
        report['sources_unchanged_during_run'] = report['source_sha256'] == source_hashes()
        report['passed'] = all(x['returncode'] == 0 for x in report['jobs'].values()) and report['sources_unchanged_during_run']
        (out / 'suite-results.json').write_text(json.dumps(report, indent=2) + '\n')
        print('DONE ' + name + ' ' + str(record['returncode']), flush=True)
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
