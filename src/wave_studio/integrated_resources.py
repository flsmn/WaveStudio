"""Opt-in native A02-06 resource exercise using Qt's production event loop."""
from dataclasses import dataclass,replace
from pathlib import Path
from threading import Event
import hashlib,json,os,platform,subprocess,sys,time
import numpy as np
import torch
from .validation_support import runtime_hashes,memory_sample,write_report


@dataclass
class Until:
    predicate: object
    timeout: float = 40.


def run_integrated_resources(output):
    from PySide6.QtCore import QTimer,Qt,QPointF
    from PySide6.QtGui import QImage
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from .ui.editor import MainWindow
    from .ui.mask_dialogs import ImageImportDialog
    from .ui.masks import append_mask
    from .domain.assets import MaskAsset,HISTORY_MASK_BYTES
    from .domain.project import Project,SourceObject,LensObject,RasterMaskObject,DetectorObject
    from .domain.profiles import SourceTime
    from .domain.history import History
    from .persistence.projects import encode,decode
    from .domain.resources import project_buffer_bytes
    from . import __version__
    from wave_sim2d import __version__ as engine_version
    if not torch.backends.mps.is_available():raise RuntimeError('Actual native MPS hardware is required for integrated resource acceptance.')
    torch.set_num_threads(1);output=Path(output).resolve();output.mkdir(parents=True,exist_ok=True)
    os.environ['WAVESTUDIO_RECOVERY_DIR']=str(output/'recovery'/str(os.getpid()))
    policy_path=Path(__file__).resolve().parents[2]/'validation/plans/v02-integrated-v1.json'
    policy=json.loads(policy_path.read_text());limits=policy['resources'];identity=runtime_hashes()
    app=QApplication.instance() or QApplication(sys.argv[:1]);app.setStyle('Fusion');app.setApplicationName('Wave Studio integrated resources')
    if app.platformName()!='cocoa':raise RuntimeError('Integrated resource acceptance requires native Cocoa.')
    # Fixture generation is outside the timed editor phases, and is reported.
    began=time.monotonic();png=output/'max-original.png'
    image=QImage(limits['source_axis'],limits['source_axis'],QImage.Format.Format_RGBA8888);image.fill(Qt.GlobalColor.black)
    assert image.save(str(png),'PNG');del image
    report={'passed':False,'application_version':__version__,'engine_version':engine_version,'platform':platform.platform(),
        'qt_platform':app.platformName(),'event_loop':'native Qt exec','policy':policy['id'],'policy_sha256':hashlib.sha256(policy_path.read_bytes()).hexdigest(),
        'source_sha256':identity,'fixture_generation_seconds':time.monotonic()-began,'measurements':{},'handlers':[],'pause_ms':[],
        'scope':policy['resource_scope'],'memory_note':'RSS and MPS driver/current allocations overlap on unified memory and are not summed. Peak RSS does not measure post-release current RSS.'}
    report['power_context']=subprocess.run(['/usr/bin/pmset','-g','batt'],capture_output=True,text=True).stdout
    report['thermal_context']=subprocess.run(['/usr/bin/pmset','-g','therm'],capture_output=True,text=True).stdout
    report['hardware']={'cpu':subprocess.check_output(['/usr/sbin/sysctl','-n','machdep.cpu.brand_string'],text=True).strip(),'memory_bytes':int(subprocess.check_output(['/usr/sbin/sysctl','-n','hw.memsize'],text=True))}
    report['system_swap_before']=subprocess.check_output(['/usr/sbin/sysctl','vm.swapusage'],text=True).strip()
    w=MainWindow();w.resize(1320,860);w.show();w.activateWindow();w.raise_()
    phase='startup';phase_started=time.monotonic();gaps=[];last_beat=time.monotonic();wait_started=None;waiting=None;closed=False;import_dialog=None
    def stage(name):
        nonlocal phase,phase_started,gaps,last_beat
        report['measurements'][phase]={'elapsed_seconds':time.monotonic()-phase_started,'gui_max_gap_ms':max(gaps,default=0),**memory_sample()}
        phase=name;phase_started=time.monotonic();gaps=[];last_beat=phase_started;print('PHASE',name,flush=True)
    def handler(name,fn):
        t=time.monotonic();value=fn();report['handlers'].append({'name':name,'ms':(time.monotonic()-t)*1000});return value
    def delay(seconds):
        end=time.monotonic()+seconds;return Until(lambda:time.monotonic()>=end,seconds+2)
    def settled():return Until(lambda:not w.mask_tools.busy)
    def pause():
        t=time.monotonic();handler('pause',w.pause_simulation)
        yield Until(lambda:w.frame is not None and w.frame.paused,2)
        report['pause_ms'].append((time.monotonic()-t)*1000)
    def observe(label):
        stage(label);first=w.frame.steps if w.frame else 0;t=time.monotonic()
        yield delay(limits['observe_seconds'])
        report.setdefault('rates',{})[label]={'steps_per_second':((w.frame.steps if w.frame else first)-first)/(time.monotonic()-t),
                                             'last_steps':w.frame.steps if w.frame else None,'backend':w.frame.backend if w.frame else None}
    def sample_history():
        assert len(w.history.undo_stack)+len(w.history.redo_stack)<=limits['history_transactions']
        assert w.history.mask_bytes<=limits['history_bytes']
    def point(x,y):return w.plot.mapFromScene(w.plot.getViewBox().mapViewToScene(QPointF(x,y)))
    def workflow():
        nonlocal import_dialog,closed
        stage('initial_scene_preparation')
        source=SourceObject(start=(6,16),profile='gaussian',wavelength=1,waist_radius=2,time=SourceTime('pulse',8,16))
        core=Project(name='Integrated resource scene',settings=replace(Project().settings,dx=32/limits['grid_axis'],device='mps'),
                     objects=(source,LensObject.general('plano_convex',x=20)),detectors=(DetectorObject(start=(25,12),end=(25,20),settling=2,window=4),))
        w.replace_project(core);report['grid']=list(w.scene.grid.shape);report['baseline']=memory_sample()
        stage('initial_run');t=time.monotonic();handler('run',w.run_simulation)
        yield Until(lambda:w.frame is not None and w.frame.steps>0,limits['first_frame_seconds'])
        report['first_frame_seconds']=time.monotonic()-t
        yield delay(limits['warmup_seconds']);yield from observe('one_view_economical')
        before=w.project;run=w.lifecycle.identity
        assert not w.commit(w.candidate_object(replace(source,amplitude=.9)))
        assert w.project is before and w.lifecycle.identity==run;report['running_source_edit_rejected']=True
        yield from pause()
        stage('maximum_decode_with_paused_solver')
        import_dialog=ImageImportDialog(w.project,w.mask_tools.queue,w);import_dialog.setModal(True);import_dialog.show()
        import_dialog.resize_image.setChecked(True);import_dialog.lock.setChecked(False);import_dialog.mode.setCurrentText('Material')
        for key,value in {'pixel_width':2048,'pixel_height':2048,'x':22,'y':16,'width':8,'height':8}.items():import_dialog.boxes[key].setValue(value)
        import_dialog.load_path(png);yield Until(lambda:import_dialog.converted is not None)
        info=import_dialog.info;asset=import_dialog.converted
        reserved=2*len(info.data)+info.width*info.height*info.bytes_per_pixel+asset.width*asset.height*10+22*1024**2
        report['decode']={'source_axis':info.width,'canonical_axis':asset.width,'working_reservation_bytes':reserved,'paused_solver_reservation':list(w.worker.resource_reservation()),**memory_sample()}
        assert info.width==4096 and asset.width==2048 and reserved<=limits['working_bytes']
        handler('confirm_max_import',import_dialog.apply);assert import_dialog.result_object is not None
        candidate=append_mask(w.project,import_dialog.result_object,import_dialog.result_asset);import_dialog.deleteLater();import_dialog=None
        w.mask_tools.prepare(candidate);yield settled()
        w.path=output/'max-import.wave.json';assert w.save_project();png.unlink();w.mask_tools.open_file(w.path);yield settled()
        assert not png.exists() and w.project.assets[0].width==2048;report['maximum_import_offline_reopen']=True
        stage('aggregate_16m_preparation')
        assets=[];masks=[]
        for i in range(4):
            pixels=np.zeros((2000,2000),dtype=bool);pixels[400+20*i:1600,400:1600]=True
            asset=MaskAsset.from_array(pixels);assets.append(asset)
            masks.append(RasterMaskObject(name=f'Aggregate material {i+1}',asset_hash=asset.digest,x=20+i,y=16,width=8,height=8,mode='material',refractive_index=1.1+.05*i))
        del pixels
        combined=replace(core,objects=(source,*masks,core.objects[-1]),assets=tuple(assets),display=replace(core.display,secondary_visible=True))
        w.mask_tools.prepare(combined);yield settled();report['aggregate_pixels']=sum(a.width*a.height for a in w.project.assets)
        assert report['aggregate_pixels']==limits['aggregate_pixels'];assert decode(encode(w.project))==w.project
        report['numerical_estimate_bytes']=project_buffer_bytes(w.project,w.scene.grid.nx,w.scene.grid.ny)+w.scene.source_buffer_bytes
        assert w.project.settings.buffer_limit_mib==512 and report['numerical_estimate_bytes']<=512*1024**2
        handler('run',w.run_simulation);yield Until(lambda:w.frame is not None and w.frame.steps>0,10)
        yield delay(limits['warmup_seconds']);yield from observe('two_views_economical')
        handler('mode',lambda:w.mode_combo.setCurrentText('Performance'));yield delay(limits['warmup_seconds']);yield from observe('two_views_performance')
        yield from pause();steps=w.frame.steps;run=w.lifecycle.identity;yield delay(.3);assert w.frame.steps==steps
        handler('step',w.step_simulation);yield Until(lambda:w.frame.steps==steps+1,2);assert w.lifecycle.identity==run
        for _ in range(5):
            previous=w.frame.steps;handler('resume',w.run_simulation);yield Until(lambda:w.frame.steps>previous and not w.frame.paused,2)
            yield delay(.1);yield from pause();assert w.lifecycle.identity==run
        report['pause_step_resume_preserved_clock']=True
        stage('paint_history_140_transactions');mask=masks[0];w.select_object(mask.id);w.mask_tools.diameter.setValue(.15)
        for i in range(limits['paint_transactions']):
            before=len(w.history.undo_stack);before_project=w.project
            w.mask_tools.mode.setCurrentText('Erase' if i%2 else 'Paint')
            if i<2:
                viewport=w.plot.viewport();QTest.mousePress(viewport,Qt.MouseButton.LeftButton,pos=point(16.4,12.4))
                QTest.mouseMove(viewport,point(18.4,12.4),30);QTest.mouseRelease(viewport,Qt.MouseButton.LeftButton,pos=point(18.4,12.4))
            else:
                assert w.mask_tools.begin_stroke((16.4,12.4));w.mask_tools.move_stroke((18.4,12.4));w.mask_tools.end_stroke()
            yield settled();assert w.project is not before_project;sample_history()
            if i%20==19:print('PAINT',i+1,flush=True)
        report['paint_transactions']=limits['paint_transactions'];report['history']={'undo':len(w.history.undo_stack),'redo':len(w.history.redo_stack),'mask_bytes':w.history.mask_bytes}
        assert len(w.history.undo_stack)==100;w.mask_tools.mode.setCurrentText('Select')
        handler('run_after_history',w.run_simulation);yield Until(lambda:w.frame is not None and w.frame.steps>0,10)
        yield delay(limits['warmup_seconds']);yield from observe('two_views_with_retained_history');yield from pause()
        stage('frozen_asset_budget_rejection');w.hold_reference();assert w.project.references
        yield delay(.1);before=w.project;scene=w.scene;frame=w.frame;run=w.lifecycle.identity;history=len(w.history.undo_stack)
        w.select_object(mask.id);w.mask_tools.mode.setCurrentText('Paint');assert w.mask_tools.begin_stroke((16.4,12.4));w.mask_tools.end_stroke()
        assert not w.mask_tools.busy and w.project is before and w.scene is scene and w.frame is frame and w.lifecycle.identity==run
        assert len(w.history.undo_stack)==history and '16,000,000' in w.message.text()
        report['frozen_asset_budget_rejection_preserves_run']=True;w.mask_tools.mode.setCurrentText('Select')
        stage('history_64m_byte_eviction')
        history_kernel=History();last=combined
        for i in range(40):
            fresh=tuple(MaskAsset(2000,2000,bytes([i+1,j])+bytes(499998)) for j in range(4))
            objects=(source,*(replace(m,asset_hash=a.digest) for m,a in zip(masks,fresh)),core.objects[-1])
            current=replace(core,objects=objects,assets=fresh);current.validate();history_kernel.push(last,current);last=current
            assert history_kernel.mask_bytes<=HISTORY_MASK_BYTES
            yield delay(.001)
        report['history_byte_eviction']={'transactions':len(history_kernel.undo_stack),'bytes':history_kernel.mask_bytes,'limit':HISTORY_MASK_BYTES,'scope':'Separate real History kernel with four changed large layers per transaction; not a UI bulk-paint feature.'}
        assert len(history_kernel.undo_stack)<40;del history_kernel,last,current,fresh
        stage('paused_source_edit')
        old_reference=w.project.references;w.commit(w.candidate_object(replace(source,amplitude=.9)));yield settled()
        assert w.frame is None and not w.lifecycle.run_id and w.project.references==old_reference
        report['paused_source_edit_requires_manual_run']=True
        stage('bounded_preparation_queue');received=[];executed=[];started=Event();release=Event()
        def slow(cancel):started.set();release.wait(3);executed.append('active');return 'active'
        q=w.mask_tools.queue;q.submit(slow,lambda r:received.append(r.value));yield Until(started.is_set)
        q.submit(lambda cancel:executed.append('superseded'),lambda r:received.append('superseded'))
        q.submit(lambda cancel:'latest',lambda r:received.append(r.value))
        with q.thread.condition:report['queue_peak']={'active':int(q.thread.active is not None),'pending':int(q.thread.pending is not None)}
        release.set();yield Until(lambda:received==['latest']);assert executed==['active']
        # Start an actual expensive candidate, then cancel and replace its project.
        w.reset_simulation();candidate=replace(w.project,objects=w.project.objects+(LensObject.general('meniscus',x=26,y=24,aperture=4),))
        import wave_studio.ui.masks as masks_module
        real_compile=masks_module.compile_project;compile_started=Event();compile_release=Event()
        def delayed_compile(project,**kw):
            if project.objects==candidate.objects:compile_started.set();compile_release.wait(3)
            return real_compile(project,**kw)
        masks_module.compile_project=delayed_compile
        try:
            w.commit(candidate);yield Until(compile_started.is_set)
            report['actual_candidate_active_at_cancel']=w.mask_tools.queue.thread.active is not None
            handler('cancel_preparation',w.mask_tools.cancel);w.lifecycle.dirty=False;w.open_example('Uniform beam');compile_release.set();yield settled()
        finally:compile_release.set();masks_module.compile_project=real_compile
        assert w.project.id=='v02-uniform-beam' and not w.history.undo_stack;report['cancel_and_switch_drop_stale_candidate']=True
        report['cancellation_barrier']='Controlled pre-compile barrier only in cancellation phase; actual cancelled compile finishes and its prepared arrays are discarded.'
        stage('reset_release');handler('run',w.run_simulation);yield Until(lambda:w.frame is not None and w.frame.steps>0,10)
        yield delay(.3);t=time.monotonic();handler('reset',w.reset_simulation);yield Until(lambda:w.worker.reset_completed(w.lifecycle.identity),2)
        report['reset_release_ms']=(time.monotonic()-t)*1000;assert w.worker.resource_reservation()==(0,0)
        report['released_memory']=memory_sample()
        stage('active_shutdown');handler('run',w.run_simulation);yield Until(lambda:w.frame is not None and w.frame.steps>0,10)
        t=time.monotonic();w.lifecycle.dirty=False;w.close();report['shutdown_ms']=(time.monotonic()-t)*1000;closed=True
        assert not w.worker.isRunning();report['worker_stopped']=True
    generator=workflow()
    def finish(error=None):
        nonlocal closed
        timer.stop()
        if import_dialog:import_dialog.reject()
        if not closed:w.lifecycle.dirty=False;w.close();closed=True
        report['measurements'][phase]={'elapsed_seconds':time.monotonic()-phase_started,'gui_max_gap_ms':max(gaps,default=0),**memory_sample()}
        if error:report['error']=str(error)
        measured=[v for k,v in report['measurements'].items() if k not in ('startup','initial_scene_preparation','initial_run')]
        report['gates']={'completed':error is None,'gui_gaps':all(v['gui_max_gap_ms']<limits['gui_gap_ms'] for v in measured),
            'pause':bool(report['pause_ms']) and max(report['pause_ms'])<limits['pause_ms'],
            'handlers':all(v['ms']<limits['handler_ms'] for v in report['handlers']),
            'first_frame':report.get('first_frame_seconds',float('inf'))<limits['first_frame_seconds'],
            'rss':all(v['rss_peak_bytes']<limits['rss_peak_bytes'] for v in measured),
            'mps_driver':all(v.get('mps_driver_bytes',0)<limits['mps_driver_bytes'] for v in measured),
            'reset_release':report.get('reset_release_ms',float('inf'))<limits['reset_release_ms'],
            'shutdown':report.get('shutdown_ms',float('inf'))<limits['shutdown_ms']}
        report['sources_unchanged_during_run']=runtime_hashes()==identity;report['passed']=all(report['gates'].values()) and report['sources_unchanged_during_run']
        report['system_swap_after']=subprocess.check_output(['/usr/sbin/sysctl','vm.swapusage'],text=True).strip()
        write_report(output/'integrated-resource-results.json',report);print(json.dumps({'passed':report['passed'],'gates':report['gates'],'error':report.get('error')},indent=2),flush=True)
        app.quit()
    def tick():
        nonlocal last_beat,waiting,wait_started
        now=time.monotonic();gaps.append((now-last_beat)*1000);last_beat=now
        try:
            if waiting:
                if not waiting.predicate():
                    if now-wait_started>waiting.timeout:raise AssertionError('Timed out in '+phase+': '+w.message.text())
                    return
                waiting=None
            waiting=next(generator);wait_started=time.monotonic()
        except StopIteration:finish()
        except Exception as error:finish(error)
    timer=QTimer();timer.setInterval(10);timer.timeout.connect(tick);timer.start();app.exec()
    return 0 if report['passed'] else 1
