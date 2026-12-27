"""Packaged integrated experiments: physical files, budget and frozen provenance."""
from dataclasses import replace
from importlib.resources import files
import json,os,time
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import numpy as np
import pytest
from PySide6.QtWidgets import QApplication
from wave_studio.examples import EXAMPLES,example
from wave_studio.domain.project import SourceObject,LensObject,RasterMaskObject
from wave_studio.domain.resources import project_buffer_bytes
from wave_studio.persistence.projects import encode,decode
from wave_studio.simulation.compiler import compile_project
from wave_studio.ui.editor import MainWindow


@pytest.mark.parametrize('item',EXAMPLES,ids=lambda i:i.slug)
def test_packaged_examples_compile_roundtrip_and_fit_the_unchanged_budget(item):
    p=example(item.name);scene=compile_project(p);assert not scene.resolution_errors
    assert p.settings.buffer_limit_mib==512 and p.settings.max_axis_cells==4096
    assert project_buffer_bytes(p,scene.grid.nx,scene.grid.ny)+scene.source_buffer_bytes<=512*1024**2
    restored=decode(encode(p));assert restored==p
    assert max(d.settling+d.window for d in p.detectors)<=item.observe_until
    np.testing.assert_array_equal(scene.refractive_index,compile_project(restored).refractive_index)
    wire=json.loads(files('wave_studio').joinpath('data','examples',item.slug+'.wave.json').read_bytes())
    assert wire['version']==(1 if item.category=='Classic' else 2)


def test_catalog_covers_sources_lenses_masks_and_embedded_offline_assets():
    projects=[example(i.name) for i in EXAMPLES if i.category!='Classic']
    assert len(projects)==12 and len({i.slug for i in EXAMPLES})==15
    assert {o.profile for p in projects for o in p.objects if isinstance(o,SourceObject) and o.time.mode=='pulse'}=={'point','line','uniform','gaussian'}
    assert {o.shape for p in projects for o in p.objects if isinstance(o,LensObject)}=={'biconvex','plano_convex','biconcave','plano_concave','meniscus'}
    p=example('Painted aperture');mask=next(o for o in p.objects if isinstance(o,RasterMaskObject))
    assert p.assets[0].digest==mask.asset_hash and p.assets[0].to_array().any() and (~p.assets[0].to_array()).any()
    assert 'png' not in encode(p).decode().lower()


def test_example_open_is_prepared_asynchronously_and_leaves_no_save_path(tmp_path,monkeypatch):
    monkeypatch.setenv('WAVESTUDIO_RECOVERY_DIR',str(tmp_path/'recovery'))
    app=QApplication.instance() or QApplication([]);w=MainWindow();w.show()
    try:
        w.path=tmp_path/'old.wave.json';w.open_example('Gaussian pulse propagation')
        end=time.monotonic()+8
        while w.mask_tools.busy and time.monotonic()<end:app.processEvents();time.sleep(.005)
        assert w.project.id=='v02-pulse-gaussian' and w.path is None and not w.lifecycle.dirty
        assert 'Detector window' in w.message.text() and not w.frame
    finally:w.lifecycle.dirty=False;w.close();app.processEvents()
