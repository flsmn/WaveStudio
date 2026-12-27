"""Functional real-widget lens-family workflow; Cocoa when run on the host."""
from dataclasses import replace
from copy import deepcopy
import hashlib,json,os,platform,sys,time
from pathlib import Path
import numpy as np
import torch


def run_lens_workflow(output):
    output=Path(output).resolve();output.mkdir(parents=True,exist_ok=True)
    os.environ['WAVESTUDIO_RECOVERY_DIR']=str(output/'recovery'/str(os.getpid()));torch.set_num_threads(1)
    from PySide6.QtCore import QTimer,QPointF,Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication,QDialogButtonBox
    from .ui.editor import MainWindow
    from .ui.lens_dialog import LensDialog,LENS_NAMES
    from .domain.project import Project,LensObject,SourceObject,DetectorObject
    from .persistence.projects import save,load
    from .persistence.exports import export_csv
    from .simulation.compiler import compile_project
    from . import __version__
    from wave_sim2d import __version__ as engine_version
    import wave_sim2d
    from wave_sim2d.wave_simulation import WaveSimulator2D
    app=QApplication.instance() or QApplication(sys.argv[:1]);app.setStyle('Fusion');app.setApplicationName('Wave Studio lens workflow')
    w=MainWindow();w.resize(1180,820);w.show();w.activateWindow();w.raise_()
    root=Path(__file__).resolve().parents[2];engine=Path(wave_sim2d.__file__).resolve().parents[1]
    files=sorted((root/'src').rglob('*.py'))+sorted((engine/'wave_sim2d').glob('*.py'))+[root/'pyproject.toml',engine/'pyproject.toml']
    def hashes():return {str(p.relative_to(root.parent)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    source_hashes=hashes();cases=[]
    def wait(predicate,seconds=20):
        end=time.monotonic()+seconds
        while not predicate() and time.monotonic()<end:app.processEvents();time.sleep(.005)
        assert predicate(),'Lens workflow timed out: '+w.message.text()
    def settled():wait(lambda:not w.mask_tools.busy)
    def pause():w.pause_simulation();wait(lambda:w.frame is not None and w.frame.paused)
    def point(x,y):return w.plot.mapFromScene(w.plot.getViewBox().mapViewToScene(QPointF(x,y)))
    def drag(a,b):
        v=w.plot.viewport();v.setFocus();QTest.mousePress(v,Qt.MouseButton.LeftButton,pos=point(*a))
        QTest.mouseMove(v,point(*b),40);QTest.mouseRelease(v,Qt.MouseButton.LeftButton,pos=point(*b));app.processEvents();settled()
    def open_dialog(action,fill):
        errors=[];completed=[];guard=QTimer();guard.setSingleShot(True);trigger=QTimer();trigger.setSingleShot(True)
        def dismiss():
            d=app.activeModalWidget()
            if d:d.reject()
            errors.append('Dialog timeout')
        def complete():
            completed.append(True);d=app.activeModalWidget()
            try:assert isinstance(d,LensDialog);fill(d)
            except Exception as error:
                errors.append(str(error))
                if d:d.reject()
        guard.timeout.connect(dismiss);trigger.timeout.connect(complete);guard.start(15000);trigger.start(20);action();guard.stop();trigger.stop();assert len(completed)==1 and not errors,(completed,errors);settled()
    try:
        backends=['cpu']+(['mps'] if torch.backends.mps.is_available() else [])
        for backend in backends:
            for shape,name in LENS_NAMES.items():
                w.replace_project(Project(objects=(SourceObject(start=(8,16)),),settings=replace(Project().settings,dx=.25,device=backend),
                                          detectors=(DetectorObject(start=(26,12),end=(26,20),settling=24,window=4),)))
                def fill(d):
                    d.editors['x'].setValue(20);d.editors['y'].setValue(16);d.editors['angle'].setValue(30)
                    app.processEvents();app.processEvents()
                    assert all(label.height()>=label.heightForWidth(label.width()) for label in (d.note,d.geometry_note))
                    if shape=='meniscus' and backend=='cpu':
                        d.grab().save(str(output/'meniscus-dialog.png'));d.scroll.verticalScrollBar().setValue(d.scroll.verticalScrollBar().maximum());app.processEvents()
                        assert d.preview.visibleRegion().boundingRect().height()>=d.preview.height()-2
                        d.grab().save(str(output/'meniscus-preview.png'));d.scroll.verticalScrollBar().setValue(0)
                    QTest.mouseClick(d.buttons.button(QDialogButtonBox.StandardButton.Ok),Qt.MouseButton.LeftButton)
                    assert d.result_object is not None,d.error.text()
                open_dialog(lambda:w.add_object(name),fill)
                lens=w.project.objects[-1];assert lens.shape==shape and lens.geometry_version=='two_surface_v1'
                assert len(w.history.undo_stack)==1
                # Every template uses real viewport translation and aperture endpoint rotation.
                drag((lens.x,lens.y),(lens.x+1,lens.y));assert len(w.history.undo_stack)==2
                moved=w.project.objects[-1];assert abs(moved.x-21)<.2
                c,s=np.cos(moved.angle),np.sin(moved.angle);h=moved.aperture/2
                a=(moved.x-s*h,moved.y+c*h);drag(a,(a[0]-1.5,a[1]));assert len(w.history.undo_stack)==3,w.message.text()
                assert abs(w.project.objects[-1].angle-moved.angle)>.03
                w.duplicate_selected();settled();assert len(w.project.objects)==3
                copy=w.project.objects[-1];original=w.project.objects[-2]
                assert replace(copy,id=original.id,name=original.name)==original
                w.delete_selected();settled();assert len(w.project.objects)==2
                w.undo();settled();assert len(w.project.objects)==3
                w.redo();settled();assert len(w.project.objects)==2
                w.select_object(original.id);assert w.find_selected().id==original.id
                w.run_simulation();wait(lambda:w.frame is not None and w.frame.time>=30);pause()
                identity=w.lifecycle.identity;frame=w.frame
                assert np.max(abs(frame.field))>0 and w.profiles[w.project.detectors[0].id]['status']=='complete'
                w.step_simulation();wait(lambda:w.frame.steps==frame.steps+1);assert w.lifecycle.identity==identity
                w.run_simulation();wait(lambda:w.frame.steps>frame.steps+1);pause();assert w.lifecycle.identity==identity
                w.hold_reference();held=deepcopy(w.project.references[0]);stem=f'{backend}-{shape}'
                export_csv(output/f'{stem}.csv',held);w.write_png(output/f'{stem}.png')
                w.grab().save(str(output/f'{stem}-editor.png'))
                before=w.project;scene=w.scene;frame=w.frame;history=len(w.history.undo_stack)
                def invalid(d):
                    d.editors['aperture'].setValue(100000);d.apply()
                    assert d.result_object is None and d.error.text();d.reject()
                open_dialog(w.edit_selected,invalid)
                assert w.project is before and w.scene is scene and w.frame is frame and len(w.history.undo_stack)==history
                path=output/f'{stem}.wave.json';w.path=path;assert w.save_project()
                w.mask_tools.open_file(path);settled();assert w.project==before and w.project.references[0]==held
                w.run_simulation();pause();assert w.frame.time==0 and w.lifecycle.identity!=identity
                w.reset_simulation();wait(lambda:w.worker.reset_completed(w.lifecycle.identity));assert w.frame is None
                cases.append({'shape':shape,'backend':backend,'passed':True,'vertices':len(original.engine_lens.vertices()),
                              'edge_thickness':original.engine_lens.edge_thickness,'minimum_thickness':original.engine_lens.minimum_thickness})
                print(f'PASS {stem}',flush=True)
        # Legacy properties cannot silently convert or retessellate their contour.
        legacy=LensObject(angle=.2);p=Project(objects=(SourceObject(start=(8,16)),legacy))
        w.replace_project(p);w.select_object(legacy.id);prepared=w.scene;before=w.project
        open_dialog(w.edit_selected,lambda d:QTest.mouseClick(d.buttons.button(QDialogButtonBox.StandardButton.Ok),Qt.MouseButton.LeftButton))
        assert w.project is before and w.scene is prepared
        # Matched backend samples for each new contour on the same physical grid/time.
        comparisons=[]
        def compare(cancel):
            result=[]
            for shape in LENS_NAMES:
                p=Project(objects=(SourceObject(start=(8,16)),LensObject.general(shape,x=20)),settings=replace(Project().settings,dx=.25))
                scene=compile_project(p);cpu=WaveSimulator2D.from_scene(scene,device='cpu');cpu.step(192)
                row={'shape':shape,'steps':192}
                if 'mps' in backends:
                    mps=WaveSimulator2D.from_scene(scene,device='mps');mps.step(192)
                    row['cpu_mps_relative_l2']=float(np.linalg.norm(cpu.snapshot()-mps.snapshot())/np.linalg.norm(cpu.snapshot()))
                    assert row['cpu_mps_relative_l2']<=1e-3
                result.append(row)
            return result
        w.mask_tools.queue.submit(compare,lambda r:comparisons.append(r));wait(lambda:bool(comparisons),60);assert not comparisons[0].error,comparisons[0].error
        result={'passed':True,'application_version':__version__,'engine_version':engine_version,'platform':platform.platform(),
                'qt_platform':app.platformName(),'native':app.platformName()=='cocoa','backends':backends,'cases':cases,'comparisons':comparisons[0].value,
                'source_sha256':source_hashes,'sources_unchanged_during_run':hashes()==source_hashes,
                'scope':'Programmatic dialogs/viewport/editor/worker, all five lens forms, legacy unchanged, references/exports/offline reopen. Backend consistency only; no independent optics, human/AX, maximum-resource or bundle acceptance.'}
        result['passed']=result['sources_unchanged_during_run'];(output/'lens-workflow-results.json').write_text(json.dumps(result,indent=2)+'\n')
        print(json.dumps({k:v for k,v in result.items() if k not in ('cases','source_sha256')},indent=2))
    finally:w.lifecycle.dirty=False;w.close();app.processEvents()
    return 0 if result['passed'] else 1
