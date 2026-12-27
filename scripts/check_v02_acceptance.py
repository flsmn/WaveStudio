"""Build an A02 ledger from current native checks and retained physics evidence.

Exit 0 means release-ready, 1 means verified open gates, 2 means invalid/missing
evidence. This reads reports; it does not rerun independent field experiments.
"""
import argparse
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT.parent / 'WaveSimulator2D'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_hashes(base, expected):
    if not expected:
        raise ValueError('Missing source/artifact identity.')
    for name, digest in expected.items():
        if sha(base / name) != digest:
            raise ValueError('Evidence identity differs: ' + name)


def read_manifest(path):
    manifest = json.loads(path.read_text())
    verify_hashes(path.parent, {a['path']: a['sha256'] for a in manifest['artifacts']})
    return manifest


def release_ready(rows):
    # Unknown, partial, failed and deferred scopes all keep release blocked.
    return set(rows) == {f'A02-0{i}' for i in range(1, 8)} and all(
        row.get('status') == 'passed' for row in rows.values())


def junit_result(path):
    suites = ET.parse(path).getroot()
    counts = {name: sum(int(s.get(name, 0)) for s in suites.iter('testsuite'))
              for name in ('tests', 'failures', 'errors', 'skipped')}
    counts['passed'] = counts['tests'] > 0 and not any(counts[k] for k in ('failures', 'errors', 'skipped'))
    return counts


def build(suite_dir, junit, decoder):
    inputs = {}
    def read(path):
        path = path.resolve()
        inputs[str(path)] = sha(path)
        return json.loads(path.read_text())
    suite = read(suite_dir / 'suite-results.json')
    verify_hashes(ROOT.parent, suite['source_sha256'])
    if not suite['sources_unchanged_during_run']:
        raise ValueError('Suite sources changed during measurement.')
    native = {}
    for job, filename in [('integrated', 'integrated-workflow-results.json'),
                          ('mask', 'mask-workflow-results.json'), ('source', 'source-workflow-results.json'),
                          ('lens', 'lens-workflow-results.json'), ('resources', 'integrated-resource-results.json'),
                          ('balanced', 'resource-results.json')]:
        d = read(suite_dir / (job + '-native') / filename)
        exit_code = suite['jobs'][job]['returncode']
        if exit_code not in (0, 1) or d.get('passed') is not (exit_code == 0):
            raise ValueError('Report/process outcome differs: ' + job)
        if job != 'balanced':
            verify_hashes(ROOT.parent, d['source_sha256'])
            if d.get('sources_unchanged_during_run') is not True or d.get('qt_platform') != 'cocoa':
                raise ValueError('Unbound/non-native check: ' + job)
        if job in ('integrated', 'source', 'lens'):
            expected = {'integrated': 24, 'source': 16, 'lens': 10}[job]
            if len(d['cases']) != expected or set(d['backends']) != {'cpu', 'mps'}:
                raise ValueError('Incomplete native matrix: ' + job)
        native[job] = d
    if native['resources']['policy_sha256'] != sha(ROOT / 'validation/plans/v02-integrated-v1.json'):
        raise ValueError('Resource policy identity differs.')
    exported_backends = []
    for case in native['integrated']['cases']:
        path = suite_dir / 'integrated-native' / (case['backend'] + '-' + case['slug'] + '.csv')
        metadata = json.loads(path.read_text().splitlines()[1].removeprefix('# metadata: '))['metadata']
        if metadata['backend'] != case['backend'] or metadata['engine_version'] != native['integrated']['engine_version']:
            raise ValueError('Actual exported backend/version differs: ' + path.name)
        inputs[str(path.resolve())] = sha(path)
        exported_backends.append({'case': path.stem, 'actual_backend': metadata['backend']})
    decode = read(decoder)
    verify_hashes(ROOT, decode['source_sha256'])
    regressions = junit_result(junit)
    inputs[str(junit.resolve())] = sha(junit)
    physics = {}
    manifests = {}
    for phase in ('v02-03', 'v02-05'):
        path = ENGINE / 'validation/results' / phase / 'manifest.json'
        manifests[phase] = read_manifest(path)
        inputs[str(path)] = sha(path)
        for a in manifests[phase]['artifacts']:
            inputs[str(path.parent / a['path'])] = a['sha256']
    # Full final V02-05 engine/reference identity, not merely the version string.
    verify_hashes(ENGINE, manifests['v02-05']['final_source_sha256'])
    verify_hashes(ROOT.parent, manifests['v02-03']['policy_sha256'])
    verify_hashes(ENGINE, manifests['v02-03']['validation_source_sha256'])
    source_components = {k: v for k, v in manifests['v02-03']['final_runtime_sha256'].items()
                         if Path(k).name in ('config.py', 'sources.py', 'wave_simulation.py',
                                             'measurements.py', 'dispersion.py', 'masks.py')}
    verify_hashes(ENGINE, source_components)
    for phase, name in [('v02-03', 'uniform'), ('v02-03', 'gaussian'),
                        ('v02-03', 'pulses-local'), ('v02-03', 'pulses-uniform'),
                        ('v02-03', 'pulses-gaussian'), ('v02-03', 'admission-equivalence'),
                        ('v02-03', 'cardinal-equivalence'), ('v02-05', 'lens-qualification'),
                        ('v02-05', 'geometry-equivalence')]:
        physics[name] = read(ENGINE / 'validation/results' / phase / (name + '.json'))
    bridges = all(physics[k]['passed'] for k in ('admission-equivalence', 'cardinal-equivalence', 'geometry-equivalence'))
    if not bridges:
        raise ValueError('Retained field equivalence bridge failed.')
    beam_rows = [{k: c[k] for k in ('profile', 'dx', 'angle_degrees', 'passed',
                                  'field_relative_l2', 'complex_profile_l2') if k in c}
                 for p in ('uniform', 'gaussian') for c in physics[p]['cases']]
    lens = physics['lens-qualification']
    pulses = [physics['pulses-' + group] for group in ('local', 'uniform', 'gaussian')]
    functional = regressions['passed'] and all(native[k]['passed'] for k in ('integrated', 'mask', 'source', 'lens'))
    pulse_pass = all(d['passed'] for d in pulses) and native['source']['passed'] and regressions['passed']
    resource_pass = all(native[k]['passed'] for k in ('resources', 'balanced')) and decode['passed']
    rows = {
        'A02-01': {'status': 'passed' if native['mask']['passed'] and regressions['passed'] else 'failed',
                   'scope': 'Mask geometry/error regressions and current native painting/import/offline workflow.'},
        'A02-02': {'status': 'passed' if all(c['passed'] for c in beam_rows) else 'failed',
                   'scope': 'Retained V02-03 independent fields and sensitivity evidence; unchanged source core, retained admission/cardinal bridges. No new field run.',
                   'field_cases': beam_rows},
        'A02-03': {'status': 'passed' if pulse_pass else 'failed',
                   'scope': 'Current analytic/lifecycle regressions and 16 native profile/time cases; retained independent pulse matrix on dev2, source core unchanged. Geometry/version changed in dev3; no claim of a fresh dev3 pulse study.',
                   'retained_field_cases': sum(len(d['cases']) for d in pulses)},
        'A02-04': {'status': 'passed' if lens['passed'] and native['lens']['passed'] else 'failed',
                   'scope': 'Current five-template native controls; retained independent positive/negative reference/production studies with exact final contour/prepared-array bridge.',
                   'reference_passed': lens['reference']['passed'],
                   'production': [{'radii': l['radii'], 'metrics': l['metrics'], 'gates': l['gates']} for l in lens['production']['lenses']]},
        'A02-05': {'status': 'passed' if functional else 'failed',
                   'scope': 'v1 migration, format2/errors/recovery regressions; all 24 integrated reference/CSV/PNG/offline cases and removed-image import.'},
        'A02-06': {'status': 'partial' if resource_pass else 'failed',
                   'measured_resource_gates_passed': resource_pass,
                   'integrated_gates': native['resources']['gates'],
                   'balanced_passed': native['balanced']['passed'], 'decoder_passed': decode['passed'],
                   'scope': 'Current selected M1/8-GiB native-exec maxima and historical-pump Balanced. Human VoiceOver/keyboard, context-dependent historical gaps and arbitrary simultaneous maxima remain open.'},
        'A02-07': {'status': 'deferred', 'scope': 'V02-07: exact actual wheels/macOS bundle, decoder/new examples offline and independent clean Mac. Source checks do not qualify the bundle.'}}
    return {'application_version': native['integrated']['application_version'],
            'engine_version': native['integrated']['engine_version'], 'regressions': regressions,
            'functional_checks_passed': functional, 'measured_resource_gates_passed': resource_pass,
            'release_ready': release_ready(rows), 'criteria': rows,
            'verified_exported_backends': exported_backends,
            'inherited_engine_v05_identity_verified': True,
            'inherited_source_core_v03_sha256': source_components,
            'independent_physics_rerun': False, 'equivalence_bridges_verified': bridges,
            'source_sha256': suite['source_sha256'], 'evidence_sha256': inputs,
            'retained_open_findings': ['MAC-01 source/slit/lens and quality qualification',
                                      'MAC-02 context-dependent 500.86/252.316 ms gaps',
                                      'MAC-03 structural VoiceOver outline loss',
                                      'MAC-04/05/06 distribution, frozen package and clean-machine acceptance']}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--suite-dir', type=Path, required=True)
    p.add_argument('--junit', type=Path, required=True)
    p.add_argument('--decoder', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args(argv)
    try:
        report = build(args.suite_dir, args.junit, args.decoder)
        code = 0 if report['release_ready'] else 1
    except (ValueError, OSError, KeyError, ET.ParseError) as error:
        report = {'release_ready': False, 'evidence_error': str(error)}
        code = 2
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: v for k, v in report.items() if k in ('release_ready', 'functional_checks_passed', 'measured_resource_gates_passed', 'evidence_error')}, indent=2))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
