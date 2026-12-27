"""Fail closed on incomplete acceptance and changed evidence."""
import hashlib
import importlib.util
from pathlib import Path
import pytest

spec=importlib.util.spec_from_file_location('acceptance',Path(__file__).resolve().parents[1]/'scripts/check_v02_acceptance.py')
acceptance=importlib.util.module_from_spec(spec);spec.loader.exec_module(acceptance)


@pytest.mark.parametrize('status',['failed','partial','deferred',None])
def test_open_or_unknown_mandatory_gate_never_releases(status):
    rows={f'A02-0{i}':{'status':'passed'} for i in range(1,8)}
    assert acceptance.release_ready(rows)
    rows['A02-04']['status']=status
    assert not acceptance.release_ready(rows)
    del rows['A02-04']
    assert not acceptance.release_ready(rows)


def test_evidence_drift_and_absent_identity_are_rejected(tmp_path):
    p=tmp_path/'engine.py';p.write_bytes(b'original')
    recorded={'engine.py':hashlib.sha256(p.read_bytes()).hexdigest()}
    acceptance.verify_hashes(tmp_path,recorded)
    p.write_bytes(b'changed')
    with pytest.raises(ValueError,match='identity differs'):acceptance.verify_hashes(tmp_path,recorded)
    with pytest.raises(ValueError,match='Missing'):acceptance.verify_hashes(tmp_path,{})


def test_empty_skipped_or_failed_regressions_do_not_count_as_pass(tmp_path):
    p=tmp_path/'junit.xml'
    for counts in ['tests="0"','tests="1" skipped="1"','tests="1" failures="1"','tests="1" errors="1"']:
        p.write_text('<testsuites><testsuite '+counts+'/></testsuites>')
        assert not acceptance.junit_result(p)['passed']
