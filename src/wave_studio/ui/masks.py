"""Mask UI/controller: bounded preparation, import, overlays and one-stroke history."""
from dataclasses import replace
import math
from pathlib import Path
import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import QObject,QEvent,Qt
from PySide6.QtGui import QTransform,QShortcut,QKeySequence
from PySide6.QtWidgets import QWidget,QHBoxLayout,QVBoxLayout,QLabel,QPushButton,QComboBox,QDialog,QMessageBox
from .numbers import NumberBox
from .mask_dialogs import MaskDialog,ImageImportDialog
from wave_studio.domain.project import RasterMaskObject,SourceObject,LensObject
from wave_studio.domain.assets import asset_table,merge_assets,prune_assets,replace_mask_asset
from wave_studio.domain.painting import MaskStroke
from wave_studio.simulation.preparation import PreparationQueue
from wave_studio.simulation.compiler import compile_project
from wave_studio.simulation.lifecycle import State
from wave_studio.persistence.projects import load


def has_masks(project):return any(isinstance(o,RasterMaskObject) for o in project.objects)


def needs_preparation(project):
    return has_masks(project) or any(isinstance(o,LensObject) and o.geometry_version=='two_surface_v1' for o in project.objects) or any(isinstance(o,SourceObject) and
        (o.profile in ('uniform','gaussian') or o.time.mode=='pulse' or o.time.start_time!=0) for o in project.objects)


def mask_transform(mask,width,height):
    transform=QTransform();transform.translate(mask.x,mask.y);transform.rotate(math.degrees(mask.angle))
    transform.translate(-mask.width/2,-mask.height/2);transform.scale(mask.width/width,mask.height/height)
    return transform


def append_mask(project,obj,asset):
    project=prune_assets(project)
    return replace(project,objects=project.objects+(obj,),assets=merge_assets(project.assets,(asset,))).validate()


class MaskTools(QObject):
    def __init__(self,window):
        super().__init__(window);self.window=window;self.queue=PreparationQueue(self)
        self.busy=False;self.stroke=None;self.stroke_before=None;self.preview=None;self.cursor=None
        self.mask_images={};self.closed=False;self.dialog=None
        self.panel=QWidget();layout=QVBoxLayout(self.panel);layout.setContentsMargins(0,4,0,4)
        row=QHBoxLayout();self.new=QPushButton('Drawing layer…');self.new.clicked.connect(self.new_layer)
        self.import_button=QPushButton('Import image…');self.import_button.clicked.connect(self.import_image)
        row.addWidget(self.new);row.addWidget(self.import_button);layout.addLayout(row)
        row=QHBoxLayout();self.mode=QComboBox();self.mode.addItems(['Select','Paint','Erase']);self.mode.setAccessibleName('Mask tool')
        self.mode.currentTextChanged.connect(self.mode_changed);row.addWidget(self.mode)
        row.addWidget(QLabel('Diameter'));self.diameter=NumberBox();self.diameter.setRange(.000001,10000);self.diameter.setValue(1.)
        self.diameter.setAccessibleName('Brush diameter in reference lengths');row.addWidget(self.diameter);layout.addLayout(row)
        self.note=QLabel('Select a mask to paint. One drag = one undo; Escape cancels.');self.note.setWordWrap(True);layout.addWidget(self.note)
        self.cancel_button=QPushButton('Cancel preparation');self.cancel_button.clicked.connect(self.cancel);self.cancel_button.hide();layout.addWidget(self.cancel_button)
        window.plot.viewport().setMouseTracking(True);window.plot.viewport().installEventFilter(self)
        window.installEventFilter(self)
        self.escape=QShortcut(QKeySequence('Escape'),window);self.escape.activated.connect(self.escape_pressed)

    def selected_mask(self):
        obj=self.window.find_selected()
        return obj if isinstance(obj,RasterMaskObject) else None

    def refresh(self):
        w=self.window;running=w.lifecycle.state==State.RUNNING;active=self.busy or self.stroke is not None
        self.new.setEnabled(not running and not active);self.import_button.setEnabled(not running and not active)
        self.mode.setEnabled(not running and not self.busy);self.diameter.setEnabled(not running and not active)
        self.cancel_button.setVisible(self.busy)
        if running and self.cursor:w.plot.removeItem(self.cursor);self.cursor=None
        if active:w.run_button.setEnabled(False);w.step_button.setEnabled(False)
        if self.stroke is not None:
            for item,_ in w.overlays:
                if hasattr(item,'setMovable'):item.setMovable(False)
        obj=self.selected_mask()
        if obj:
            asset=asset_table(w.project.assets)[obj.asset_hash]
            self.note.setText(f'{asset.width} × {asset.height} pixels · pixel size {obj.width/asset.width:.4g} × {obj.height/asset.height:.4g}. '
                              'Brush diameter uses reference lengths. Escape cancels a stroke.'+
                              (' Canvas preview is reduced; stored mask detail is unchanged.' if max(asset.width,asset.height)>512 else ''))
        else:self.note.setText('Select a mask to paint. One drag = one undo; Escape cancels.')

    def mode_changed(self,*args):
        self.cancel_stroke();self.window.polygon_points=None;self.window.measure_points=None
        if self.mode.currentText()!='Select' and not self.selected_mask():self.window.message.setText('Select a drawing or imported mask in the scene list first.')
        self.window._refresh_controls()

    def escape_pressed(self):
        if self.stroke is not None:self.cancel_stroke();self.window._refresh_controls()
        elif self.busy:self.cancel()
        else:self.mode.setCurrentText('Select')

    def cancel(self):
        self.queue.cancel();self.busy=False;self.cancel_stroke()
        self.window.message.setText('Preparation cancelled; the last valid experiment is preserved.');self.window._refresh_controls()

    def invalidate(self):
        self.queue.cancel();self.busy=False;self.cancel_stroke()
        if self.dialog:self.dialog.reject()

    def prepare(self,candidate,history=True,after=None,selected=None):
        w=self.window;before=w.project;identity=w.lifecycle.identity
        if (candidate.objects,candidate.detectors)!=(before.objects,before.detectors) and candidate.settings==before.settings:
            candidate=replace(candidate,settings=replace(candidate.settings,quality='Custom'))
        if w.lifecycle.state==State.RUNNING:w.message.setText('Pause before changing the physical setup.');return False
        self.busy=True;w.message.setText('Preparing scene…');w._refresh_controls()
        def done(result):
            self.busy=False
            if w.project is not before or w.lifecycle.identity!=identity or self.closed:
                self.cancel_stroke();w.message.setText('Prepared edit discarded because the experiment changed.');w._refresh_controls();return
            if result.error:
                w.message.setText(result.error);self.cancel_stroke();w._rebuild_scene();w._refresh_controls();return
            self.cancel_stroke()
            if selected is not None:w.selected=selected
            w.commit(candidate,history,prepared=result.value,after=after)
        scene=w.scene;has_run=bool(w.lifecycle.run_id);live=w.worker.resource_reservation()
        self.queue.submit(lambda cancel:self.compile_with_peak(candidate,scene,has_run,live),done)
        return True

    @staticmethod
    def compile_with_peak(candidate,old_scene,has_run,live=None):
        from wave_studio.domain.resources import project_buffer_bytes
        nx,ny=round(candidate.settings.width/candidate.settings.dx),round(candidate.settings.height/candidate.settings.dx)
        old_cells=old_scene.grid.nx*old_scene.grid.ny
        estimate=project_buffer_bytes(candidate,nx,ny)
        if has_masks(candidate):estimate-=13*nx*ny
        # Keep old CPU geometry plus the actual live solver, including a reset
        # still pending acknowledgement or a different previous project grid.
        live_cells,live_sources=live if live is not None else (0,0)
        if has_run and not live_cells:live_cells,live_sources=old_cells,old_scene.source_buffer_bytes
        estimate+=13*old_cells+72*live_cells+old_scene.source_buffer_bytes+live_sources
        if estimate>candidate.settings.buffer_limit_mib*1024**2:
            raise ValueError(f'Preparing this edit while retaining the current run needs {estimate/1024**2:.1f} MiB estimated buffers. '
                             'Wait for Reset to release the old run, reduce resolution or adjust Resource limits.')
        remaining=candidate.settings.buffer_limit_mib*1024**2-estimate
        return compile_project(candidate,source_buffer_limit_bytes=remaining)

    def open_file(self,path,*,loader=None,ready_message=None):
        w=self.window;before=w.project;identity=w.lifecycle.identity
        self.cancel();self.busy=True;w.message.setText('Opening and preparing experiment…');w._refresh_controls()
        scene=w.scene;has_run=bool(w.lifecycle.run_id);live=w.worker.resource_reservation()
        def read(cancel):
            project=loader() if loader else load(path,validate_runtime=False)
            if cancel.is_set():return None
            return project,self.compile_with_peak(project,scene,has_run,live)
        def done(result):
            self.busy=False
            if w.project is not before or w.lifecycle.identity!=identity or self.closed:w._refresh_controls();return
            if result.error:w.message.setText('Could not open experiment; the current experiment and file are preserved. '+result.error);w._refresh_controls();return
            if result.value and w.confirm_discard():
                w.replace_project(result.value[0],Path(path) if path is not None else None,prepared=result.value[1])
                if ready_message:w.message.setText(ready_message+' Press Run to start.')
            else:w._refresh_controls()
        self.queue.submit(read,done)

    def offer_recovery(self):
        if self.closed or self.busy or self.stroke is not None:return
        w=self.window;before=w.project;identity=w.lifecycle.identity;scene=w.scene;live=w.worker.resource_reservation()
        self.busy=True;w.message.setText('Reading recovery…');w._refresh_controls()
        def read(cancel):
            from wave_studio.simulation.specifications import runtime_unavailable
            stat=w.recovery.stat();fingerprint=(stat.st_mtime_ns,stat.st_size)
            project=load(w.recovery,validate_runtime=False);missing=runtime_unavailable(project)
            prepared=self.compile_with_peak(project,scene,bool(identity.run_id),live) if not missing and not cancel.is_set() else None
            stat=w.recovery.stat()
            if fingerprint!=(stat.st_mtime_ns,stat.st_size):raise ValueError('Recovery changed while being read.')
            return project,prepared,fingerprint,missing
        def done(result):
            self.busy=False
            if self.closed or w.project is not before or w.lifecycle.identity!=identity:w._refresh_controls();return
            if result.error:w.message.setText('Recovery could not be restored; its file has been preserved. '+result.error);w._refresh_controls();return
            project,prepared,fingerprint,missing=result.value
            w._recovery_record=(project.id,*fingerprint)
            if missing:w.message.setText('Recovery requires features this build cannot yet simulate. Its file has been preserved.');w._refresh_controls();return
            choice=QMessageBox.question(w,'Recover experiment','Restore the last automatically saved experiment?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No)
            if choice==QMessageBox.StandardButton.Yes:
                w.replace_project(project,prepared=prepared);w.lifecycle.dirty=True;w._refresh_controls()
            else:w._clear_recovery(project.id);w._refresh_controls()
        self.queue.submit(read,done)

    def new_layer(self):
        if self.busy or self.window.lifecycle.state==State.RUNNING:return
        before=self.window.project;dialog=MaskDialog(before,parent=self.window);self.dialog=dialog
        accepted=dialog.exec()==QDialog.DialogCode.Accepted;self.dialog=None
        dialog.deleteLater()
        if accepted and self.window.project is before:
            try:candidate=append_mask(before,dialog.result_object,dialog.result_asset)
            except ValueError as error:self.window.message.setText(str(error));return
            self.prepare(candidate,selected=dialog.result_object.id,after=lambda:self.mode.setCurrentText('Paint'))

    def import_image(self):
        if self.busy or self.window.lifecycle.state==State.RUNNING:return
        before=self.window.project;dialog=ImageImportDialog(before,self.queue,self.window);self.dialog=dialog
        accepted=dialog.exec()==QDialog.DialogCode.Accepted;self.dialog=None
        dialog.deleteLater()
        if accepted and self.window.project is before and self.window.lifecycle.state!=State.RUNNING:
            try:candidate=append_mask(before,dialog.result_object,dialog.result_asset)
            except ValueError as error:self.window.message.setText(str(error));return
            self.prepare(candidate,selected=dialog.result_object.id)

    def edit_mask(self,obj):
        if self.busy or self.window.lifecycle.state==State.RUNNING:return
        before=self.window.project;dialog=MaskDialog(before,obj,asset_table(before.assets)[obj.asset_hash],self.window);self.dialog=dialog
        accepted=dialog.exec()==QDialog.DialogCode.Accepted;self.dialog=None
        dialog.deleteLater()
        if accepted and self.window.project is before:self.prepare(self.window.candidate_object(dialog.result_object))

    def begin_stroke(self,point):
        w=self.window;obj=self.selected_mask()
        if not obj or self.busy or w.lifecycle.state==State.RUNNING or self.mode.currentText()=='Select':return False
        self.stroke_before=w.project;self.stroke=MaskStroke(obj,asset_table(w.project.assets)[obj.asset_hash],self.diameter.value(),self.mode.currentText()=='Erase')
        self.stroke.add(point)
        if obj.id in self.mask_images:self.mask_images[obj.id].hide()
        self.update_preview();w._refresh_controls();return True

    def move_stroke(self,point):
        if self.stroke:self.stroke.add(point);self.update_preview()

    def end_stroke(self):
        if not self.stroke:return
        stroke=self.stroke;before=self.stroke_before;self.stroke=None
        if self.window.project is not before:self.cancel_stroke();return
        try:
            asset=stroke.finish()
            if asset.digest==stroke.original.digest:self.cancel_stroke();self.window._refresh_controls();return
            candidate=replace_mask_asset(before,stroke.mask.id,asset)
        except ValueError as error:self.cancel_stroke();self.window.message.setText(str(error));self.window._refresh_controls();return
        self.prepare(candidate)

    def cancel_stroke(self):
        self.stroke=None;self.stroke_before=None
        if self.preview:self.window.plot.removeItem(self.preview);self.preview=None
        for item in self.mask_images.values():item.show()
        if not self.closed:self.window.plot.viewport().releaseMouse()

    @staticmethod
    def rgba(pixels,mode,limit):
        step=max(1,math.ceil(max(pixels.shape)/limit));p=pixels[::-1,::step][::step]
        rgba=np.zeros((*p.shape,4),dtype=np.uint8)
        rgba[p]=[215,190,144,150] if mode=='wall' else [94,206,182,110]
        return rgba

    def draw_mask(self,obj):
        w=self.window;asset=asset_table(w.project.assets)[obj.asset_hash]
        rgba=self.rgba(asset.to_array(),obj.mode,512 if obj.id==w.selected else 128)
        image=pg.ImageItem(rgba,axisOrder='row-major');image.setTransform(mask_transform(obj,rgba.shape[1],rgba.shape[0]));image.setZValue(6)
        w.plot.addItem(image);w.overlays.append((image,True));self.mask_images[obj.id]=image
        # Outline and a centre grip provide selection/drag; dimensions/angle are numeric.
        c,s=math.cos(obj.angle),math.sin(obj.angle)
        corners=[(obj.x+c*a-s*b,obj.y+s*a+c*b) for a,b in ((-obj.width/2,-obj.height/2),(obj.width/2,-obj.height/2),(obj.width/2,obj.height/2),(-obj.width/2,obj.height/2),(-obj.width/2,-obj.height/2))]
        outline=pg.PlotDataItem([p[0] for p in corners],[p[1] for p in corners],pen=pg.mkPen('#ffce7a' if obj.id==w.selected else '#82998e',width=1.3));outline.setZValue(10)
        w.plot.addItem(outline);w.overlays.append((outline,True))

    def update_preview(self):
        if not self.stroke:return
        if self.preview:self.window.plot.removeItem(self.preview)
        rgba=self.rgba(self.stroke.pixels,self.stroke.mask.mode,512)
        self.preview=pg.ImageItem(rgba,axisOrder='row-major');self.preview.setTransform(mask_transform(self.stroke.mask,rgba.shape[1],rgba.shape[0]));self.preview.setZValue(18);self.window.plot.addItem(self.preview)

    def cursor_at(self,point):
        if self.cursor:self.window.plot.removeItem(self.cursor);self.cursor=None
        if self.mode.currentText()=='Select' or self.busy or not self.selected_mask() or self.window.lifecycle.state==State.RUNNING:return
        theta=np.linspace(0,2*math.pi,65);radius=self.diameter.value()/2
        self.cursor=pg.PlotDataItem(point[0]+radius*np.cos(theta),point[1]+radius*np.sin(theta),pen=pg.mkPen('#ffce7a',width=1.5));self.cursor.setZValue(100);self.window.plot.addItem(self.cursor)

    def eventFilter(self,watched,event):
        if event.type() in (QEvent.Type.ShortcutOverride,QEvent.Type.KeyPress) and event.key()==Qt.Key.Key_Escape and (self.stroke is not None or self.busy):
            if event.type()==QEvent.Type.KeyPress:self.escape_pressed()
            event.accept();return True
        if watched is self.window:return False
        if event.type()==QEvent.Type.Leave:
            if self.cursor:self.window.plot.removeItem(self.cursor);self.cursor=None
            return False
        if event.type() not in (QEvent.Type.MouseButtonPress,QEvent.Type.MouseMove,QEvent.Type.MouseButtonRelease):return False
        if self.mode.currentText()=='Select':return False
        scene_pos=self.window.plot.mapToScene(event.position().toPoint())
        point=self.window.plot.getViewBox().mapSceneToView(scene_pos);xy=(float(point.x()),float(point.y()))
        if event.type()==QEvent.Type.MouseMove:
            self.cursor_at(xy)
            if self.stroke:self.move_stroke(xy);return True
        elif event.type()==QEvent.Type.MouseButtonPress and event.button()==Qt.MouseButton.LeftButton:
            if not self.window.plot.getViewBox().sceneBoundingRect().contains(scene_pos):return False
            if self.begin_stroke(xy):watched.grabMouse();return True
            return True
        elif event.type()==QEvent.Type.MouseButtonRelease and event.button()==Qt.MouseButton.LeftButton and self.stroke:
            self.move_stroke(xy);watched.releaseMouse();self.end_stroke();return True
        return False

    def shutdown(self):
        self.closed=True;self.cancel_stroke()
        if self.cursor:self.window.plot.removeItem(self.cursor);self.cursor=None
        self.queue.shutdown()
