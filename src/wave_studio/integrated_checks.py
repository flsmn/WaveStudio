"""Integrated packaged-example editor workflow; no optical/performance certificate."""
from copy import deepcopy
from dataclasses import replace
import json,os,platform,sys,time,traceback
from pathlib import Path
import numpy as np
import torch
from .validation_support import runtime_hashes,write_report


def run_integrated_workflow(output):
    output=Path(output).resolve();output.mkdir(parents=True,exist_ok=True)
    os.environ['WAVESTUDIO_RECOVERY_DIR']=str(output/'recovery'/str(os.getpid()));torch.set_num_threads(1)
    from PySide6.QtCore import Qt,QPointF
    from PySide6.QtGui import QImage
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from .ui.editor import MainWindow
    from .examples import EXAMPLES,example
    from .domain.project import SourceObject,RasterMaskObject
    from .persistence.projects import encode,decode
    from .persistence.exports import export_csv
    from .simulation.compiler import compile_project
    from .simulation.lifecycle import State
    from wave_sim2d.wave_simulation import WaveSimulator2D
    from wave_sim2d import __version__ as engine_version
    from . import __version__
    app=QApplication.instance() or QApplication(sys.argv[:1]);app.setStyle('Fusion')
    w=MainWindow();w.resize(1180,820);w.show();w.activateWindow();w.raise_()
    identity=runtime_hashes();result={'passed':False,'application_version':__version__,'engine_version':engine_version,'platform':platform.platform(),
        'qt_platform':app.platformName(),'native':app.platformName()=='cocoa','cases':[],'source_sha256':identity,
        'scope':'Programmatic packaged-example widgets/editor/worker, references/exports/offline reopen; matched CPU/MPS only. Event-pump workflow is not GUI latency, independent physics, human/AX or bundle acceptance.'}
    def wait(predicate,seconds=40):
        end=time.monotonic()+seconds
        while not predicate() and time.monotonic()<end:app.processEvents();time.sleep(.003)
        assert predicate(),'Integrated workflow timed out: '+w.message.text()
    def settled():wait(lambda:not w.mask_tools.busy)
    def pause():w.pause_simulation();wait(lambda:w.frame is not None and w.frame.paused)
    def point(x,y):return w.plot.mapFromScene(w.plot.getViewBox().mapViewToScene(QPointF(x,y)))
    try:
        # Exercise the actual Qt image plugins and embedded mask codec offline.
        from .persistence.image_import import inspect_image, decode_image, threshold_mask
        from .domain.assets import MaskAsset
        decoder_checks = []
        for extension, fmt in [('png', 'PNG'), ('jpg', 'JPEG')]:
            image_path = output / ('decoder-fixture.' + extension)
            image = QImage(32, 32, QImage.Format.Format_RGB32)
            image.fill(0xffffffff)
            for y in range(32):
                for x in range(16):
                    image.setPixel(x, y, 0xff000000)
            assert image.save(str(image_path), fmt)
            info = inspect_image(image_path)
            planes = decode_image(info, 32, 32)
            asset = threshold_mask(planes)
            mask = asset.to_array()
            assert mask[:, :12].all() and not mask[:, 20:].any()
            assert MaskAsset.from_array(mask).digest == asset.digest
            image_path.unlink()
            decoder_checks.append({'format': fmt, 'mask_sha256': asset.digest,
                                   'original_removed': not image_path.exists()})
        result['image_decoder_checks'] = decoder_checks
        new=[i for i in EXAMPLES if i.category!='Classic'];backends=['cpu']+(['mps'] if torch.backends.mps.is_available() else [])
        result['backends']=backends
        # Actual catalog/menu path is used, including asynchronous decode/compile.
        for backend in backends:
            for item in new:
                result['active_case']=f'{backend}-{item.slug}'
                w.lifecycle.dirty=False;w.open_example(item.name);settled();original=w.project
                assert w.path is None and w.project.name==item.name and not w.lifecycle.dirty
                w.commit(replace(w.project,settings=replace(w.project.settings,device=backend),compute_mode='Performance',
                                 display=replace(w.project.display,secondary_visible=True)));settled()
                w.run_simulation();wait(lambda:w.frame is not None and w.frame.time>=item.observe_until+.125);pause()
                run=w.lifecycle.identity;frame=w.frame;det=w.project.detectors[0];profile=w.profiles[det.id]
                assert profile['status']=='complete' and np.max(abs(frame.field))>0
                if item.category=='Pulses':assert all(s=='Finished' for s in frame.source_states)
                steps=frame.steps;w.step_simulation();wait(lambda:w.frame.steps==steps+1)
                w.run_simulation();wait(lambda:w.frame.steps>steps+1);pause();assert w.lifecycle.identity==run
                w.hold_reference();held=deepcopy(w.project.references[-1]);stem=f'{backend}-{item.slug}'
                export_csv(output/f'{stem}.csv',held,assets=w.project.assets);w.write_png(output/f'{stem}.png')
                csv=json.loads((output/f'{stem}.csv').read_text().splitlines()[1].removeprefix('# metadata: '))
                png=json.loads(QImage(str(output/f'{stem}.png')).text('wave-studio-metadata'))
                assert csv['metadata']['source_timing']==held['metadata']['source_timing']
                assert csv['measurement_definition']==held['measurement_definition']
                assert png['measurement_windows'][det.id]['window_end']==det.settling+det.window
                if backend=='cpu' and item.slug in ('painted-aperture','pulse-gaussian','lens-biconcave'):
                    w.grab().save(str(output/f'{item.slug}-editor.png'))
                if item.slug=='painted-aperture':
                    mask=next(o for o in w.project.objects if isinstance(o,RasterMaskObject));old_hash=mask.asset_hash
                    w.select_object(mask.id);w.mask_tools.mode.setCurrentText('Erase');w.mask_tools.diameter.setValue(.8)
                    # Selection/tool hints can relayout the docks. Settle native
                    # layout before mapping physical coordinates to the viewport.
                    app.processEvents();QTest.qWait(50)
                    viewport=w.plot.viewport();viewport.setFocus();QTest.mouseMove(viewport,point(22,24),20)
                    QTest.mousePress(viewport,Qt.MouseButton.LeftButton,pos=point(22,24))
                    assert w.mask_tools.stroke is not None,'Viewport did not begin the mask stroke: '+w.message.text()
                    QTest.mouseMove(viewport,point(26,24),40);QTest.mouseRelease(viewport,Qt.MouseButton.LeftButton,pos=point(26,24));app.processEvents();settled()
                    mask=next(o for o in w.project.objects if isinstance(o,RasterMaskObject))
                    assert mask.asset_hash!=old_hash and old_hash in {a.digest for a in w.project.assets},'Mask erase failed: '+w.message.text()
                    assert w.project.references[-1]==held and w.lifecycle.state==State.CHANGED and w.frame is None
                    w.undo();settled();w.redo();settled();assert w.project.references[-1]==held
                    w.mask_tools.mode.setCurrentText('Select')
                else:
                    source=next(o for o in w.project.objects if isinstance(o,SourceObject))
                    w.commit(w.candidate_object(replace(source,amplitude=source.amplitude*.9)));settled()
                    assert w.project.references[-1]==held and w.frame is None and w.lifecycle.state==State.CHANGED
                w.path=output/f'{stem}.wave.json';assert w.save_project();saved=w.project
                assert decode(encode(saved))==saved
                w.mask_tools.open_file(w.path);settled();assert w.project==saved and w.project.references[-1]==held
                w.run_simulation();pause();assert w.frame.time==0 and w.lifecycle.identity!=run
                w.reset_simulation();wait(lambda:w.worker.reset_completed(w.lifecycle.identity))
                result['cases'].append({'name':item.name,'slug':item.slug,'backend':backend,'passed':True,'grid':list(w.scene.grid.shape),
                    'source_buffer_bytes':w.scene.source_buffer_bytes,'window':[det.settling,det.settling+det.window],
                    'example_id':original.id,'frozen_reference_preserved':True})
                print('PASS',stem,flush=True)
        compared=[]
        def compare(cancel):
            rows=[]
            for item in new:
                scene=compile_project(example(item.name));cpu=WaveSimulator2D.from_scene(scene,device='cpu');cpu.step(640)
                row={'slug':item.slug,'steps':640,'time':cpu.t,'statuses':list(cpu.source_statuses())}
                if 'mps' in backends:
                    mps=WaveSimulator2D.from_scene(scene,device='mps');mps.step(640)
                    row['cpu_mps_l2']=float(np.linalg.norm(cpu.snapshot()-mps.snapshot())/np.linalg.norm(cpu.snapshot()))
                    assert row['cpu_mps_l2']<=1e-3 and mps.source_statuses()==cpu.source_statuses()
                rows.append(row)
            return rows
        w.mask_tools.queue.submit(compare,lambda r:compared.append(r));wait(lambda:bool(compared),180)
        assert not compared[0].error,compared[0].error
        result.update(comparisons=compared[0].value,source_sha256=identity,sources_unchanged_during_run=runtime_hashes()==identity)
        result['passed']=result['sources_unchanged_during_run']
    except Exception as error:result.update(error=str(error) or type(error).__name__,traceback=traceback.format_exc())
    finally:w.lifecycle.dirty=False;w.close();app.processEvents()
    write_report(output/'integrated-workflow-results.json',result)
    print(json.dumps({k:v for k,v in result.items() if k not in ('cases','source_sha256')},indent=2))
    return 0 if result['passed'] else 1
