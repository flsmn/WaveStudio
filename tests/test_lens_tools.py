"""Lens templates/editor transactions share the numerical contour and provenance."""
from dataclasses import replace
from copy import deepcopy
import math,os,time
from threading import Event
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import numpy as np
import pyqtgraph as pg
import pytest
from PySide6.QtCore import QThread
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from wave_studio.domain.project import Project,LensObject,SourceObject
from wave_studio.domain.profiles import LensSurface,LENS_SHAPES,SourceTime
from wave_studio.domain.quality import measures
from wave_studio.persistence.projects import encode,decode,save,load
from wave_studio.simulation.compiler import compile_project
from wave_studio.ui.editor import MainWindow
from wave_studio.ui.lens_dialog import LensDialog


def wait(predicate,seconds=6):
    end=time.monotonic()+seconds
    while not predicate() and time.monotonic()<end:QApplication.processEvents();time.sleep(.005)
    assert predicate(),'Lens preparation timed out'


@pytest.fixture
def window(tmp_path,monkeypatch):
    monkeypatch.setenv('WAVESTUDIO_RECOVERY_DIR',str(tmp_path/'recovery'))
    app=QApplication.instance() or QApplication([]);w=MainWindow();w.show();app.processEvents()
    yield w
    w.lifecycle.dirty=False;w.close();app.processEvents()


@pytest.mark.parametrize('shape',LENS_SHAPES)
def test_templates_preview_compiler_roundtrip_and_quality_share_exact_geometry(window,shape,tmp_path):
    obj=LensObject.general(shape);d=LensDialog(obj,lambda o:o.validate(),window);d.show();QTest.qWait(20)
    assert d.geometry_note.text() and 'minimum thickness' in d.geometry_note.text()
    d.editors['angle'].setValue(30);d.apply();updated=d.result_object
    assert updated.angle==pytest.approx(math.pi/6) and updated.geometry_version=='two_surface_v1'
    p=Project(objects=(updated,));scene=compile_project(p);path=tmp_path/'lens.wave.json';save(path,p)
    restored=load(path);assert restored==decode(encode(p))==p
    np.testing.assert_array_equal(scene.refractive_index,compile_project(restored).refractive_index)
    assert measures(p)[2]==min(updated.aperture,updated.engine_lens.minimum_thickness)
    points=updated.engine_lens.vertices();curve=d.preview.listDataItems()[0]
    np.testing.assert_array_equal(curve.xData,np.array(points+(points[0],))[:,0])
    assert all(label.height()>=label.heightForWidth(label.width()) for label in (d.note,d.geometry_note))
    d.close()


def test_planes_have_no_radius_signed_meniscus_and_invalid_thickness(window):
    d=LensDialog(LensObject.general(),lambda o:None,window)
    d.shape.setCurrentIndex(d.shape.findData('plano_concave'))
    assert d.candidate().front==LensSurface() and d.candidate().back==LensSurface('spherical',12)
    assert not d.form.isRowVisible(d.editors['front_radius'])
    d.shape.setCurrentIndex(d.shape.findData('meniscus'));d.editors['front_radius'].setValue(-12);d.editors['back_radius'].setValue(-16)
    assert d.candidate().front.radius==-12 and d.candidate().back.radius==-16
    d.editors['thickness'].setValue(.01);d.apply();assert d.result_object is not None  # this meniscus thickens toward its edge
    bad=LensDialog(LensObject.general(thickness=2),lambda o:None,window)
    bad.editors['thickness'].setValue(.1);bad.apply()
    assert bad.result_object is None and 'thickness' in bad.error.text()
    bad.editors['front_radius'].setValue(4);bad.apply();assert 'radius' in bad.error.text()


def test_legacy_edit_retains_geometry_and_does_not_convert(window):
    obj=LensObject(angle=.20000000000000007,x=18.00000000000001,radius=12.000000000000005);d=LensDialog(obj,lambda o:None,window);d.apply()
    assert d.result_object==obj and d.legacy
    assert d.result_object.engine_lens.vertices()==obj.engine_lens.vertices()
    assert not d.form.isRowVisible(d.editors['thickness'])
    assert 'zero edge thickness' in d.note.text()


def test_lens_drag_transaction_invalid_source_overlap_preserves_paused_run(window):
    w=window;lens=LensObject.general('biconcave',x=20)
    w.replace_project(Project(objects=(SourceObject(start=(8,16),profile='uniform',wavelength=1,aperture=6,time=SourceTime(start_time=8)),lens)));w.select_object(lens.id)
    roi=next(item for item,_ in w.overlays if isinstance(item,pg.LineSegmentROI) and item.zValue()==30)
    roi.setPos((1,0));wait(lambda:not w.mask_tools.busy and len(w.history.undo_stack)==1)
    assert w.project.objects[-1].x==21
    w.run_simulation();wait(lambda:w.frame is not None and w.frame.steps>0);w.pause_simulation();wait(lambda:w.frame.paused)
    before,scene,frame,identity=w.project,w.scene,w.frame,w.lifecycle.identity
    w.commit(replace(before,objects=(before.objects[0],replace(before.objects[-1],x=8))))
    wait(lambda:not w.mask_tools.busy)
    assert w.project is before and w.scene is scene and w.frame is frame and w.lifecycle.identity==identity
    assert len(w.history.undo_stack)==1 and 'Complete beam' in w.message.text()
    w.undo();wait(lambda:not w.mask_tools.busy);assert w.project.objects[-1].x==20
    w.redo();wait(lambda:not w.mask_tools.busy);assert w.project==before


def test_lens_preparation_off_gui_thread_cancel_and_project_replacement(window,monkeypatch):
    import wave_studio.ui.masks as module
    w=window;before=w.project;started=Event();release=Event();threads=[];real=module.compile_project
    def compile(candidate,**kw):
        threads.append(QThread.currentThread());started.set();release.wait(3);return real(candidate,**kw)
    monkeypatch.setattr(module,'compile_project',compile)
    w.commit(replace(before,objects=before.objects+(LensObject.general(),)))
    assert started.wait(2) and not w.run_button.isEnabled()
    w.reset_simulation();replacement=Project(name='Replacement',objects=());w.replace_project(replacement);release.set()
    wait(lambda:w.mask_tools.queue.thread.active is None)
    assert w.project is replacement and not w.history.undo_stack and threads[0]!=QApplication.instance().thread()
