"""Physical paint transactions, decoder bounds and asynchronous editor delivery."""
from dataclasses import replace
import math,os,struct,time
from threading import Event
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import numpy as np
import pytest
from PySide6.QtCore import Qt,QPoint,QBuffer,QByteArray,QIODevice
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QDialogButtonBox
from wave_studio.domain.assets import MaskAsset
from wave_studio.domain.project import Project,SourceObject,RasterMaskObject
from wave_studio.domain.painting import MaskStroke
from wave_studio.persistence.image_import import inspect_image,decode_image,threshold_mask,ImagePlanes
from wave_studio.persistence.projects import encode,decode,save,load
from wave_studio.simulation.compiler import compile_project
from wave_studio.simulation.preparation import PreparationQueue
from wave_studio.ui.editor import MainWindow
from wave_studio.ui.mask_dialogs import ImageImportDialog,MaskDialog


def wait_until(predicate,seconds=5):
    end=time.monotonic()+seconds
    while not predicate() and time.monotonic()<end:QApplication.processEvents();time.sleep(.005)
    assert predicate(),'Timed out waiting for background preparation'


@pytest.fixture
def window(tmp_path,monkeypatch):
    monkeypatch.setenv('WAVESTUDIO_RECOVERY_DIR',str(tmp_path/'recovery'))
    app=QApplication.instance() or QApplication([])
    w=MainWindow();w.show();app.processEvents()
    yield w
    w.lifecycle.dirty=False;w.close();app.processEvents()


def blank_project(with_source=False):
    asset=MaskAsset(32,32,bytes(128));mask=RasterMaskObject(asset_hash=asset.digest,width=8,height=8)
    return Project(objects=((SourceObject(),) if with_source else ())+(mask,),assets=(asset,))


def png(path,pixels):
    array=np.asarray(pixels,dtype=np.uint8)
    image=QImage(array.data,array.shape[1],array.shape[0],array.strides[0],QImage.Format.Format_RGBA8888).copy()
    assert image.save(str(path),'PNG')


def test_round_brush_is_continuous_in_project_lengths_and_rotation():
    p=blank_project();mask=p.objects[-1];asset=p.assets[0]
    stroke=MaskStroke(mask,asset,1.)
    stroke.add((13.,16.));stroke.add((19.,16.))
    assert stroke.pixels[15,4:28].all() and not stroke.pixels[:10].any()
    assert not asset.to_array().any()
    turned=replace(mask,angle=math.pi/2)
    rotated=MaskStroke(turned,asset,1.);rotated.add((16.,13.));rotated.add((16.,19.))
    np.testing.assert_array_equal(rotated.pixels,stroke.pixels)
    erase=MaskStroke(mask,stroke.finish(),.6,erase=True);erase.add((16.,16.))
    assert not erase.pixels[15:17,15:17].any()


def test_png_alpha_threshold_inversion_and_roundtrip_without_original(window,tmp_path):
    path=tmp_path/'asymmetric.png'
    png(path,[[[0,0,0,255],[255,255,255,255],[0,0,0,0]],
              [[200,200,200,128],[30,30,30,128],[255,255,255,0]]])
    planes=decode_image(inspect_image(path),3,2)
    asset=threshold_mask(planes,127,False,129)
    np.testing.assert_array_equal(asset.to_array(),[[1,0,0],[0,0,0]])
    np.testing.assert_array_equal(threshold_mask(planes,127,True,1).to_array(),[[0,1,0],[1,0,0]])
    mask=RasterMaskObject(asset_hash=asset.digest,width=6,height=4)
    p=Project(objects=(mask,),assets=(asset,));before=compile_project(p)
    save(tmp_path/'portable.wave.json',p);path.unlink()
    restored=load(tmp_path/'portable.wave.json');after=compile_project(restored)
    np.testing.assert_array_equal(before.walls,after.walls)
    assert restored==p


def test_jpeg_exif_orientation_is_applied_before_threshold(window,tmp_path):
    # Standard TIFF orientation 6 = 90 degrees clockwise, injected into a JPEG.
    image=QImage(12,8,QImage.Format.Format_RGB32);image.fill(Qt.GlobalColor.white)
    for y in range(8):
        for x in range(6):image.setPixelColor(x,y,Qt.GlobalColor.black)
    path=tmp_path/'oriented.jpg';assert image.save(str(path),'JPEG',100)
    tiff=b'II'+struct.pack('<HIH',42,8,1)+struct.pack('<HHI',274,3,1)+struct.pack('<H',6)+b'\x00\x00'+struct.pack('<I',0)
    exif=b'Exif\x00\x00'+tiff;data=path.read_bytes();path.write_bytes(data[:2]+b'\xff\xe1'+struct.pack('>H',len(exif)+2)+exif+data[2:])
    info=inspect_image(path);assert (info.width,info.height)==(8,12)
    mask=threshold_mask(decode_image(info,8,12)).to_array()
    assert mask[:5].all() and not mask[7:].any()


def test_decode_budgets_and_explicit_resizing(window,tmp_path):
    path=tmp_path/'input.png';png(path,np.zeros((12,20,4),dtype=np.uint8))
    info=inspect_image(path)
    with pytest.raises(ValueError,match='explicitly'):decode_image(info,10,6)
    assert decode_image(info,10,6,True).grey.shape==(6,10)
    with pytest.raises(ValueError):decode_image(info,2049,2,True)
    with pytest.raises(ValueError,match='128 MiB'):decode_image(replace(info,width=4096,height=4096,bytes_per_pixel=8),10,6,True)
    too_large=tmp_path/'large.png';too_large.write_bytes(b'x'*(16*1024**2+1))
    with pytest.raises(ValueError,match='16 MiB'):inspect_image(too_large)
    bad=tmp_path/'bad.png';bad.write_bytes(b'not an image')
    with pytest.raises(ValueError):inspect_image(bad)


def test_one_drag_is_one_transaction_escape_and_invalid_source_overlap_preserve_run(window):
    w=window;w.replace_project(blank_project(with_source=True));mask=w.project.objects[-1]
    w.select_object(mask.id);tools=w.mask_tools;tools.mode.setCurrentText('Paint');tools.diameter.setValue(.6)
    original=w.project;identity=w.lifecycle.identity
    assert tools.begin_stroke((13.,13.));tools.move_stroke((18.,13.))
    assert w.project is original and w.lifecycle.identity==identity and not w.history.undo_stack
    QTest.keyClick(w.plot.viewport(),Qt.Key.Key_Escape)
    assert w.project is original and not w.history.undo_stack and w.run_button.isEnabled()
    assert tools.begin_stroke((13.,13.));tools.move_stroke((18.,13.));tools.end_stroke()
    wait_until(lambda:not tools.busy)
    assert len(w.history.undo_stack)==1 and w.lifecycle.scene_revision==1
    w.run_simulation();wait_until(lambda:w.frame is not None and w.frame.steps>=4)
    w.pause_simulation();wait_until(lambda:w.frame is not None and w.frame.paused)
    accepted=w.project;identity=w.lifecycle.identity
    scene,frame=w.scene,w.frame
    assert tools.begin_stroke((16.,16.));tools.end_stroke()
    wait_until(lambda:not tools.busy)
    assert w.project is accepted and w.lifecycle.identity==identity and len(w.history.undo_stack)==1
    assert w.scene is scene and w.frame is frame
    assert 'overlaps' in w.message.text()
    w.undo();wait_until(lambda:not tools.busy);assert not w.project.assets[0].to_array().any()
    w.redo();wait_until(lambda:not tools.busy);assert w.project==accepted


def test_real_viewport_drag_consumes_graphics_events_once(window):
    w=window;w.replace_project(blank_project());mask=w.project.objects[0];w.select_object(mask.id)
    tools=w.mask_tools;tools.mode.setCurrentText('Paint');QApplication.processEvents()
    def pos(x,y):
        from PySide6.QtCore import QPointF
        return w.plot.mapFromScene(w.plot.getViewBox().mapViewToScene(QPointF(x,y)))
    viewport=w.plot.viewport();QTest.mousePress(viewport,Qt.MouseButton.LeftButton,pos=pos(13,14))
    QTest.mouseMove(viewport,pos(18,14),20);QTest.mouseRelease(viewport,Qt.MouseButton.LeftButton,pos=pos(18,14))
    wait_until(lambda:not tools.busy)
    assert len(w.history.undo_stack)==1 and w.project.assets[0].to_array().any()


def test_async_cancel_and_project_switch_cannot_install_stale_scene(window,monkeypatch):
    import wave_studio.ui.masks as module
    w=window;w.replace_project(blank_project());before=w.project;started=Event();release=Event();real=module.compile_project
    def delayed(project,**kwargs):started.set();release.wait(3);return real(project,**kwargs)
    monkeypatch.setattr(module,'compile_project',delayed)
    candidate=replace(before,name='Pending')
    w.mask_tools.prepare(candidate);assert started.wait(2)
    w.mask_tools.cancel();replacement=Project(name='Replacement',objects=())
    w.replace_project(replacement);release.set()
    end=time.monotonic()+.1
    while time.monotonic()<end:QApplication.processEvents();time.sleep(.005)
    assert w.project is replacement and not w.mask_tools.busy


def test_bounded_queue_replaces_pending_work_and_drops_cancelled_delivery(window):
    q=window.mask_tools.queue;started=Event();release=Event();received=[];executed=[]
    def first(cancel):started.set();release.wait(3);executed.append('first');return 'first'
    q.submit(first,lambda r:received.append(r.value));assert started.wait(2)
    q.submit(lambda cancel:executed.append('second'),lambda r:received.append('second'))
    q.submit(lambda cancel:'third',lambda r:received.append(r.value));release.set()
    wait_until(lambda:received==['third'])
    assert executed==['first']


def test_import_dialog_binary_preview_and_fit_resolution_are_async(window,tmp_path):
    path=tmp_path/'preview.png';pixels=np.full((128,128,4),255,dtype=np.uint8);pixels[:64,:32,:3]=0;png(path,pixels)
    dialog=ImageImportDialog(window.project,window.mask_tools.queue,window);dialog.show();dialog.load_path(path)
    wait_until(lambda:dialog.converted is not None)
    assert dialog.converted.width==128 and not dialog.preview.pixmap().isNull()
    dialog.fit_grid();wait_until(lambda:dialog.converted is not None)
    assert dialog.resize_image.isChecked() and dialog.converted.width<128
    dialog.apply();assert dialog.result_object.asset_hash==dialog.result_asset.digest
    dialog.close()


def test_resolution_blocking_and_resource_guards_precede_run(window):
    asset=MaskAsset.from_array(np.ones((128,128),dtype=bool))
    mask=RasterMaskObject(asset_hash=asset.digest,width=8,height=8,x=8,y=8)
    p=Project(objects=(mask,),assets=(asset,))
    window.replace_project(p);identity=window.lifecycle.identity
    assert window.scene.resolution_errors and 'RUN BLOCKED' in window.warning.text()
    window.run_simulation();assert window.lifecycle.identity==identity
    with pytest.raises(ValueError,match='budget|buffers'):
        compile_project(replace(p,settings=replace(p.settings,buffer_limit_mib=1)))


def test_stroke_clips_outside_layer_and_preview_escape_restores_controls(window):
    p=blank_project();stroke=MaskStroke(p.objects[0],p.assets[0],.5)
    stroke.add((-100.,-100.));assert not stroke.pixels.any()
    stroke.add((16.,16.));assert stroke.pixels.any()
    with pytest.raises(ValueError):stroke.add((float('nan'),16.))
    window.replace_project(p);window.select_object(p.objects[0].id);window.mask_tools.mode.setCurrentText('Paint')
    assert window.mask_tools.begin_stroke((14.,14.)) and not window.run_button.isEnabled()
    QTest.keyClick(window.plot.viewport(),Qt.Key.Key_Escape)
    assert window.mask_tools.stroke is None and window.run_button.isEnabled()


def test_numeric_mask_transform_preserves_pixels_and_aspect_lock(window):
    p=blank_project();asset=MaskAsset.from_array(np.ones((32,32),dtype=bool))
    obj=replace(p.objects[0],asset_hash=asset.digest);p=replace(p,objects=(obj,),assets=(asset,))
    dialog=MaskDialog(p,obj,asset,window)
    dialog.boxes['width'].setValue(4.)
    assert dialog.boxes['height'].value()==4.
    dialog.boxes['angle'].setValue(30.);dialog.mode.setCurrentText('Material')
    dialog.boxes['refractive_index'].setValue(1.8);dialog.boxes['damping_rate'].setValue(.2)
    dialog.apply();candidate=dialog.result_object
    assert candidate.asset_hash==asset.digest and candidate.angle==pytest.approx(math.pi/6)
    result=compile_project(replace(p,objects=(candidate,)))
    assert result.refractive_index.max()==pytest.approx(1.8) and result.material_damping.max()==pytest.approx(.2)
    dialog.close()


def test_recovery_is_prepared_off_gui_thread_and_offer_uses_owned_snapshot(window,monkeypatch):
    from PySide6.QtCore import QThread
    from PySide6.QtWidgets import QMessageBox
    import wave_studio.ui.masks as module
    recovered=blank_project();window.recovery.parent.mkdir(parents=True,exist_ok=True);save(window.recovery,recovered)
    threads=[];real=module.compile_project
    def checked(project,**kwargs):threads.append(QThread.currentThread());return real(project,**kwargs)
    monkeypatch.setattr(module,'compile_project',checked)
    monkeypatch.setattr(QMessageBox,'question',lambda *args:QMessageBox.StandardButton.Yes)
    window._offer_recovery();wait_until(lambda:not window.mask_tools.busy)
    assert window.project==recovered and window.lifecycle.dirty
    assert threads and all(t is not QApplication.instance().thread() for t in threads)
    window.lifecycle.dirty=False


def test_closed_import_releases_working_planes_but_keeps_confirmed_asset(window,tmp_path):
    path=tmp_path/'release.png';png(path,np.zeros((16,16,4),dtype=np.uint8))
    dialog=ImageImportDialog(window.project,window.mask_tools.queue,window);dialog.load_path(path)
    wait_until(lambda:dialog.converted is not None)
    dialog.apply()
    assert dialog.result_asset.width==16 and dialog.info is None and dialog.planes is None and dialog.converted is None
