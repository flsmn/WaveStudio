"""Dedicated physical mask properties and asynchronous binary image preview."""
from dataclasses import replace
import math
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage,QPixmap
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QFormLayout,QLabel,QLineEdit,
    QPushButton,QComboBox,QCheckBox,QDialogButtonBox,QFileDialog,QScrollArea,QWidget)
from .numbers import NumberBox,IntegerBox
from wave_studio.domain.project import RasterMaskObject
from wave_studio.domain.assets import MaskAsset,merge_assets,prune_assets
from wave_studio.persistence.image_import import inspect_image,decode_image,threshold_mask


def preview_image(asset,max_axis=440):
    pixels=asset.to_array();step=max(1,math.ceil(max(pixels.shape)/max_axis));p=pixels[::step,::step]
    rgb=np.empty((*p.shape,4),dtype=np.uint8);rgb[:]=[236,239,244,255];rgb[p]=[36,132,119,255]
    return QImage(rgb.data,rgb.shape[1],rgb.shape[0],rgb.strides[0],QImage.Format.Format_RGBA8888).copy()


class MaskDialog(QDialog):
    def __init__(self,project,obj=None,asset=None,parent=None):
        super().__init__(parent);self.project=project;self.obj=obj;self.asset=asset;self.result_object=None
        self.setWindowTitle('Mask properties' if obj else 'New drawing layer')
        self.resize(530,620);self.boxes={};self._linking=False
        root=QVBoxLayout(self);body=QWidget();self.form=QFormLayout(body)
        s=project.settings
        obj=obj or RasterMaskObject(x=s.width/2,y=s.height/2,width=min(16,s.width*.6),height=min(16,s.height*.6))
        self.template=obj;self.ratio=obj.width/obj.height
        self.name=QLineEdit(obj.name);self.form.addRow('Name',self.name)
        for key,label in (('x','Centre x'),('y','Centre y'),('width','Physical width'),('height','Physical height'),('angle','Rotation (degrees)')):
            box=NumberBox();box.setRange(.000001 if key in ('width','height') else -100000,100000)
            box.setValue(math.degrees(obj.angle) if key=='angle' else getattr(obj,key));self.boxes[key]=box;self.form.addRow(label,box)
        self.lock=QCheckBox('Keep physical aspect ratio');self.lock.setChecked(obj.lock_aspect);self.form.addRow(self.lock)
        self.boxes['width'].valueChanged.connect(lambda value:self._aspect('width',value))
        self.boxes['height'].valueChanged.connect(lambda value:self._aspect('height',value))
        self.lock.toggled.connect(lambda on:setattr(self,'ratio',self.boxes['width'].value()/self.boxes['height'].value()))
        self.mode=QComboBox();self.mode.addItems(['Wall','Material']);self.mode.setCurrentText(obj.mode.title());self.form.addRow('Mask mode',self.mode)
        for key,label,lo,hi in (('refractive_index','Refractive index',1,4),('damping_rate','Damping / time',0,10000)):
            box=NumberBox();box.setRange(lo,hi);box.setValue(getattr(obj,key));self.boxes[key]=box;self.form.addRow(label,box)
        def mode_fields(*args):
            for key in ('refractive_index','damping_rate'):self.boxes[key].setEnabled(self.mode.currentText()=='Material')
        self.mode.currentTextChanged.connect(mode_fields);mode_fields()
        for key,label in (('pixel_width','Mask columns'),('pixel_height','Mask rows')):
            box=IntegerBox();box.setRange(1,2048)
            value=(asset.width if key=='pixel_width' else asset.height) if asset else max(1,min(2048,int(getattr(obj,'width' if key=='pixel_width' else 'height')/(math.sqrt(2)*s.dx))))
            box.setValue(value);box.setEnabled(asset is None);self.boxes[key]=box;self.form.addRow(label,box)
        self.pixel_note=QLabel();self.pixel_note.setWordWrap(True);self.form.addRow(self.pixel_note)
        scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setWidget(body);root.addWidget(scroll)
        self.error=QLabel();self.error.setWordWrap(True);root.addWidget(self.error)
        self.buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        self.buttons.accepted.connect(self.apply);self.buttons.rejected.connect(self.reject);root.addWidget(self.buttons)
        for box in self.boxes.values():box.valueChanged.connect(self.update_note)
        self.update_note()

    def _aspect(self,key,value):
        if self._linking or not self.lock.isChecked():return
        self._linking=True
        self.boxes['height' if key=='width' else 'width'].setValue(value/self.ratio if key=='width' else value*self.ratio)
        self._linking=False

    def update_note(self,*args):
        pw,ph=self.boxes['pixel_width'].value(),self.boxes['pixel_height'].value()
        wx,hy=self.boxes['width'].value()/pw,self.boxes['height'].value()/ph
        self.pixel_note.setText(f'{pw} × {ph} pixels · pixel size {wx:.5g} × {hy:.5g} reference lengths. '
            f'Smallest stored detail is one pixel; wall Run requires dx ≤ {min(wx,hy)/math.sqrt(2):.5g}. Refining the simulation adds no image detail.')

    def candidate(self):
        values={k:b.value() for k,b in self.boxes.items() if not k.startswith('pixel_')}
        values['angle']=math.radians(values['angle'])
        return replace(self.template,name=self.name.text(),mode=self.mode.currentText().lower(),lock_aspect=self.lock.isChecked(),**values)

    def apply(self):
        try:
            obj=self.candidate()
            asset=self.asset or MaskAsset(self.boxes['pixel_width'].value(),self.boxes['pixel_height'].value(),
                                         bytes((self.boxes['pixel_width'].value()*self.boxes['pixel_height'].value()+7)//8))
            obj=replace(obj,asset_hash=asset.digest);obj.validate()
            base=prune_assets(self.project)
            objects=tuple(obj if o.id==obj.id else o for o in base.objects) if self.obj else base.objects+(obj,)
            replace(base,objects=objects,assets=merge_assets(base.assets,(asset,))).validate()
            self.result_object=obj;self.result_asset=asset;self.accept()
        except (ValueError,TypeError) as error:self.error.setText(str(error))


class ImageImportDialog(MaskDialog):
    def __init__(self,project,queue,parent=None):
        super().__init__(project,parent=parent);self.setWindowTitle('Import PNG / JPEG mask')
        self.queue=queue;self.info=None;self.planes=None;self._planes_key=None;self.converted=None;self.preview_pending=False
        self.name.setText('Imported mask')
        row=QWidget();layout=QHBoxLayout(row);layout.setContentsMargins(0,0,0,0)
        self.path=QLineEdit();self.path.setReadOnly(True);browse=QPushButton('Choose image…');browse.clicked.connect(self.browse)
        layout.addWidget(self.path);layout.addWidget(browse);self.form.insertRow(0,row)
        self.source_note=QLabel('PNG / JPEG, up to 16 MiB and 4096 pixels per decoded axis.');self.source_note.setWordWrap(True);self.form.insertRow(1,self.source_note)
        self.resize_image=QCheckBox('Resize image to these mask pixels (explicit conversion)');self.form.addRow(self.resize_image)
        fit=QPushButton('Set pixels to fit the current grid');fit.clicked.connect(self.fit_grid);self.form.addRow(fit)
        self.preview=QLabel('Choose an image for a binary preview.');self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter);self.preview.setMinimumHeight(150);self.form.insertRow(2,self.preview)
        self.threshold=IntegerBox();self.threshold.setRange(0,255);self.threshold.setValue(127);self.form.insertRow(3,'Select grey ≤',self.threshold)
        self.invert=QCheckBox('Invert grey selection');self.form.insertRow(4,self.invert)
        self.alpha=IntegerBox();self.alpha.setRange(1,255);self.alpha.setValue(1);self.form.insertRow(5,'Include alpha ≥ (0 stays empty)',self.alpha)
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)
        self.resize_image.toggled.connect(self.refresh_preview)
        for name in ('pixel_width','pixel_height'):self.boxes[name].valueChanged.connect(self.refresh_preview)
        self.threshold.valueChanged.connect(self.refresh_preview);self.alpha.valueChanged.connect(self.refresh_preview);self.invert.toggled.connect(self.refresh_preview)
        self.finished.connect(self.release_working)

    def release_working(self,*args):
        self.queue.cancel();self.info=None;self.planes=None;self._planes_key=None
        self.converted=None;self.asset=None;self.preview.clear()

    def browse(self):
        path,_=QFileDialog.getOpenFileName(self,'Import mask image','','Images (*.png *.jpg *.jpeg)')
        if path:self.load_path(path)

    def load_path(self,path):
        self.path.setText(str(path));self.converted=None;self.info=None;self.planes=None
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False);self.error.setText('Reading image header…')
        def done(result):
            if result.error:self.error.setText(result.error);return
            self.info=result.value
            self.source_note.setText(f'Oriented source: {self.info.width} × {self.info.height} pixels. Transparent pixels always stay empty.')
            for key,value in (('pixel_width',self.info.width),('pixel_height',self.info.height)):
                self.boxes[key].blockSignals(True);self.boxes[key].setValue(min(2048,value));self.boxes[key].blockSignals(False)
            self.ratio=self.info.width/self.info.height
            height=min(self.boxes['height'].value(),self.project.settings.height*.6)
            width=height*self.ratio
            if width>self.project.settings.width*.6:width=self.project.settings.width*.6;height=width/self.ratio
            self.boxes['width'].setValue(width);self.boxes['height'].setValue(height)
            self.refresh_preview()
        self.queue.submit(lambda cancel:inspect_image(path),done)

    def fit_grid(self):
        if not self.info:return
        for key,physical,source in (('pixel_width','width',self.info.width),('pixel_height','height',self.info.height)):
            self.boxes[key].blockSignals(True);self.boxes[key].setValue(max(1,min(source,2048,int(self.boxes[physical].value()/(math.sqrt(2)*self.project.settings.dx)))));self.boxes[key].blockSignals(False)
        self.resize_image.setChecked(True);self.refresh_preview()

    def refresh_preview(self,*args):
        if not self.info:return
        info=self.info;w,h=self.boxes['pixel_width'].value(),self.boxes['pixel_height'].value()
        threshold,invert,alpha=self.threshold.value(),self.invert.isChecked(),self.alpha.value();allow=self.resize_image.isChecked()
        key=(id(info),w,h);cached=self.planes if self._planes_key==key else None
        self.converted=None;self.preview_pending=True;self.error.setText('Preparing binary preview…')
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)
        def convert(cancel):
            if (w,h)!=(info.width,info.height) and not allow:raise ValueError('Select Resize image explicitly to change mask pixels.')
            planes=cached if cached is not None else decode_image(info,w,h,allow,cancel)
            return planes,threshold_mask(planes,threshold,invert,alpha)
        def done(result):
            self.preview_pending=False
            if result.error:self.error.setText(result.error);return
            self.planes,self.converted=result.value;self._planes_key=key
            self.preview.setPixmap(QPixmap.fromImage(preview_image(self.converted)).scaled(350,220,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.FastTransformation))
            self.error.setText('Preview: dark/green pixels belong to the mask; pale pixels are empty.')
            self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(True);self.update_note()
        self.queue.submit(convert,done)

    def apply(self):
        if self.preview_pending or self.converted is None:return
        self.asset=self.converted
        super().apply()
