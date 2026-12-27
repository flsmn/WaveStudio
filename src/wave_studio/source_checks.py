"""Reproducible real-widget source workflow, optionally on native Cocoa.

Functional editor/backend evidence; not independent physics or human/AX acceptance.
"""
from dataclasses import replace
from copy import deepcopy
import hashlib,json,os,platform,sys,time
from pathlib import Path
import numpy as np
import torch


def run_source_workflow(output):
    output=Path(output).resolve();output.mkdir(parents=True,exist_ok=True)
    os.environ['WAVESTUDIO_RECOVERY_DIR']=str(output/'recovery'/str(os.getpid()))
    torch.set_num_threads(1)
    from PySide6.QtCore import Qt,QPointF,QTimer
    from PySide6.QtGui import QImage
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication,QDialogButtonBox
    from .ui.editor import MainWindow
    from .ui.source_dialog import SourceDialog,PROFILES
    from .domain.project import Project,SourceObject,DetectorObject
    from .domain.profiles import SourceTime
    from .persistence.projects import save,load
    from .persistence.exports import export_csv
    from .simulation.compiler import compile_project
    from wave_sim2d.wave_simulation import WaveSimulator2D
    from wave_sim2d import __version__ as engine_version
    import wave_sim2d
    from . import __version__
    app=QApplication.instance() or QApplication(sys.argv[:1]);app.setStyle('Fusion')
    app.setApplicationName('Wave Studio source workflow')
    w=MainWindow();w.resize(1180,820);w.show();w.activateWindow();w.raise_()
    root=Path(__file__).resolve().parents[2];engine_root=Path(wave_sim2d.__file__).resolve().parents[1]
    files=sorted((root/'src').rglob('*.py'))+sorted((engine_root/'wave_sim2d').glob('*.py'))+[root/'pyproject.toml',engine_root/'pyproject.toml']
    def hashes():return {str(p.relative_to(root.parent)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    source_hashes=hashes();cases=[];comparisons=[]
    def wait(predicate,seconds=20):
        guard=QTimer();guard.setSingleShot(True)
        def dismiss():
            modal=app.activeModalWidget()
            if modal and hasattr(modal,'reject'):modal.reject()
        guard.timeout.connect(dismiss);guard.start(seconds*1000)
        end=time.monotonic()+seconds
        while not predicate() and time.monotonic()<end:app.processEvents();time.sleep(.005)
        guard.stop()
        if not predicate():raise AssertionError('Source workflow timed out: '+w.message.text())
    def settled():wait(lambda:not w.mask_tools.busy)
    def pause():
        w.pause_simulation();wait(lambda:w.frame is not None and w.frame.paused)
    def assert_status():
        expected=tuple(p.status(w.frame.time) for p in w.scene.sources)
        assert w.frame.source_states==expected
        assert w.tree.topLevelItem(0).text(1)==expected[0]
    def point(x,y):return w.plot.mapFromScene(w.plot.getViewBox().mapViewToScene(QPointF(x,y)))
    def drag(a,b):
        viewport=w.plot.viewport();viewport.setFocus();app.processEvents()
        QTest.mousePress(viewport,Qt.MouseButton.LeftButton,pos=point(*a))
        QTest.mouseMove(viewport,point(*b),40);QTest.mouseRelease(viewport,Qt.MouseButton.LeftButton,pos=point(*b))
        app.processEvents();settled()
    try:
        backends=['cpu']+(['mps'] if torch.backends.mps.is_available() else [])
        for backend in backends:
            for profile in PROFILES:
                for mode in ('continuous','pulse'):
                    base=Project(name=f'{profile} {mode}',objects=(),settings=replace(Project().settings,dx=.25,device=backend),
                                 detectors=(DetectorObject(start=(20,16),settling=12,window=5),))
                    w.replace_project(base);app.processEvents();errors=[]
                    def fill_dialog():
                        d=app.activeModalWidget()
                        try:
                            assert isinstance(d,SourceDialog)
                            for key,value in dict(start_x=12,start_y=16,end_x=12,end_y=20,wavelength=1,waist_radius=2,aperture=6,
                                                  phase=35,start_time=8,duration=4).items():d.editors[key].setValue(value)
                            d.mode.setCurrentText(mode.title());d.name.setText(f'{profile} {mode}')
                            if profile=='gaussian' and mode=='pulse' and backend=='cpu':
                                app.processEvents();app.processEvents()
                                assert all(label.height()>=label.heightForWidth(label.width()) for label in (d.meaning,d.time_note))
                                d.grab().save(str(output/'gaussian-pulse-dialog.png'))
                            QTest.mouseClick(d.buttons.button(QDialogButtonBox.StandardButton.Ok),Qt.MouseButton.LeftButton)
                            assert d.result_object is not None,d.error.text()
                        except Exception as error:
                            errors.append(str(error))
                            if d:d.reject()
                    QTimer.singleShot(20,fill_dialog);w.add_object(PROFILES[profile]);assert not errors,errors
                    settled();assert len(w.project.objects)==1 and len(w.history.undo_stack)==1
                    source=w.project.objects[0];assert source.time==SourceTime(mode,8,4)
                    assert source.phase==np.deg2rad(35)
                    # Real viewport translation plus endpoint resizing/rotation, exactly one transaction each.
                    if backend=='cpu' and profile in ('uniform','gaussian') and mode=='pulse':
                        history=len(w.history.undo_stack)
                        drag((12,16),(13,16))
                        assert len(w.history.undo_stack)==history+1 and abs(w.project.objects[0].start[0]-13)<.2
                        obj=w.project.objects[0];half=obj.aperture/2 if profile=='uniform' else obj.waist_radius
                        drag((obj.start[0],obj.start[1]+half),(obj.start[0]-1.5,obj.start[1]+half+1))
                        assert len(w.history.undo_stack)==history+2,(len(w.history.undo_stack),history,w.project.objects[0],w.message.text())
                        assert abs(w.project.objects[0].angle)>.03
                        assert w.project.objects[0].time==source.time
                    w.run_simulation();pause();identity=w.lifecycle.identity
                    assert w.frame.time==0 and w.frame.source_states==('Waiting',);assert_status()
                    w.step_simulation();wait(lambda:w.frame.steps==1)
                    assert w.frame.identity==identity and w.frame.time==w.scene.grid.dt
                    w.run_simulation();wait(lambda:w.frame is not None and w.frame.source_states==('Emitting',));pause();assert_status()
                    emitting=w.frame.time;assert w.lifecycle.identity==identity
                    w.run_simulation();wait(lambda:w.frame.time>=19);pause();assert_status()
                    assert w.frame.time>emitting and w.lifecycle.identity==identity
                    assert w.frame.source_states==(('Finished',) if mode=='pulse' else ('Emitting',))
                    assert np.max(np.abs(w.frame.field))>0
                    timing=w.metadata()['source_timing'][0]
                    detector=w.project.detectors[0];profile_result=w.profiles[detector.id]
                    assert profile_result['status']=='complete' and profile_result['activated']==0
                    assert profile_result['measurement_definition']['window_begin']==12
                    w.hold_reference();held=deepcopy(w.project.references[0]);stem=f'{backend}-{profile}-{mode}'
                    export_csv(output/f'{stem}.csv',held)
                    data=json.loads((output/f'{stem}.csv').read_text().splitlines()[1].removeprefix('# metadata: '))
                    assert data['measurement_definition']==held['measurement_definition']
                    assert data['metadata']['source_timing'][0]==timing
                    w.write_png(output/f'{stem}.png')
                    image_metadata=json.loads(QImage(str(output/f'{stem}.png')).text('wave-studio-metadata'))
                    assert image_metadata['measurement_windows'][detector.id]['window_end']==17
                    path=output/f'{stem}.wave.json';w.path=path;assert w.save_project()
                    before=w.project;w.mask_tools.open_file(path);settled()
                    assert w.project==before and w.project is not before and w.project.references[0]==held
                    w.run_simulation();pause();assert w.frame.time==0 and w.lifecycle.identity!=identity
                    w.step_simulation();wait(lambda:w.frame.steps==1);assert_status()
                    w.reset_simulation();wait(lambda:w.worker.reset_completed(w.lifecycle.identity))
                    assert w.frame is None and 't = 0' in w.source_tools.caption.text()
                    w.run_simulation();pause();assert w.frame.time==0 and w.frame.source_states==('Waiting',)
                    cases.append({'profile':profile,'mode':mode,'backend':backend,'passed':True,'emitting_time':emitting,'timing':timing,
                                  'source_buffer_bytes':w.scene.source_buffer_bytes,'measurement_definition':held['measurement_definition']})
                    print(f'PASS {stem}',flush=True)
                    if backend=='cpu' and profile=='gaussian' and mode=='pulse':
                        w.run_simulation();wait(lambda:w.frame.source_states==('Finished',));pause()
                        w.grab().save(str(output/'finished-pulse-editor.png'))
                        # A changed detector is activated at the worker clock without retriggering sources.
                        t=w.frame.time;identity=w.lifecycle.identity
                        edited=replace(w.project.detectors[0],settling=.25,window=.5)
                        w.commit(replace(w.project,detectors=(edited,)))
                        wait(lambda:w.profiles.get(edited.id,{}).get('measurement_revision')==1)
                        assert w.profiles[edited.id]['activated']==t and w.frame.time==t and w.lifecycle.identity==identity
                        w.run_simulation();wait(lambda:w.profiles[edited.id]['status']=='complete');pause()
                        assert w.project.references[0]==held and w.frame.source_states==('Finished',)
                        for scale in (1.,1.5):
                            w.commit(replace(w.project,display=replace(w.project.display,text_scale=scale)))
                            w.resize(980,660);app.processEvents();app.processEvents()
                            assert w.measure_controls.geometry().bottom()<w.source_tools.measure_note.geometry().top()
                            assert w.source_tools.measure_note.geometry().bottom()<w.profile_plot.geometry().top()
                            w.grab().save(str(output/f'compact-{scale:g}.png'))
                            if scale==1.5:
                                w.measure_scroll.ensureWidgetVisible(w.profile_plot);app.processEvents()
                                w.grab().save(str(output/'compact-1.5-profile.png'))
                                w.measure_scroll.verticalScrollBar().setValue(0)
                        w.resize(1180,820)
        # Matched fields after 160 steps: adapter/phase and backend consistency, not an accuracy gate.
        def compare(cancel):
            result=[]
            for profile in PROFILES:
                for mode in ('continuous','pulse'):
                    a=SourceObject(profile=profile,start=(12,16),end=(12,20) if profile=='line' else None,
                                   wavelength=1,waist_radius=2,aperture=6,phase=.4,time=SourceTime(mode,8,4))
                    b=replace(a,id='second',phase=.4+np.pi/2,amplitude=.6)
                    p=Project(objects=(a,b),settings=replace(Project().settings,dx=.25))
                    scene=compile_project(p);sim=WaveSimulator2D.from_scene(scene,device='cpu');sim.step(160)
                    reference=sim.snapshot()
                    # Linear superposition preserves the relative phase of two editor sources.
                    separate=[]
                    for obj in (a,b):
                        one=WaveSimulator2D.from_scene(compile_project(replace(p,objects=(obj,))),device='cpu');one.step(160);separate.append(one.snapshot())
                    error=float(np.linalg.norm(reference-sum(separate))/np.linalg.norm(reference));assert error<1e-4
                    item={'profile':profile,'mode':mode,'steps':160,'superposition_relative_l2':error}
                    if 'mps' in backends:
                        m=WaveSimulator2D.from_scene(scene,device='mps');m.step(160)
                        error=float(np.linalg.norm(reference-m.snapshot())/np.linalg.norm(reference));assert error<=1e-3
                        item['cpu_mps_relative_l2']=error
                    result.append(item)
            return result
        w.mask_tools.queue.submit(compare,lambda r:comparisons.append(r));wait(lambda:bool(comparisons),60)
        assert not comparisons[0].error,comparisons[0].error
        result={'passed':True,'application_version':__version__,'engine_version':engine_version,'platform':platform.platform(),
                'qt_platform':app.platformName(),'native':app.platformName()=='cocoa','backends':backends,'cases':cases,
                'comparisons':comparisons[0].value,'source_sha256':source_hashes,'sources_unchanged_during_run':hashes()==source_hashes,
                'scope':'Programmatic source dialogs/viewport/editor/worker, exports and offline reopen. Matched backend and relative-phase checks; no independent physics, human/AX, bundle or maximum-resource acceptance.'}
        result['passed']=result['sources_unchanged_during_run']
        (output/'source-workflow-results.json').write_text(json.dumps(result,indent=2)+'\n')
        print(json.dumps({k:v for k,v in result.items() if k not in ('cases','source_sha256')},indent=2))
    finally:w.lifecycle.dirty=False;w.close();app.processEvents()
    return 0 if result['passed'] else 1
