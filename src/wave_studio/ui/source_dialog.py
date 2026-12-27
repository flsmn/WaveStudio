"""Explicit spatial/time source editor; no scene rasterization in the dialog."""
from dataclasses import replace
import math
from PySide6.QtWidgets import (QDialog,QDialogButtonBox,QWidget,QScrollArea,QVBoxLayout,
                               QFormLayout,QLineEdit,QComboBox,QCheckBox,QLabel,QApplication)
from wave_studio.domain.profiles import SourceTime
from .numbers import NumberBox
from .flow_layout import WrappingPanel

PROFILES={'point':'Point source','line':'Line source','uniform':'Uniform beam','gaussian':'Gaussian beam'}
AMPLITUDES={'point':'Integrated forcing amplitude','line':'Forcing amplitude / length',
            'uniform':'Incident field amplitude','gaussian':'Incident field amplitude'}


class SourceDialog(QDialog):
    def __init__(self,obj,validate,parent=None):
        super().__init__(parent);self.obj=obj;self.validate=validate;self.result_object=None
        self.setWindowTitle('Source properties');self.editors={};self._family=obj.amplitude_semantics
        self._needs_ack=False;self._amplitude_entered=False;self._syncing=False
        root=QVBoxLayout(self);body=WrappingPanel();self.form=QFormLayout(body)
        self.form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self.name=QLineEdit(obj.name);self.form.addRow('Name',self.name)
        self.profile=QComboBox()
        for key,label in PROFILES.items():self.profile.addItem(label,key)
        self.profile.setCurrentIndex(self.profile.findData(obj.profile));self.form.addRow('Spatial profile',self.profile)
        for key,label,value,lo,hi in [
            ('start_x','Centre / start x',obj.start[0],-100000,100000),('start_y','Centre / start y',obj.start[1],-100000,100000),
            ('end_x','Line end x',(obj.end or (obj.start[0],obj.start[1]+4))[0],-100000,100000),
            ('end_y','Line end y',(obj.end or (obj.start[0],obj.start[1]+4))[1],-100000,100000),
            ('angle','Direction (degrees)',math.degrees(obj.angle),-100000,100000),
            ('aperture','Aperture width',obj.aperture,.000001,100000),
            ('waist_radius','1/e field waist radius',obj.waist_radius,.000001,100000),
            ('wavelength','Reference wavelength',obj.wavelength,.000001,100000),
            ('amplitude',AMPLITUDES[obj.profile],obj.amplitude,0,100000),
            ('phase','Phase (degrees)',math.degrees(obj.phase),-100000,100000)]:
            box=NumberBox();box.setRange(lo,hi);box.setValue(value);box.setAccessibleName(label)
            self.editors[key]=box;self.form.addRow(label,box)
        self.ack=QCheckBox('I explicitly accept this amplitude in the new units.');self.form.addRow(self.ack)
        self.meaning=QLabel();self.meaning.setWordWrap(True);self.form.addRow(self.meaning)
        self.mode=QComboBox();self.mode.addItems(['Continuous','Pulse']);self.mode.setCurrentText(obj.time.mode.title());self.form.addRow('Temporal mode',self.mode)
        for key,label,value in [('start_time','Start time',obj.time.start_time),('duration','Pulse duration',obj.time.duration),('periods','Duration / carrier periods',obj.time.duration/obj.wavelength)]:
            box=NumberBox();box.setRange(0 if key=='start_time' else .000001,100000000);box.setValue(value)
            box.setAccessibleName(label);self.editors[key]=box;self.form.addRow(label,box)
        self.time_note=QLabel();self.time_note.setWordWrap(True);self.form.addRow(self.time_note)
        scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setWidget(body);root.addWidget(scroll)
        self.error=QLabel();self.error.setWordWrap(True);root.addWidget(self.error)
        self.buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        self.buttons.accepted.connect(self.apply);self.buttons.rejected.connect(self.reject);root.addWidget(self.buttons)
        self.profile.currentIndexChanged.connect(self.profile_changed);self.mode.currentTextChanged.connect(self.update_fields)
        self.editors['amplitude'].valueChanged.connect(self.amplitude_entered)
        self.editors['amplitude'].lineEdit().textEdited.connect(self.amplitude_entered)
        for key in ['wavelength','duration','start_time']:self.editors[key].valueChanged.connect(self.update_time)
        self.editors['periods'].valueChanged.connect(self.periods_changed)
        self.resize(560,min(700,QApplication.primaryScreen().availableGeometry().height()-80));self.update_fields()

    def amplitude_entered(self,*args):self._amplitude_entered=True

    def profile_changed(self,*args):
        profile=self.profile.currentData()
        family='integrated_forcing' if profile=='point' else 'forcing_per_length' if profile=='line' else 'incident_field'
        if family!=self._family:
            self._needs_ack=True;self._amplitude_entered=False;self.ack.setChecked(False)
        self._family=family;self.update_fields()

    def update_fields(self,*args):
        profile=self.profile.currentData();beam=profile in ('uniform','gaussian');pulse=self.mode.currentText()=='Pulse'
        for key in ['end_x','end_y']:self.form.setRowVisible(self.editors[key],profile=='line')
        self.form.setRowVisible(self.editors['angle'],beam)
        self.form.setRowVisible(self.editors['aperture'],profile=='uniform')
        self.form.setRowVisible(self.editors['waist_radius'],profile=='gaussian')
        for key in ['duration','periods']:self.form.setRowVisible(self.editors[key],pulse)
        self.form.labelForField(self.editors['amplitude']).setText(AMPLITUDES[profile])
        self.editors['amplitude'].setAccessibleName(AMPLITUDES[profile])
        self.form.setRowVisible(self.ack,self._needs_ack)
        self.meaning.setText(('Incident displacement in empty n=1 medium; not optical power. The complete injection strip must be free of materials, walls and border damping. '
                              'Start time must allow the retarded support delays. ' if beam else
                             'Local additive forcing. A line radiates on both sides; its amplitude is per unit length. ' if profile=='line' else
                             'Local additive forcing, integrated over the point support. ')+
                             ('Gaussian: radius is the 1/e field radius (at least two wavelengths); the injection strip spans ±4 radii. ' if profile=='gaussian' else '')+
                             ('Re-enter the amplitude or explicitly accept its new units.' if self._needs_ack else ''))
        self.update_time()

    def update_time(self,*args):
        if self._syncing:return
        self._syncing=True
        wavelength=self.editors['wavelength'].value();duration=self.editors['duration'].value()
        self.editors['periods'].setValue(duration/wavelength);self._syncing=False
        pulse=self.mode.currentText()=='Pulse'
        effective=1/(1/wavelength+4/duration) if pulse else wavelength
        self.time_note.setText((f'Hann pulse · {duration/wavelength:.4g} carrier periods (minimum 2). Effective upper-band wavelength {effective:.5g}. '
                               if pulse else 'Continuous carrier from the configured start time. ')+
                              'All times use project units. Pause/Run continues this clock; Reset starts at zero. Finished excitation does not stop propagation.')

    def periods_changed(self,value):
        if self._syncing:return
        self.editors['duration'].setValue(value*self.editors['wavelength'].value())

    def candidate(self):
        value=lambda key:self.editors[key].value()
        profile=self.profile.currentData()
        return replace(self.obj,name=self.name.text(),profile=profile,start=(value('start_x'),value('start_y')),
                       end=(value('end_x'),value('end_y')) if profile=='line' else None,
                       angle=math.radians(value('angle')),aperture=value('aperture'),waist_radius=value('waist_radius'),
                       wavelength=value('wavelength'),amplitude=value('amplitude'),phase=math.radians(value('phase')),
                       time=SourceTime(self.mode.currentText().lower(),value('start_time'),value('duration')))

    def apply(self):
        try:
            if self._needs_ack and not (self._amplitude_entered or self.ack.isChecked()):
                raise ValueError('The amplitude meaning changed. Re-enter it or explicitly accept the new units.')
            obj=self.candidate().validate();self.validate(obj)
            self.result_object=obj;self.accept()
        except (ValueError,TypeError,OverflowError) as error:self.error.setText(str(error))
