"""Lens templates, explicit surface types and a shared-contour preview."""
from dataclasses import replace
import math
import pyqtgraph as pg
from PySide6.QtWidgets import QDialog,QDialogButtonBox,QVBoxLayout,QFormLayout,QScrollArea,QLineEdit,QComboBox,QLabel,QApplication
from wave_studio.domain.profiles import LensSurface,LENS_SHAPES
from .numbers import NumberBox
from .flow_layout import WrappingPanel

LENS_NAMES={'biconvex':'Biconvex lens','plano_convex':'Plano-convex lens','biconcave':'Biconcave lens',
            'plano_concave':'Plano-concave lens','meniscus':'Meniscus lens'}


class LensDialog(QDialog):
    def __init__(self,obj,validate,parent=None):
        super().__init__(parent);self.obj=obj;self.validate=validate;self.result_object=None;self.editors={};self._syncing=True
        self.legacy=obj.geometry_version=='legacy_biconvex_v1';self.setWindowTitle('Lens properties')
        root=QVBoxLayout(self);body=WrappingPanel();form=QFormLayout(body);self.form=form
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self.name=QLineEdit(obj.name);form.addRow('Name',self.name)
        self.shape=QComboBox()
        for key,label in LENS_NAMES.items():self.shape.addItem(label,key)
        self.shape.setCurrentIndex(self.shape.findData(obj.shape));form.addRow('Template',self.shape);form.setRowVisible(self.shape,not self.legacy)
        for key,label,value,lo,hi in [('x','Centre x',obj.x,-100000,100000),('y','Centre y',obj.y,-100000,100000),
            ('angle','Rotation (degrees)',math.degrees(obj.angle),-100000,100000),
            ('aperture','Aperture',obj.aperture,.000001,100000),('thickness','Centre thickness',obj.thickness or 2,.000001,100000),
            ('radius','Legacy curvature radius',obj.radius or 12,.000001,100000),
            ('refractive_index','Refractive index',obj.refractive_index,1,4),('damping_rate','Damping / time',obj.damping_rate,0,100000)]:
            box=NumberBox();box.setRange(lo,hi);box.setValue(value);box.setAccessibleName(label)
            self.editors[key]=box;form.addRow(label,box);box.valueChanged.connect(self.update_preview)
        form.setRowVisible(self.editors['radius'],self.legacy);form.setRowVisible(self.editors['thickness'],not self.legacy)
        self.kinds={}
        for side,label in [('front','Front surface 1'),('back','Back surface 2')]:
            surface=getattr(obj,side) or LensSurface('spherical',12 if side=='front' else -12)
            kind=QComboBox();kind.addItems(['plane','spherical']);kind.setCurrentText(surface.kind);self.kinds[side]=kind
            form.addRow(label,kind);form.setRowVisible(kind,not self.legacy)
            radius=NumberBox();radius.setRange(-100000,100000);radius.setValue(surface.radius if surface.radius is not None else (12 if side=='front' else -12))
            radius.setAccessibleName(label+' signed radius');self.editors[side+'_radius']=radius;form.addRow(label+' signed R',radius)
            kind.currentTextChanged.connect(self.update_preview);radius.valueChanged.connect(self.update_preview)
        self.note=QLabel('Legacy biconvex: original contour and zero edge thickness are preserved; no conversion on edit.' if self.legacy else
            'Local +x is the optical axis; front vertex is at −t/2, back at +t/2. A positive R puts its curvature centre toward +x. Planes have no radius. Templates set surfaces; the actual surfaces and thickness define the optics, including meniscus power.')
        self.note.setWordWrap(True);form.addRow(self.note)
        self.preview=pg.PlotWidget();self.preview.setMinimumHeight(140);self.preview.setMaximumHeight(180)
        self.preview.setAspectLocked(True);self.preview.setMouseEnabled(x=False,y=False);self.preview.setMenuEnabled(False);form.addRow(self.preview)
        self.geometry_note=QLabel();self.geometry_note.setWordWrap(True);form.addRow(self.geometry_note)
        scroll=QScrollArea();self.scroll=scroll;scroll.setWidgetResizable(True);scroll.setWidget(body);root.addWidget(scroll)
        self.error=QLabel();self.error.setWordWrap(True);root.addWidget(self.error)
        self.buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        self.buttons.accepted.connect(self.apply);self.buttons.rejected.connect(self.reject);root.addWidget(self.buttons)
        self.shape.currentIndexChanged.connect(self.template_changed)
        self.resize(580,min(760,QApplication.primaryScreen().availableGeometry().height()-80));self._initial_values={key:box.value() for key,box in self.editors.items()};self._template_changed=False
        self._syncing=False;self.update_preview()

    def template_changed(self,*args):
        self._template_changed=True;self._syncing=True
        for side,surface in zip(('front','back'),LENS_SHAPES[self.shape.currentData()]):
            self.kinds[side].setCurrentText(surface.kind)
            if surface.radius is not None:self.editors[side+'_radius'].setValue(surface.radius)
        self._syncing=False;self.update_preview()

    def candidate(self):
        value=lambda key:self.editors[key].value()
        def preserved(key):
            return getattr(self.obj,key) if value(key)==self._initial_values[key] else value(key)
        changes={key:preserved(key) for key in ('x','y','aperture','refractive_index','damping_rate')}
        changes.update(name=self.name.text(),angle=self.obj.angle if value('angle')==self._initial_values['angle'] else math.radians(value('angle')))
        if self.legacy:changes['radius']=preserved('radius')
        else:
            changes.update(shape=self.shape.currentData(),thickness=preserved('thickness'))
            for side in ('front','back'):
                kind=self.kinds[side].currentText();old=getattr(self.obj,side)
                radius=old.radius if old and old.kind=='spherical' and not self._template_changed and value(side+'_radius')==self._initial_values[side+'_radius'] else value(side+'_radius')
                changes[side]=LensSurface(kind,radius if kind=='spherical' else None)
        return replace(self.obj,**changes)

    def update_preview(self,*args):
        if self._syncing:return
        for side in ('front','back'):self.form.setRowVisible(self.editors[side+'_radius'],not self.legacy and self.kinds[side].currentText()=='spherical')
        try:
            lens=self.candidate().validate().engine_lens;points=lens.vertices();closed=points+(points[0],)
            self.preview.clear();self.preview.plot([p[0] for p in closed],[p[1] for p in closed],pen=pg.mkPen('#58cdb5',width=2))
            self.preview.autoRange()
            self.geometry_note.setText('Legacy contour: fixed 161 samples per arc, zero edge thickness.' if self.legacy else
                f'Edge thickness {lens.edge_thickness:.6g} · minimum thickness {lens.minimum_thickness:.6g}. Shared contour: {len(points)} vertices; maximum arc chord error 0.0001 × aperture. Quality uses minimum thickness; check grid convergence.')
            self.error.clear() if hasattr(self,'error') else None
        except (ValueError,TypeError,OverflowError) as error:
            self.geometry_note.setText('Invalid geometry: '+str(error));self.preview.clear()

    def apply(self):
        try:
            obj=self.candidate().validate();obj.engine_lens.vertices();self.validate(obj)
            self.result_object=obj;self.accept()
        except (ValueError,TypeError,OverflowError) as error:self.error.setText(str(error))
