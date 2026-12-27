"""Programmatic real-widget mask workflow; native Cocoa when not offscreen.

This is not human/accessibility, maximum-resource or distribution acceptance.
"""
from dataclasses import replace
import hashlib,json,os,platform,sys,time
from pathlib import Path
import numpy as np
import torch


def run_mask_workflow(output):
    output=Path(output).resolve();output.mkdir(parents=True,exist_ok=True)
    os.environ['WAVESTUDIO_RECOVERY_DIR']=str(output/'recovery'/str(os.getpid()))
    (output/'workflow.pid').write_text(str(os.getpid())+'\n')
    torch.set_num_threads(1)
    from PySide6.QtCore import Qt,QPointF,QTimer
    from PySide6.QtGui import QImage,QKeySequence
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from .ui.editor import MainWindow
    from .ui.mask_dialogs import ImageImportDialog,MaskDialog
    from .ui.masks import append_mask
    from .domain.project import Project,SourceObject,RasterMaskObject,DetectorObject
    from .domain.assets import MaskAsset
    from .persistence.projects import save,load,encode
    from .simulation.compiler import compile_project
    from wave_sim2d.wave_simulation import WaveSimulator2D
    from wave_sim2d import __version__ as engine_version
    import wave_sim2d
    from . import __version__
    app=QApplication.instance() or QApplication(sys.argv[:1]);app.setStyle('Fusion')
    app.setApplicationName('Wave Studio mask workflow');w=MainWindow();w.show();w.activateWindow();w.raise_()
    root=Path(__file__).resolve().parents[2];engine_root=Path(wave_sim2d.__file__).resolve().parents[1]
    source_files=sorted((root/'src').rglob('*.py'))+sorted((engine_root/'wave_sim2d').glob('*.py'))+[root/'pyproject.toml',engine_root/'pyproject.toml']
    def hashes():
        return {str(p.relative_to(root.parent) if p.is_relative_to(root.parent) else p):hashlib.sha256(p.read_bytes()).hexdigest() for p in source_files}
    source_hashes=hashes()
    def wait(predicate,seconds=20):
        timeout=QTimer();timeout.setSingleShot(True)
        def release_modal():
            modal=app.activeModalWidget()
            if modal and hasattr(modal,'reject'):modal.reject()
        timeout.timeout.connect(release_modal);timeout.start(seconds*1000)
        end=time.monotonic()+seconds
        while not predicate() and time.monotonic()<end:app.processEvents();time.sleep(.005)
        timeout.stop()
        if not predicate():raise AssertionError('Mask workflow timed out: '+w.message.text())
    def settled():wait(lambda:not w.mask_tools.busy)
    def point(x,y):return w.plot.mapFromScene(w.plot.getViewBox().mapViewToScene(QPointF(x,y)))
    def drag(start,end):
        viewport=w.plot.viewport();viewport.setFocus();app.processEvents()
        QTest.mousePress(viewport,Qt.MouseButton.LeftButton,pos=point(*start));QTest.mouseMove(viewport,point(*end),20)
        QTest.mouseRelease(viewport,Qt.MouseButton.LeftButton,pos=point(*end));settled();app.processEvents()
    try:
        base=Project(name='Painted aperture',objects=(SourceObject(start=(8.,16.)),),
                     detectors=(DetectorObject(start=(27,8),end=(27,24),samples=65,settling=28,window=8),),compute_mode='Performance')
        w.replace_project(base);app.processEvents()
        # Dedicated native layer dialog fixes physical size and canonical resolution.
        dialog=MaskDialog(base,parent=w);dialog.show();app.processEvents()
        dialog.boxes['x'].setValue(20);dialog.boxes['y'].setValue(16);dialog.lock.setChecked(False)
        dialog.boxes['width'].setValue(2);dialog.boxes['height'].setValue(32)
        dialog.boxes['pixel_width'].setValue(4);dialog.boxes['pixel_height'].setValue(64);dialog.name.setText('Painted double slit')
        dialog.apply();assert dialog.result_object is not None
        mask=dialog.result_object;asset=dialog.result_asset
        w.mask_tools.prepare(append_mask(base,mask,asset),selected=mask.id);settled()
        w.activateWindow();w.raise_();app.processEvents()
        w.mask_tools.mode.setCurrentText('Paint');w.mask_tools.diameter.setValue(4.)
        drag((20,.25),(20,31.75))
        assert w.project.assets[0].to_array().all()
        w.mask_tools.mode.setCurrentText('Erase');w.mask_tools.diameter.setValue(1.5)
        drag((18,12.5),(22,12.5));drag((18,19.5),(22,19.5))
        painted=w.project;painted_scene=w.scene;painted_asset=next(a for a in painted.assets if a.digest==painted.objects[-1].asset_hash)
        pixels=painted_asset.to_array();assert pixels.any() and (~pixels).any()
        assert not w.scene.resolution_errors
        entries=len(w.history.undo_stack);identity=w.lifecycle.identity
        assert entries==4  # new layer, paint, erase, erase
        viewport=w.plot.viewport();QTest.mousePress(viewport,Qt.MouseButton.LeftButton,pos=point(20,6));QTest.mouseMove(viewport,point(20,8),20)
        QTest.keyClick(viewport,Qt.Key.Key_Escape);QTest.mouseRelease(viewport,Qt.MouseButton.LeftButton,pos=point(20,8));app.processEvents()
        assert w.project is painted and w.lifecycle.identity==identity and len(w.history.undo_stack)==entries
        assert w.run_button.isEnabled()
        w.mask_tools.mode.setCurrentText('Select')
        QTest.keySequence(w,QKeySequence(QKeySequence.StandardKey.Undo));settled()
        assert w.project!=painted
        QTest.keySequence(w,QKeySequence(QKeySequence.StandardKey.Redo));settled();assert w.project==painted
        w.run_simulation();wait(lambda:w.frame is not None and w.frame.steps>=640)
        w.pause_simulation();wait(lambda:w.frame is not None and w.frame.paused)
        assert np.max(np.abs(w.frame.field[:,210:]))>0
        w.grab().save(str(output/'painted-editor.png'));save(output/'painted.wave.json',w.project)
        # Same canonical bits, imported via the actual native preview dialog.
        source=output/'original-aperture.png';rgba=np.full((*pixels.shape,4),255,dtype=np.uint8);rgba[pixels,:3]=0
        image=QImage(rgba.data,rgba.shape[1],rgba.shape[0],rgba.strides[0],QImage.Format.Format_RGBA8888).copy();assert image.save(str(source),'PNG')
        imported_base=replace(base,id='imported-experiment',name='Imported aperture')
        w.replace_project(imported_base);app.processEvents()
        import_dialog=ImageImportDialog(imported_base,w.mask_tools.queue,w);import_dialog.show();import_dialog.load_path(source)
        wait(lambda:import_dialog.converted is not None)
        import_dialog.boxes['x'].setValue(20);import_dialog.boxes['y'].setValue(16)
        import_dialog.boxes['height'].setValue(32);import_dialog.boxes['width'].setValue(2)
        app.processEvents();import_dialog.grab().save(str(output/'import-preview.png'))
        import_dialog.apply();assert import_dialog.result_asset.digest==painted_asset.digest
        imported=append_mask(imported_base,import_dialog.result_object,import_dialog.result_asset)
        w.mask_tools.prepare(imported,selected=import_dialog.result_object.id);settled()
        np.testing.assert_array_equal(w.scene.walls,painted_scene.walls)
        w.path=output/'imported.wave.json';assert w.save_project();source.unlink()
        before_open=w.project
        w.mask_tools.open_file(output/'imported.wave.json');settled()
        assert not source.exists() and w.project.assets[0].digest==painted_asset.digest and w.project is not before_open
        w.run_simulation();wait(lambda:w.frame is not None and w.frame.steps>=640);w.pause_simulation();wait(lambda:w.frame.paused)
        w.grab().save(str(output/'imported-reopened.png'))
        # Numerical comparison also stays off the GUI event loop.
        comparisons=[]
        def compare(cancel):
            a=WaveSimulator2D.from_scene(painted_scene,device='cpu');b=WaveSimulator2D.from_scene(compile_project(imported),device='cpu')
            a.step(360);b.step(360);np.testing.assert_array_equal(a.snapshot(),b.snapshot())
            backend={'cpu_identical':True,'steps':360,'mps_available':torch.backends.mps.is_available()}
            if backend['mps_available']:
                m=WaveSimulator2D.from_scene(painted_scene,device='mps');m.step(360)
                error=float(np.linalg.norm(a.snapshot()-m.snapshot())/np.linalg.norm(a.snapshot()))
                backend['cpu_mps_relative_l2']=error;assert error<=1e-3
            return backend
        w.mask_tools.queue.submit(compare,lambda r:comparisons.append(r));wait(lambda:bool(comparisons))
        assert not comparisons[0].error,comparisons[0].error
        result={'passed':True,'application_version':__version__,'engine_version':engine_version,
                'platform':platform.platform(),'qt_platform':app.platformName(),'native':app.platformName()=='cocoa',
                'scope':'Programmatic native widgets/real viewport input; no human/AX, bundle or maximum-resource acceptance.',
                'checks':['physical layer dialog','actual paint/erase drags','one drag per undo entry','Escape preserves identity',
                          'native undo/redo shortcuts','Run/Pause and transmitted field','binary import preview',
                          'identical canonical assets and prepared arrays','original PNG removed','offline save/reopen/run',
                          'CPU identical fields'],'mask_hash':painted_asset.digest,'mask_pixels':[4,64],
                'comparison':comparisons[0].value}
        result['source_sha256']=source_hashes;result['sources_unchanged_during_run']=hashes()==source_hashes
        result['passed']=result['sources_unchanged_during_run']
        (output/'mask-workflow-results.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
    finally:w.lifecycle.dirty=False;w.close();app.processEvents()
    return 0 if result['passed'] else 1
