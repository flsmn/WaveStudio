"""V02-04 source UI, run-clock provenance and atomic preparation regressions."""
from dataclasses import replace
from copy import deepcopy
import json,math,os,time
from threading import Event
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import numpy as np
import pytest
import pyqtgraph as pg
from PySide6.QtCore import QThread
from PySide6.QtWidgets import QApplication
from wave_studio.domain.project import Project,SourceObject,DetectorObject
from wave_studio.domain.profiles import SourceTime
from wave_studio.persistence.projects import encode,decode
from wave_studio.persistence.exports import export_csv
from wave_studio.simulation.compiler import compile_project
from wave_studio.simulation.source_timing import source_timing
from wave_studio.simulation.worker import Frame
from wave_studio.ui.source_dialog import SourceDialog
from wave_studio.ui.editor import MainWindow
from wave_studio.ui.masks import MaskTools


def wait(predicate,seconds=8):
    end=time.monotonic()+seconds
    while not predicate() and time.monotonic()<end:QApplication.processEvents();time.sleep(.005)
    assert predicate(),'Editor operation timed out'


@pytest.fixture
def window(tmp_path,monkeypatch):
    monkeypatch.setenv('WAVESTUDIO_RECOVERY_DIR',str(tmp_path/'recovery'))
    app=QApplication.instance() or QApplication([])
    w=MainWindow();w.show();app.processEvents()
    yield w
    w.lifecycle.dirty=False;w.close();app.processEvents()


def project(profile='gaussian',mode='pulse'):
    source=SourceObject(profile=profile,start=(12,16),end=(12,20) if profile=='line' else None,
                        wavelength=1,waist_radius=2,aperture=6,time=SourceTime(mode,8,4))
    return Project(settings=replace(Project().settings,dx=.25),objects=(source,),
                   detectors=(DetectorObject(start=(20,16),settling=12,window=4),))


@pytest.mark.parametrize('profile',['point','line','uniform','gaussian'])
@pytest.mark.parametrize('mode',['continuous','pulse'])
def test_source_dialog_preserves_time_units_phase_and_roundtrip(window,profile,mode):
    obj=project(profile,mode).objects[0];d=SourceDialog(obj,lambda o:o.validate(),window)
    d.editors['phase'].setValue(90);d.apply()
    assert d.result_object.time==obj.time and d.result_object.profile==profile
    assert d.result_object.phase==pytest.approx(math.pi/2)
    assert decode(encode(replace(project(profile,mode),objects=(d.result_object,)))).objects[0]==d.result_object


def test_profile_changes_preserve_time_and_require_explicit_amplitude_units(window):
    obj=project('point').objects[0];d=SourceDialog(obj,lambda o:None,window)
    for profile in ('line','uniform','point','gaussian'):
        d.profile.setCurrentIndex(d.profile.findData(profile));d.apply()
        assert d.result_object is None and 'new units' in d.error.text()
        assert d.editors['amplitude'].accessibleName()==d.form.labelForField(d.editors['amplitude']).text()
        assert d.candidate().time==obj.time
        d.ack.setChecked(True)
    # Uniform and Gaussian share incident-field units; no new conversion.
    d.profile.setCurrentIndex(d.profile.findData('uniform'))
    assert d.ack.isChecked()
    d.editors['periods'].setValue(6);assert d.editors['duration'].value()==6
    d.editors['wavelength'].setValue(2);assert d.editors['duration'].value()==6
    assert d.editors['periods'].value()==3
    d.editors['waist_radius'].setValue(4);d.apply()
    assert d.result_object.time==SourceTime('pulse',8,6)


def test_short_pulses_and_invalid_waists_stay_in_dialog(window):
    d=SourceDialog(project().objects[0],lambda o:None,window)
    d.editors['duration'].setValue(1.99);d.apply();assert d.result_object is None
    d.editors['duration'].setValue(4);d.editors['waist_radius'].setValue(1.99)
    d.apply();assert d.result_object is None and d.error.text()
    d.editors['waist_radius'].setValue(2);d.apply();assert d.result_object is not None


@pytest.mark.parametrize('profile',['uniform','gaussian'])
def test_beam_handle_geometry_is_one_async_transaction_and_invalid_edit_preserves_paused_run(window,profile):
    w=window;w.replace_project(project(profile));w.select_object(w.project.objects[0].id)
    roi=next(item for item,_ in w.overlays if isinstance(item,pg.LineSegmentROI))
    roi.setPos((1,0));wait(lambda:not w.mask_tools.busy and len(w.history.undo_stack)==1)
    obj=w.project.objects[0];assert obj.start==pytest.approx((13,16))
    assert obj.time==SourceTime('pulse',8,4)
    w.run_simulation();wait(lambda:w.frame is not None and w.frame.steps>=4)
    w.pause_simulation();wait(lambda:w.frame.paused)
    before,scene,frame,identity=w.project,w.scene,w.frame,w.lifecycle.identity
    w.commit(replace(before,objects=(replace(obj,start=(1,1)),)))
    wait(lambda:not w.mask_tools.busy)
    assert w.project is before and w.scene is scene and w.frame is frame and w.lifecycle.identity==identity
    assert len(w.history.undo_stack)==1 and w.message.text()
    w.undo();wait(lambda:not w.mask_tools.busy);assert w.project.objects[0].start==(12,16)
    w.redo();wait(lambda:not w.mask_tools.busy);assert w.project.objects[0]==obj


def test_source_preparation_off_gui_thread_cancel_and_stale_results(window,monkeypatch):
    import wave_studio.ui.masks as module
    w=window;w.replace_project(project());before=w.project;scene=w.scene
    started=Event();release=Event();threads=[];real=module.compile_project
    def delayed(candidate,**kwargs):
        threads.append(QThread.currentThread());started.set();release.wait(3)
        return real(candidate,**kwargs)
    monkeypatch.setattr(module,'compile_project',delayed)
    w.commit(replace(before,objects=(replace(before.objects[0],phase=.4),)))
    assert started.wait(2) and not w.run_button.isEnabled()
    w.mask_tools.cancel();release.set();wait(lambda:w.mask_tools.queue.thread.active is None)
    assert w.project is before and w.scene is scene and threads[0]!=QApplication.instance().thread()
    # A display edit changes the captured project; an old prepared result cannot install.
    started.clear();release.clear()
    w.commit(replace(before,objects=(replace(before.objects[0],phase=.8),)))
    assert started.wait(2)
    w.commit(replace(before,display=replace(before.display,contrast=.3)))
    accepted=w.project;release.set();wait(lambda:not w.mask_tools.busy)
    assert w.project is accepted and w.scene is scene and len(w.history.undo_stack)==1


def test_peak_admission_counts_actual_live_old_grid_and_source_reservation(monkeypatch):
    import wave_studio.ui.masks as module
    p=project();scene=compile_project(p);calls=[]
    monkeypatch.setattr(module,'compile_project',lambda p,**kw:calls.append(kw) or scene)
    assert MaskTools.compile_with_peak(p,scene,False,(100000,123456)) is scene
    budget=calls[0]['source_buffer_limit_bytes']
    assert budget==512*1024**2-(72+13)*128**2-72*100000-scene.source_buffer_bytes-123456
    with pytest.raises(ValueError,match='Reset'):
        MaskTools.compile_with_peak(replace(p,settings=replace(p.settings,buffer_limit_mib=1)),scene,False,(100000,123456))
    assert len(calls)==1


def test_timing_includes_last_gaussian_component_and_continuous_has_no_finish():
    p=project();scene=compile_project(p);timing=source_timing(p,scene)[0]
    assert timing['first_activity']<8 and timing['last_activity']>12
    assert scene.sources[0].status(12)=='Emitting'
    assert scene.sources[0].status(timing['last_activity']+.01)=='Finished'
    assert timing['spatial_truncation_radius']==8 and timing['angular_components']==64
    p=project('uniform','continuous');timing=source_timing(p,compile_project(p))[0]
    assert timing['duration'] is None and timing['last_activity'] is None


def test_actual_detector_activation_frozen_reference_and_csv_png_provenance(window,tmp_path):
    from PySide6.QtGui import QImage
    w=window;w.replace_project(project('point'))
    w.run_simulation();wait(lambda:w.frame is not None and w.frame.time>=17)
    w.pause_simulation();wait(lambda:w.frame.paused)
    assert w.frame.source_states==('Finished',) and np.max(np.abs(w.frame.field))>0
    identity=w.lifecycle.identity;old_time=w.frame.time;detector=w.project.detectors[0]
    changed=replace(detector,settling=.25,window=.5)
    w.commit(replace(w.project,detectors=(changed,)))
    wait(lambda:changed.id in w.profiles and w.profiles[changed.id]['measurement_revision']==1)
    assert w.lifecycle.identity==identity and w.frame.time==old_time
    profile=w.profiles[changed.id];assert profile['activated']==old_time and profile['begin']==old_time+.25
    for _ in range(8):
        steps=w.frame.steps;w.step_simulation();wait(lambda:w.frame.steps==steps+1)
    assert w.profiles[changed.id]['status']=='complete' and w.frame.source_states==('Finished',)
    w.hold_reference();held=deepcopy(w.project.references[0])
    assert held['measurement_definition']['activation_time']==old_time
    assert held['measurement_definition']['quantity']=='mean_field_squared'
    assert 'not pulse energy' in held['measurement_definition']['interpretation']
    assert 'window begins' in w.source_tools.measure_note.text()
    csv=tmp_path/'held.csv';export_csv(csv,held)
    metadata=json.loads(csv.read_text().splitlines()[1].removeprefix('# metadata: '))
    assert metadata['metadata']['source_timing'][0]['envelope']=='hann'
    assert metadata['measurement_definition']==held['measurement_definition']
    png=tmp_path/'field.png';w.write_png(png)
    metadata=json.loads(QImage(str(png)).text('wave-studio-metadata'))
    assert metadata['measurement_windows'][changed.id]['activation_time']==old_time
    assert metadata['source_timing']==held['metadata']['source_timing']
    # Old generation frames cannot roll back the source schedule or detector context.
    w.reset_simulation();w.worker.latest.put(Frame(identity,100,800,None,source_states=('Emitting',)))
    w._poll();assert w.frame is None and 't = 0' in w.source_tools.caption.text()
    w.commit(replace(w.project,objects=(replace(w.project.objects[0],time=SourceTime('pulse',10,4)),)))
    wait(lambda:not w.mask_tools.busy)
    assert w.project.references[0]==held and decode(encode(w.project)).references[0]==held


def test_budget_only_edit_cannot_drop_prepared_source_reservation(window):
    p=project();p=replace(p,settings=replace(p.settings,dx=.5),objects=tuple(replace(p.objects[0],id=f'beam-{i}') for i in range(4)))
    w=window;w.replace_project(p);scene=w.scene;identity=w.lifecycle.identity
    assert 72*64**2<1024**2<72*64**2+scene.source_buffer_bytes
    assert not w.commit(replace(p,settings=replace(p.settings,buffer_limit_mib=1)))
    assert w.project is p and w.scene is scene and w.lifecycle.identity==identity
    assert 'source buffers' in w.message.text()


@pytest.mark.parametrize('scale',[1.,1.5])
def test_measurement_controls_do_not_overlap_pulse_context_or_plot_at_minimum_window(window,scale):
    from PySide6.QtTest import QTest
    p=project();p=replace(p,display=replace(p.display,text_scale=scale))
    w=window;w.replace_project(p);w.resize(980,660);QTest.qWait(30)
    note=w.source_tools.measure_note
    assert w.measure_controls.geometry().bottom()<note.geometry().top()
    assert note.geometry().bottom()<w.profile_plot.geometry().top()
    assert w.profile_plot.height()>=160
    # A narrow dock can scroll to the plot without shrinking controls onto the timing text.
    w.measure_scroll.ensureWidgetVisible(w.profile_plot);QApplication.processEvents()
    assert w.profile_plot.visibleRegion().boundingRect().height()>0


def test_deleted_detector_frames_cannot_resurrect_results_or_export_windows(window):
    w=window;w.replace_project(project('point'));detector=w.project.detectors[0]
    w.run_simulation();wait(lambda:detector.id in w.profiles)
    w.pause_simulation();wait(lambda:w.frame.paused)
    frame=w.frame;identity=w.lifecycle.identity
    w.commit(replace(w.project,detectors=()))
    w.worker.latest.put(frame);w._poll()
    assert w.lifecycle.identity==identity and w.frame.source_states==frame.source_states
    assert not w.profiles and not w.metadata()['measurement_windows'] and not w.metadata()['detectors']


def test_source_dialog_scroll_preserves_full_wrapped_instructions(window):
    from PySide6.QtTest import QTest
    d=SourceDialog(project().objects[0],lambda o:None,window);d.resize(480,500);d.show();QTest.qWait(30)
    for label in (d.meaning,d.time_note):
        assert label.height()>=label.heightForWidth(label.width())
    d.close()
