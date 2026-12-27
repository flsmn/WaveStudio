"""Scene editing, persistence, passive measurement and result export UI."""
from dataclasses import asdict,replace
from copy import deepcopy
import json
import math
import os
from pathlib import Path
from time import monotonic
from uuid import uuid4
import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt,QTimer,QRectF,QStandardPaths,QByteArray,QBuffer,QIODevice
from PySide6.QtGui import QAction,QKeySequence,QFont
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QComboBox,QCheckBox,QTreeWidget,QTreeWidgetItem,QDockWidget,QSplitter,QFileDialog,QMessageBox,QDialog,QScrollArea)
from wave_sim2d import __version__ as engine_version
from wave_studio import __version__ as application_version
from wave_studio.domain.project import (Project,SourceObject,MaterialObject,WallObject,LensObject,DetectorObject,RasterMaskObject)
from wave_studio.domain.history import History,change_kind,with_current_references
from wave_studio.simulation.compiler import compile_project,detector_spec
from wave_studio.simulation.lifecycle import Lifecycle,State
from wave_studio.simulation.worker import Frame,Failure
from wave_studio.simulation.rates import FrameRates
from wave_studio.persistence.projects import save,load,physical_data,atomic_write,bounded_json,MAX_FILE_BYTES
from wave_studio.persistence.exports import export_csv,export_metadata
from .main_window import MainWindow as PrototypeWindow
from .dialogs import ObjectDialog,SettingsDialog,property_fields
from .flow_layout import FlowLayout,WrappingPanel
from wave_studio.domain.colors import FIELD_SCHEMES,INTENSITY_SCHEMES
from .colors import color_map
from .strings import COMPUTE_MODE_TOOLTIP,COMPUTE_MODE_TOOLTIPS
from .numbers import NumberBox
from .sources import SourceTools,SOURCE_NAMES
from .lenses import LensTools,LENS_NAMES
from wave_studio.simulation.source_timing import source_timing,measurement_definition


class MainWindow(PrototypeWindow):
    def __init__(self):
        self._image_configs={}
        self._empty_image=None
        self.history=History();self.selected=None;self.revisions={};self.profiles={}
        self.run_project=None;self.path=None;self.overlays=[];self._rebuilding=False;self._linking_ranges=False
        self._format_notice_shown=False
        self.polygon_points=None;self.measure_points=None;self._rates=FrameRates()
        super().__init__()
        self._startup_project_id=self.project.id;self._recovery_record=None
        self.recovery=Path(os.environ.get('WAVESTUDIO_RECOVERY_DIR',QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)))/'recovery.wave.json'
        self.recovery_timer=QTimer(self);self.recovery_timer.timeout.connect(self._recover_save);self.recovery_timer.start(30000)
        QTimer.singleShot(150,self._offer_recovery)
        QTimer.singleShot(0,lambda:self.resizeDocks([self.measure_dock],[240],Qt.Orientation.Vertical))
        QTimer.singleShot(0,lambda:self.resizeDocks([self.dock],[320],Qt.Orientation.Horizontal))
        self._rebuild_scene()

    def action(self,menu,title,callback,shortcut=None):
        action=QAction(title,self)
        if shortcut: action.setShortcut(shortcut)
        action.triggered.connect(callback);menu.addAction(action);return action

    def _build_ui(self):
        super()._build_ui()
        self.menuBar().clear()
        files=self.menuBar().addMenu('&File')
        self.action(files,'New experiment',self.new_project,QKeySequence.StandardKey.New)
        self.action(files,'Open…',self.open_project,QKeySequence.StandardKey.Open)
        self.action(files,'Save',self.save_project,QKeySequence.StandardKey.Save)
        self.action(files,'Save as…',lambda:self.save_project(True),QKeySequence.StandardKey.SaveAs)
        self.action(files,'Import image mask…',lambda:self.mask_tools.import_image())
        examples=files.addMenu('Examples')
        from wave_studio.examples import EXAMPLES
        groups={}
        for item in EXAMPLES:
            if item.category not in groups:groups[item.category]=examples.addMenu(item.category)
            action=self.action(groups[item.category],item.name,lambda checked=False,n=item.name:self.open_example(n))
            action.setToolTip(item.guide)
        files.addSeparator()
        self.action(files,'Export view as PNG…',self.export_png)
        self.action(files,'Export completed profile as CSV…',self.export_profile)
        self.action(files,'Export reference as CSV…',lambda:self.export_profile(True))
        files.addSeparator();self.action(files,'Quit',self.close,QKeySequence.StandardKey.Quit)
        edit=self.menuBar().addMenu('&Edit')
        self.undo_action=self.action(edit,'Undo',self.undo,QKeySequence.StandardKey.Undo)
        self.redo_action=self.action(edit,'Redo',self.redo,QKeySequence.StandardKey.Redo)
        add=edit.addMenu('Add')
        for name in SOURCE_NAMES+tuple(LENS_NAMES.values())+('Material rectangle','Polygon','Wall','Point detector','Detector line'):
            self.action(add,name,lambda checked=False,n=name:self.add_object(n))
        self.action(add,'Drawing layer…',lambda:self.mask_tools.new_layer())
        self.action(edit,'Edit properties…',self.edit_selected,'Ctrl+E')
        self.action(edit,'Duplicate',self.duplicate_selected,'Ctrl+D')
        self.action(edit,'Delete',self.delete_selected,'Backspace')
        self.action(edit,'Bring forward',lambda:self.reorder(1))
        self.action(edit,'Send backward',lambda:self.reorder(-1))
        self.action(edit,'Finish polygon',self.finish_polygon,'Return')
        view_menu=self.menuBar().addMenu('&View')
        text_menu=view_menu.addMenu('Text size')
        for percent in (100,125,150):self.action(text_menu,f'{percent}%',lambda checked=False,p=percent:self.commit(replace(self.project,display=replace(self.project.display,text_scale=p/100))))
        self.secondary_action=QAction('Second view',self,checkable=True)
        self.secondary_action.toggled.connect(self._second_view);view_menu.addAction(self.secondary_action)
        self.action(view_menu,'Fit experiment',lambda:self.plot.setRange(xRange=(0,self.scene.grid.width),yRange=(0,self.scene.grid.height),padding=.02),'Ctrl+0')
        tools=self.menuBar().addMenu('&Tools')
        self.action(tools,'Simulation settings…',self.settings_dialog)
        self.action(tools,'Measure distance',lambda:self.start_measure('distance'))
        self.action(tools,'Measure angle',lambda:self.start_measure('angle'))
        help_menu=self.menuBar().addMenu('&Help');self.action(help_menu,'Quick guide',self.help)
        self.view.addItem('Intensity')
        panel=QWidget();side=QVBoxLayout(panel);side.setContentsMargins(12,12,12,12)
        row=QHBoxLayout();self.add_combo=QComboBox();self.add_combo.addItems(list(SOURCE_NAMES)+list(LENS_NAMES.values())+['Material rectangle','Polygon','Wall','Point detector','Detector line']);row.addWidget(self.add_combo)
        add_button=QPushButton('+');add_button.clicked.connect(lambda:self.add_object(self.add_combo.currentText()));row.addWidget(add_button);side.addLayout(row)
        self.tree=self._make_scene_tree();side.addWidget(self.tree,1)
        self.source_tools=SourceTools(self);self.lens_tools=LensTools(self);side.addWidget(self.source_tools.caption)
        buttons=QHBoxLayout()
        for label,slot in [('Edit',self.edit_selected),('Copy',self.duplicate_selected),('Delete',self.delete_selected)]:
            b=QPushButton(label);b.clicked.connect(slot);buttons.addWidget(b)
        side.addLayout(buttons)
        self.properties=QLabel('Select an object to edit its properties.');self.properties.setWordWrap(True);side.addWidget(self.properties)
        self.edit_hint=QLabel('Pause to edit sources, materials and walls. Detectors remain editable while running.');self.edit_hint.setWordWrap(True);side.addWidget(self.edit_hint)
        self.warning=QLabel('');self.warning.setWordWrap(True);side.addWidget(self.warning)
        self.settings_button=QPushButton('Simulation settings…');self.settings_button.clicked.connect(self.settings_dialog);side.addWidget(self.settings_button)
        scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setWidget(panel);self.dock.setWidget(scroll);self.dock.setMinimumWidth(290)
        self.inputs={}
        canvas=self.centralWidget().layout().itemAt(2).widget()
        canvas.layout().removeWidget(self.plot)
        self.splitter=QSplitter(Qt.Orientation.Horizontal)
        self.splitter.addWidget(self.plot)
        self.second=pg.PlotWidget();self.second.setAspectLocked(True);self.second.setLabel('bottom','x',units='reference length');self.second.setLabel('left','y',units='reference length')
        self.second.disableAutoRange()
        self._range_targets={id(p.getViewBox()):p.getViewBox().targetRange() for p in (self.plot,self.second)}
        self.plot.getViewBox().sigRangeChanged.connect(lambda *args:self._sync_views(self.plot,self.second))
        self.second.getViewBox().sigRangeChanged.connect(lambda *args:self._sync_views(self.second,self.plot))
        self.second_image=pg.ImageItem(axisOrder='row-major',autoDownsample=True);self.second.addItem(self.second_image)
        self.second_scale=pg.ColorBarItem(values=(-1,1),colorMap=self._field_map(),interactive=False);self.second_scale.setImageItem(self.second_image,insert_in=self.second.getPlotItem())
        self.splitter.addWidget(self.second);self.second.hide();canvas.layout().insertWidget(1,self.splitter,1)
        self.secondary_view=QComboBox();self.secondary_view.addItems(['Intensity','Field','Material']);self.secondary_view.currentTextChanged.connect(self._views_changed)
        self.secondary_view.setAccessibleName('Second view type')
        self.secondary_toggle=QCheckBox('Second view');self.secondary_toggle.toggled.connect(self._second_view)
        second_controls=QWidget();second_row=QHBoxLayout(second_controls);second_row.setContentsMargins(0,0,0,0);second_row.setSpacing(6)
        second_row.addWidget(self.secondary_toggle);second_row.addWidget(self.secondary_view)
        self.centralWidget().layout().itemAt(1).layout().addWidget(second_controls)
        self.plot.removeItem(self.source_marker)
        self.plot.scene().sigMouseClicked.connect(self.canvas_click)
        measure=QWidget();ml=QVBoxLayout(measure)
        self.measure_controls=WrappingPanel();bar=FlowLayout(self.measure_controls)
        self.detector_combo=QComboBox();self.detector_combo.currentIndexChanged.connect(self._plot_profiles);bar.addWidget(self.detector_combo)
        self.probe_view=QComboBox();self.probe_view.addItems(['Intensity','Field']);self.probe_view.setAccessibleName('Probe display quantity')
        self.probe_view.setToolTip('Intensity: mean field squared over the detector window. Field: the instantaneous signed field at the probe positions.')
        self.probe_view.currentTextChanged.connect(self._probe_view_changed)
        quantity_group=QWidget();quantity_row=QHBoxLayout(quantity_group);quantity_row.setContentsMargins(0,0,0,0);quantity_row.setSpacing(6)
        quantity_label=QLabel('Quantity');quantity_label.setBuddy(self.probe_view);quantity_row.addWidget(quantity_label);quantity_row.addWidget(self.probe_view);bar.addWidget(quantity_group)
        self.norm=QComboBox();self.norm.addItems(['Raw values','Shared maximum = 1']);self.norm.currentTextChanged.connect(self._plot_profiles);bar.addWidget(self.norm)
        freeze=QPushButton('Hold reference');freeze.clicked.connect(self.hold_reference);bar.addWidget(freeze)
        freeze.setToolTip('Hold a completed intensity window together with the current field snapshot.')
        self.ref_combo=QComboBox();self.ref_combo.currentIndexChanged.connect(self._plot_profiles);bar.addWidget(self.ref_combo)
        self.profile_status=QLabel('No detector selected.');bar.addWidget(self.profile_status,1)
        ml.addWidget(self.measure_controls);ml.addWidget(self.source_tools.measure_note);self.profile_plot=pg.PlotWidget();self.profile_plot.setMinimumHeight(160);self.profile_plot.setLabel('left','Relative intensity');self.profile_plot.setLabel('bottom','Position',units='reference length');self.profile_plot.addLegend();ml.addWidget(self.profile_plot)
        self.measure_scroll=QScrollArea();self.measure_scroll.setWidgetResizable(True);self.measure_scroll.setWidget(measure)
        self.measure_dock=QDockWidget('Measurements & references',self);self.measure_dock.setWidget(self.measure_scroll);self.measure_dock.setMinimumHeight(200);self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea,self.measure_dock)
        view_menu.addAction(self.dock.toggleViewAction());view_menu.addAction(self.measure_dock.toggleViewAction())
        self.mode_combo=QComboBox();self.mode_combo.addItems(['Economical','Performance']);self.mode_combo.currentTextChanged.connect(self._mode_changed);self.centralWidget().layout().itemAt(1).layout().addWidget(self.mode_combo)
        self.mode_combo.setToolTip(COMPUTE_MODE_TOOLTIP)
        for mode,tip in COMPUTE_MODE_TOOLTIPS.items():
            self.mode_combo.setItemData(self.mode_combo.findText(mode),tip,Qt.ItemDataRole.ToolTipRole)
        controls=self.centralWidget().layout().itemAt(1).layout()
        controls.removeWidget(self.range_label);self.range_label.hide()
        controls.removeWidget(self.contrast)
        self.contrast.blockSignals(True);self.contrast.setRange(.000001,100);self.contrast.setValue(self.project.display.contrast);self.contrast.setKeyboardTracking(False);self.contrast.blockSignals(False)
        self.intensity_range=NumberBox();self.intensity_range.setRange(.000001,100)
        self.intensity_range.setAccessibleName('Intensity maximum')
        self.intensity_range.valueChanged.connect(self._intensity_range_changed)
        self.color_combos={};self.display_groups={}
        for name,label,schemes,range_label,range_box in (('field_scheme','Field colors',FIELD_SCHEMES,'Field range ±',self.contrast),('intensity_scheme','Intensity colors',INTENSITY_SCHEMES,'Intensity max',self.intensity_range)):
            combo=QComboBox();combo.addItems(schemes);combo.setCurrentText(getattr(self.project.display,name))
            combo.setAccessibleName(label)
            combo.setToolTip(f'{label} for both views; saved with the experiment.')
            combo.currentTextChanged.connect(lambda value,n=name:self._color_changed(n,value))
            group=QWidget();row=FlowLayout(group)
            caption=QLabel(range_label);caption.setBuddy(range_box);colors_label=QLabel('Colors');colors_label.setBuddy(combo)
            row.addWidget(self._control_group(caption,range_box));row.addWidget(self._control_group(colors_label,combo))
            self.display_groups[name]=group;self.color_combos[name]=combo
        self._organize_controls(controls,second_controls)
        self._sync_display_controls()
        self.rate_label=QLabel('0 steps/s · 0 frames/s');self.centralWidget().layout().itemAt(3).layout().addWidget(self.rate_label)
        from .masks import MaskTools
        self.mask_tools=MaskTools(self);side.insertWidget(4,self.mask_tools.panel)
        self.add_combo.addItem('Drawing layer')

    @staticmethod
    def _control_group(*widgets):
        group=QWidget();row=QHBoxLayout(group);row.setContentsMargins(0,0,0,0);row.setSpacing(6)
        for widget in widgets:row.addWidget(widget);widget.show()
        return group

    def _organize_controls(self,controls,second_controls):
        while controls.count():
            item=controls.takeAt(0)
            if item.widget():item.widget().hide()
        self.control_panel=WrappingPanel();rows=QVBoxLayout(self.control_panel);rows.setContentsMargins(0,0,0,0);rows.setSpacing(8)
        simulation=FlowLayout();simulation.addWidget(self._control_group(self.run_button,self.pause_button,self.step_button,self.reset_button))
        label=QLabel('Compute');label.setBuddy(self.mode_combo);self.mode_combo.setAccessibleName('Compute mode')
        simulation.addWidget(self._control_group(label,self.mode_combo));rows.addLayout(simulation)
        views=FlowLayout();label=QLabel('Main view');label.setBuddy(self.view);self.view.setAccessibleName('Main view type')
        views.addWidget(self._control_group(label,self.view));views.addWidget(second_controls);second_controls.show()
        self.display_settings_button=QPushButton('Display ▸');self.display_settings_button.setCheckable(True);self.display_settings_button.setAccessibleName('Display settings')
        self.display_settings_button.setToolTip('Set the range and colors for the visible Field and Intensity plots.')
        self.display_settings_button.toggled.connect(self._display_settings_toggled);views.addWidget(self.display_settings_button);rows.addLayout(views)
        self.display_settings_panel=QWidget();settings=QVBoxLayout(self.display_settings_panel);settings.setContentsMargins(12,0,0,0);settings.setSpacing(6)
        for group in self.display_groups.values():settings.addWidget(group)
        rows.addWidget(self.display_settings_panel);self.display_settings_panel.hide()
        root=self.centralWidget().layout();root.takeAt(1);root.insertWidget(1,self.control_panel);controls.deleteLater()

    def _display_settings_toggled(self,expanded):
        self.display_settings_button.setText('Display ▾' if expanded else 'Display ▸')
        self.display_settings_panel.setVisible(expanded and self.display_settings_button.isEnabled())

    def _make_scene_tree(self):
        tree=QTreeWidget();tree.setMinimumHeight(170)
        tree.setObjectName('sceneOutline')
        tree.setHeaderLabels(['Scene (top material last)','Source state'])
        tree.setColumnWidth(0,180);tree.setColumnWidth(1,95)
        tree.itemSelectionChanged.connect(self._selected)
        return tree

    @staticmethod
    def _name_scene_tree(tree):
        # Naming can create the native accessibility interface. Do this after
        # rows and inherited styling are ready, so Cocoa sees a complete model.
        if tree.accessibleName()!='Scene objects':tree.setAccessibleName('Scene objects')
        description='Select a source, material, wall, lens or detector to edit its properties.'
        if tree.accessibleDescription()!=description:tree.setAccessibleDescription(description)

    def _apply_theme(self,theme):
        super()._apply_theme(theme)
        if hasattr(self,'second'):
            color='#101925' if theme=='Dark' else '#eaf0f5'
            self.second.setBackground(color);self.profile_plot.setBackground(color)
            ink='#95a5b8' if theme=='Dark' else '#42566b'
            for chart in (self.second,self.profile_plot):
                for side in ('left','bottom','right'):chart.getAxis(side).setTextPen(pg.mkPen(ink));chart.getAxis(side).setPen(pg.mkPen(ink))
            for scale in (self.scale,self.second_scale):
                for side in ('left','right'):scale.getAxis(side).setTextPen(pg.mkPen(ink))
            font=QFont();font.setPixelSize(round(11*self.project.display.text_scale))
            for chart in (self.plot,self.second,self.profile_plot):
                factor=self.project.display.text_scale
                chart.getPlotItem().layout.setContentsMargins(8*factor,12*factor,8*factor,8*factor)
                for side in ('left','bottom','right'):
                    axis=chart.getAxis(side);axis.setStyle(tickFont=font)
                    axis.setLabel(axis.labelText,units=axis.labelUnits,unitPrefix=axis.labelUnitPrefix,**{'color':ink,'font-size':f'{11*self.project.display.text_scale:g}px'})
            for scale in (self.scale,self.second_scale):
                axis=scale.axis;axis.setStyle(tickFont=font);axis.setLabel(axis.labelText,units=axis.labelUnits,unitPrefix=axis.labelUnitPrefix,**{'color':ink,'font-size':f'{11*self.project.display.text_scale:g}px'})
            legend=self.profile_plot.getPlotItem().legend
            legend.setLabelTextColor(ink);legend.setLabelTextSize(f'{11*self.project.display.text_scale:g}px')

    def _refresh_controls(self):
        running=self.lifecycle.state==State.RUNNING
        self.run_button.setEnabled(not running);self.pause_button.setEnabled(running);self.step_button.setEnabled(self.lifecycle.can_step)
        self.state_label.setText(self.lifecycle.state.value)
        if not running:self._rates.reset();self.rate_label.setText('0 steps/s · 0 frames/s')
        self.settings_button.setEnabled(not running)
        self.undo_action.setEnabled(bool(self.history.undo_stack));self.redo_action.setEnabled(bool(self.history.redo_stack))
        self.setWindowTitle(('• ' if self.lifecycle.dirty else '')+'Wave Studio — '+self.project.name)
        for item,physical in self.overlays:
            if hasattr(item,'setMovable'): item.setMovable(not running or not physical)
            if hasattr(item,'movable'):item.movable=not running or not physical
            if hasattr(item,'translatable'): item.translatable=not running or not physical
            if hasattr(item,'getHandles'):
                for handle in item.getHandles(): handle.setEnabled(not running or not physical)
        if hasattr(self,'mask_tools'):self.mask_tools.refresh()
        if hasattr(self,'source_tools'):self.source_tools.refresh()

    def candidate_object(self,obj):
        collection='detectors' if isinstance(obj,DetectorObject) else 'objects'
        values=getattr(self.project,collection)
        return replace(self.project,**{collection:tuple(obj if old.id==obj.id else old for old in values)})

    def commit(self,candidate,history=True,*,prepared=None,after=None):
        if candidate==self.project:
            if after:after()
            return True
        kind=change_kind(self.project,candidate)
        if (candidate.objects,candidate.detectors)!=(self.project.objects,self.project.detectors) and candidate.settings==self.project.settings:
            candidate=replace(candidate,settings=replace(candidate.settings,quality='Custom'))
        if kind=='physical' and self.lifecycle.state==State.RUNNING:
            self.message.setText('Pause before changing the physical setup.');self._rebuild_scene();return False
        from .masks import needs_preparation
        if kind=='physical' and prepared is None and (needs_preparation(candidate) or needs_preparation(self.project)):
            return self.mask_tools.prepare(candidate,history,after)
        try:
            if kind=='physical':scene=prepared if prepared is not None else compile_project(candidate)
            else:
                candidate.validate()
                from wave_studio.domain.resources import project_buffer_bytes
                reserved=project_buffer_bytes(candidate,self.scene.grid.nx,self.scene.grid.ny)+self.scene.source_buffer_bytes
                if reserved>candidate.settings.buffer_limit_mib*1024**2:
                    raise ValueError(f'Grid and prepared source buffers need {reserved/1024**2:.1f} MiB; the numerical budget cannot be reduced below this reservation.')
                for detector in candidate.detectors:detector_spec(detector,0).validate(self.scene.grid)
                scene=self.scene
        except (ValueError,TypeError,OverflowError) as error:
            self.message.setText(str(error));self._rebuild_scene();return False
        before=self.project
        if history:self.history.push(before,candidate)
        self.project,self.scene=candidate,scene
        self.lifecycle.dirty=True
        if kind=='physical':
            self.lifecycle.physical_change();self.worker.submit('reset',self.lifecycle.identity);self.frame=None;self.profiles={};self.run_project=None
            self.message.setText('Setup changed. Press Run to start a fresh experiment.');self.time_label.setText('t = 0.000 · 0 steps')
        elif kind=='measurement':
            old={d.id:d for d in before.detectors}
            for d in candidate.detectors:
                if old.get(d.id)!=d:
                    self.revisions[d.id]=self.revisions.get(d.id,0)+1;self.profiles.pop(d.id,None)
            self.profiles={k:v for k,v in self.profiles.items() if any(d.id==k for d in candidate.detectors)}
            if self.lifecycle.run_id:self.worker.submit('detectors',self.lifecycle.identity,self.detector_specs())
        if before.compute_mode!=candidate.compute_mode:self.worker.submit('mode',self.lifecycle.identity,candidate.compute_mode)
        for widget,value in ((self.view,candidate.display.view),(self.theme,candidate.display.theme),(self.secondary_view,candidate.display.secondary_view),(self.mode_combo,candidate.compute_mode),(self.probe_view,candidate.display.probe_view)):
            widget.blockSignals(True);widget.setCurrentText(value);widget.blockSignals(False)
        self._sync_display_controls()
        if candidate.display.secondary_visible and not before.display.secondary_visible:self.splitter.setSizes([500,500])
        # Re-polishing every widget for a physical/measurement edit invalidates
        # the native macOS outline accessibility objects. Style only changes
        # when its actual inputs change; scene rows and focus remain intact.
        if (before.display.theme,before.display.text_scale)!=(candidate.display.theme,candidate.display.text_scale):
            self._apply_theme(candidate.display.theme)
        if kind=='display':self._draw();self._plot_profiles()
        else:self._rebuild_scene()
        self._views_changed();self._refresh_controls()
        if after:after();self._refresh_controls()
        return True

    def validate_candidate(self,candidate):
        from .masks import needs_preparation
        if needs_preparation(candidate):
            from wave_studio.simulation.specifications import describe_project
            return describe_project(candidate)
        return compile_project(candidate)

    def detector_specs(self):return tuple(detector_spec(d,self.revisions.get(d.id,0)) for d in self.project.detectors)

    def _update_grid_label(self):
        super()._update_grid_label()
        self.warning.setText('\n'.join(self.scene.warnings))
        from wave_studio.domain.quality import estimate,wall_cell_ties
        e=estimate(self.project,self.project.settings.quality,self.project.settings.dx)
        from wave_studio.domain.resources import summary
        self.warning.setText(self.warning.text()+'\n'+summary(self.project.settings,e.nx,e.ny,project=self.project))
        if wall_cell_ties(self.project,self.project.settings.dx):self.warning.setText(self.warning.text()+'\nA wall face crosses cell centres; the half-open tie rule can break symmetry. Apply a preset or adjust grid spacing.')
        self.warning.setText(self.warning.text()+f'\n{e.name}: {e.cells_per_wavelength:.1f} cells / shortest wavelength; predicted phase drift {e.phase_radians:.3f} rad over {e.path:.2f} reference lengths. Homogeneous stencil estimate; interfaces and concave necks need convergence checks.')
        self.warning.setText(self.warning.text()+f'\nSource support/workspace reserve: {self.scene.source_buffer_bytes/1024**2:.2f} MiB (additional to the grid estimate).')
        if any(isinstance(o,SourceObject) and o.profile in ('uniform','gaussian') for o in self.project.objects):
            self.warning.setText(self.warning.text()+'\nDirectional beams: coarse continuous-field qualification remains open. Check grid convergence; quality presets are not accuracy certificates.')
        if any(isinstance(o,LensObject) and o.geometry_version=='two_surface_v1' for o in self.project.objects):
            self.warning.setText(self.warning.text()+'\nExtended lenses: A02-04 wave-field accuracy gates remain open. Refine grid, time step, domain and measurement windows; geometry validity is not an accuracy certificate.')
        if self.scene.resolution_errors:self.warning.setText('RUN BLOCKED: '+'\n'.join(self.scene.resolution_errors)+'\n'+self.warning.text())

    def _selected(self):
        items=self.tree.selectedItems();self.selected=items[0].data(0,Qt.ItemDataRole.UserRole) if items else None
        obj=self.find_selected()
        if hasattr(self,'mask_tools') and self.mask_tools.stroke is not None and (obj is None or obj.id!=self.mask_tools.stroke.mask.id):self.mask_tools.cancel_stroke()
        if isinstance(obj,SourceObject):self.properties.setText(self.source_tools.describe(obj))
        elif isinstance(obj,LensObject):self.properties.setText(self.lens_tools.describe(obj))
        elif obj:
            self.properties.setText(obj.name+'\n'+'\n'.join(f'{f.name}: {getattr(obj,f.name)}' for f in property_fields(obj) if f.name not in ('id','vertices','name')))
        else:self.properties.setText('Select an object to edit its properties.')
        self._rebuild_overlays()
        self._plot_profiles()

    def find_selected(self):return next((o for o in self.project.objects+self.project.detectors if o.id==self.selected),None)

    def _rebuild_scene(self):
        self._rebuilding=True;self.tree.blockSignals(True)
        # Reconcile rows without resetting the model: macOS accessibility loses
        # the outline after clear(), and keyboard focus should survive edits.
        objects=self.project.objects+self.project.detectors
        wanted={o.id for o in objects}
        for i in range(self.tree.topLevelItemCount()-1,-1,-1):
            if self.tree.topLevelItem(i).data(0,Qt.ItemDataRole.UserRole) not in wanted:self.tree.takeTopLevelItem(i)
        existing={self.tree.topLevelItem(i).data(0,Qt.ItemDataRole.UserRole):self.tree.topLevelItem(i) for i in range(self.tree.topLevelItemCount())}
        for i,obj in enumerate(objects):
            item=existing.get(obj.id)
            if item is None:item=QTreeWidgetItem();item.setData(0,Qt.ItemDataRole.UserRole,obj.id)
            old=self.tree.indexOfTopLevelItem(item)
            if old!=i:
                if old>=0:self.tree.takeTopLevelItem(old)
                self.tree.insertTopLevelItem(i,item)
            item.setText(0,obj.name);item.setSelected(obj.id==self.selected)
        self._name_scene_tree(self.tree)
        self.tree.blockSignals(False)
        current=self.detector_combo.currentData();self.detector_combo.blockSignals(True);self.detector_combo.clear()
        for d in self.project.detectors:self.detector_combo.addItem(d.name,d.id)
        index=self.detector_combo.findData(current)
        if index>=0:self.detector_combo.setCurrentIndex(index)
        self.detector_combo.blockSignals(False)
        reference_index=self.ref_combo.currentData()
        self.ref_combo.blockSignals(True);self.ref_combo.clear();self.ref_combo.addItem('No reference',-1)
        for i,ref in enumerate(self.project.references):self.ref_combo.addItem(f'Reference {i+1}',i)
        if isinstance(reference_index,int) and -1<=reference_index<len(self.project.references):self.ref_combo.setCurrentIndex(reference_index+1)
        self.ref_combo.blockSignals(False)
        self.scene_title.setText(self.project.name)
        self._update_grid_label();self._rebuilding=False;self._selected();self._draw();self._plot_profiles()

    def _rebuild_overlays(self):
        if self._rebuilding:return
        for item,_ in self.overlays:self.plot.removeItem(item)
        self.overlays=[]
        if hasattr(self,'mask_tools'):self.mask_tools.mask_images={}
        for obj in self.project.objects+self.project.detectors:
            color='#ffce7a' if obj.id==self.selected else '#a2aaba' if isinstance(obj,WallObject) else '#a5a0ef' if isinstance(obj,DetectorObject) else '#66d7bd'
            pen=pg.mkPen(color,width=2.5 if obj.id==self.selected else 1.3)
            if isinstance(obj,WallObject):
                roi=pg.RectROI((obj.x,obj.y),(obj.width,obj.height),pen=pen);roi.addScaleHandle((0,0),(1,1))
                get=lambda r=roi,o=obj:replace(o,x=float(r.pos().x()),y=float(r.pos().y()),width=float(r.size().x()),height=float(r.size().y()))
            elif isinstance(obj,RasterMaskObject):
                self.mask_tools.draw_mask(obj)
                roi=pg.TargetItem(pos=(obj.x,obj.y),size=12,pen=pen,movable=True)
                get=lambda r=roi,o=obj:replace(o,x=float(r.pos().x()),y=float(r.pos().y()))
            elif isinstance(obj,LensObject):
                roi,get=self.lens_tools.draw(obj,pen)
            elif isinstance(obj,MaterialObject):
                roi=pg.PolyLineROI(obj.vertices,closed=True,pen=pen)
                get=lambda r=roi,o=obj:replace(o,vertices=self.roi_points(r))
            elif isinstance(obj,SourceObject) and obj.profile in ('uniform','gaussian'):
                roi,get=self.source_tools.draw_beam(obj,pen)
            elif obj.end is not None:
                roi=pg.LineSegmentROI([obj.start,obj.end],pen=pen)
                get=lambda r=roi,o=obj:replace(o,start=self.roi_points(r)[0],end=self.roi_points(r)[1])
            else:
                roi=pg.TargetItem(pos=obj.start,size=12,pen=pen,movable=True)
                get=lambda r=roi,o=obj:replace(o,start=(float(r.pos().x()),float(r.pos().y())))
            if isinstance(roi,pg.PolyLineROI):
                for segment in roi.segments:
                    segment.sigClicked.disconnect(roi.segmentClicked)
                    segment.sigClicked.connect(lambda *args,i=obj.id:QTimer.singleShot(0,lambda:self.select_object(i)))
            elif hasattr(roi,'sigClicked'):
                roi.setAcceptedMouseButtons(Qt.MouseButton.LeftButton)
                roi.sigClicked.connect(lambda *args,i=obj.id:QTimer.singleShot(0,lambda:self.select_object(i)))
            # Keep point grips above the hit areas of overlapping material polygons.
            roi.setZValue(30 if obj.id==self.selected else 20 if isinstance(obj,(SourceObject,DetectorObject,LensObject,RasterMaskObject)) else 10)
            self.plot.addItem(roi);self.overlays.append((roi,not isinstance(obj,DetectorObject)))
            signal=roi.sigPositionChangeFinished if isinstance(roi,pg.TargetItem) else roi.sigRegionChangeFinished
            signal.connect(lambda *args,g=get:self._drag_finished(g))
        self._refresh_controls()

    @staticmethod
    def roi_points(roi):
        return tuple((float(p.x()),float(p.y())) for p in [roi.mapToParent(pos) for _,pos in roi.getLocalHandlePositions()])

    def _drag_finished(self,getter):
        if not self._rebuilding:
            obj=getter()
            # Rebuild after the graphics event returns, avoiding deleted active handles.
            QTimer.singleShot(0,lambda:self.commit(self.candidate_object(obj)))

    def add_object(self,name):
        if name=='Drawing layer':self.mask_tools.new_layer();return
        if name in SOURCE_NAMES:self.source_tools.add(name);return
        if name in LENS_NAMES.values():self.lens_tools.add(name);return
        if name=='Polygon':
            if self.lifecycle.state==State.RUNNING:self.message.setText('Pause before drawing a material.');return
            self.polygon_points=[];self.message.setText('Click polygon vertices, then choose Edit → Finish polygon (Enter).');return
        obj={'Point source':lambda:SourceObject(start=(8,16)), 'Line source':lambda:SourceObject(name='Line source',start=(6,7),end=(6,25)), 'Material rectangle':lambda:MaterialObject(), 'Wall':lambda:WallObject(x=16,y=0,width=.5,height=12), 'Biconvex lens':LensObject, 'Point detector':lambda:DetectorObject(name='Point detector',start=(25,16),end=None,samples=1), 'Detector line':DetectorObject}[name]()
        if not isinstance(obj,DetectorObject) and self.lifecycle.state==State.RUNNING:self.message.setText('Pause before adding physical objects.');return
        dialog=ObjectDialog(obj,lambda o:self.validate_candidate(replace(self.project,**({'detectors':self.project.detectors+(o,)} if isinstance(o,DetectorObject) else {'objects':self.project.objects+(o,)}))),self,timing_note=self.source_tools.detector_help() if isinstance(obj,DetectorObject) else None)
        if dialog.exec()==QDialog.DialogCode.Accepted:
            obj=dialog.result_object;self.selected=obj.id
            self.commit(replace(self.project,**({'detectors':self.project.detectors+(obj,)} if isinstance(obj,DetectorObject) else {'objects':self.project.objects+(obj,)})))

    def edit_selected(self):
        obj=self.find_selected()
        if obj is None:return
        if not isinstance(obj,DetectorObject) and self.lifecycle.state==State.RUNNING:self.message.setText('Pause to edit the physical setup.');return
        if isinstance(obj,RasterMaskObject):self.mask_tools.edit_mask(obj);return
        if isinstance(obj,SourceObject):self.source_tools.dialog(obj);return
        if isinstance(obj,LensObject):self.lens_tools.dialog(obj);return
        dialog=ObjectDialog(obj,lambda o:self.validate_candidate(self.candidate_object(o)),self,timing_note=self.source_tools.detector_help() if isinstance(obj,DetectorObject) else None)
        if dialog.exec()==QDialog.DialogCode.Accepted:self.commit(self.candidate_object(dialog.result_object))

    def duplicate_selected(self):
        obj=self.find_selected()
        if obj is None:return
        copy=replace(obj,id=str(uuid4()),name=obj.name+' copy');self.selected=copy.id
        self.commit(replace(self.project,**({'detectors':self.project.detectors+(copy,)} if isinstance(obj,DetectorObject) else {'objects':self.project.objects+(copy,)})))

    def delete_selected(self):
        obj=self.find_selected()
        if obj:
            from wave_studio.domain.assets import prune_assets
            self.commit(prune_assets(replace(self.project,objects=tuple(o for o in self.project.objects if o.id!=obj.id),detectors=tuple(d for d in self.project.detectors if d.id!=obj.id))))

    def reorder(self,direction):
        objects=list(self.project.objects)
        i=next((i for i,o in enumerate(objects) if o.id==self.selected),-1)
        if i>=0 and 0<=i+direction<len(objects):objects[i],objects[i+direction]=objects[i+direction],objects[i];self.commit(replace(self.project,objects=tuple(objects)))

    def undo(self):
        if not self.history.undo_stack:return
        target=self.history.undo_stack[-1][0]
        try:target=with_current_references(target,self.project)
        except ValueError as error:self.message.setText(str(error));return
        if self.lifecycle.state==State.RUNNING and change_kind(self.project,target)=='physical':self.message.setText('Pause before undoing a physical change.');return
        self.commit(target,False,after=self.history.undo)

    def redo(self):
        if not self.history.redo_stack:return
        try:target=with_current_references(self.history.redo_stack[-1][1],self.project)
        except ValueError as error:self.message.setText(str(error));return
        if self.lifecycle.state==State.RUNNING and change_kind(self.project,target)=='physical':self.message.setText('Pause before redoing a physical change.');return
        self.commit(target,False,after=self.history.redo)

    def settings_dialog(self):
        if self.lifecycle.state==State.RUNNING:
            self.message.setText('Pause to change the grid or device. Compute mode can be changed from Tools.');return
        dialog=SettingsDialog(self.project,self.validate_candidate,self)
        if dialog.exec()==QDialog.DialogCode.Accepted:self.commit(dialog.result_project)

    def _draw(self):
        if not hasattr(self,'second'):return super()._draw()
        panes=[(self.project.display.view,self.image,self.scale,self.plot)]
        if self.second.isVisible():panes.append((self.secondary_view.currentText(),self.second_image,self.second_scale,self.second))
        for view,image,scale,plot in panes:
            scheme=None
            if view=='Material':data=self.scene.refractive_index;levels=(1,max(2,float(data.max())));color=pg.ColorMap([0,1],['#162331','#6cdec8']);label='Refractive index'
            elif view=='Intensity':
                scheme=self.project.display.intensity_scheme
                data=self.frame.intensity if self.frame is not None else None;levels=(0,self.project.display.intensity_range);color=color_map(view,scheme);label='Live mean field² (relative)'
            else:
                scheme=self.project.display.field_scheme
                data=self.frame.field if self.frame is not None else None;levels=(-self.project.display.contrast,self.project.display.contrast);color=color_map(view,scheme);label='Field (relative)'
            if data is None:
                if self._empty_image is None or self._empty_image.shape!=self.scene.grid.shape:self._empty_image=np.zeros(self.scene.grid.shape,dtype=np.float32)
                data=self._empty_image
            g=self.scene.grid
            if self.frame is not None and self.frame.preview and view!='Material':label+=' (live preview)'
            configuration=(view,scheme,levels,g.nx,g.ny,g.width,g.height,data.shape,label)
            changed=self._image_configs.get(id(image))!=configuration
            if changed:
                scale.setColorMap(color);scale.setLevels(levels);scale.getAxis('left').setLabel(label);scale.axis.setWidth(75)
                self._image_configs[id(image)]=configuration
            if changed or image.image is not data:
                image.setImage(data,autoLevels=False)
                if changed:image.setRect(QRectF(0,0,g.width,g.height))

    def _view_changed(self,view):
        self.commit(replace(self.project,display=replace(self.project.display,view=view)))

    def _color_changed(self,name,value):
        self.commit(replace(self.project,display=replace(self.project.display,**{name:value})))

    def _sync_display_controls(self):
        for name,combo in self.color_combos.items():
            combo.blockSignals(True);combo.setCurrentText(getattr(self.project.display,name));combo.blockSignals(False)
        for box,value in ((self.contrast,self.project.display.contrast),(self.intensity_range,self.project.display.intensity_range)):
            box.blockSignals(True);box.setValue(value);box.blockSignals(False)
        visible=self.project.display.secondary_visible
        for toggle in (self.secondary_action,self.secondary_toggle):
            toggle.blockSignals(True);toggle.setChecked(visible);toggle.blockSignals(False)
        self.second.setVisible(visible);self.secondary_view.setEnabled(visible);self.secondary_view.setVisible(visible)
        views={self.project.display.view}
        if visible:views.add(self.project.display.secondary_view)
        for name,view in (('field_scheme','Field'),('intensity_scheme','Intensity')):self.display_groups[name].setVisible(view in views)
        self.display_settings_button.setEnabled(bool(views & {'Field','Intensity'}));self._display_settings_toggled(self.display_settings_button.isChecked())

    def _contrast_changed(self,value):
        if hasattr(self,'mode_combo'):self.commit(replace(self.project,display=replace(self.project.display,contrast=value)))

    def _intensity_range_changed(self,value):
        self.commit(replace(self.project,display=replace(self.project.display,intensity_range=value)))

    def _theme_changed(self,theme):
        if hasattr(self,'mode_combo'):self.commit(replace(self.project,display=replace(self.project.display,theme=theme)))

    def _mode_changed(self,mode):
        self.commit(replace(self.project,compute_mode=mode))

    def _views_changed(self,*args):
        if args and isinstance(args[0],str) and self.project.display.secondary_view!=self.secondary_view.currentText():
            self.commit(replace(self.project,display=replace(self.project.display,secondary_view=self.secondary_view.currentText())));return
        if self.lifecycle.run_id:self.worker.submit('views',self.lifecycle.identity,(self.project.display.view, self.secondary_view.currentText() if self.second.isVisible() else self.project.display.view))
        self._draw()

    def _sync_views(self,source,target):
        view=source.getViewBox();requested=view.targetRange()
        previous=self._range_targets.get(id(view));self._range_targets[id(view)]=requested
        if self._linking_ranges or not self.second.isVisible():return
        # Aspect-locked resize changes the visible range without a new camera
        # request. Feeding a secondary resize back into the primary compounds
        # the expansion at every dock/project layout. Explicit pan/zoom/setRange
        # still links in either direction; layout uses the primary camera.
        if source is self.second and requested==previous:source,target=self.plot,self.second
        self._linking_ranges=True
        try:
            view=source.getViewBox();other=target.getViewBox();ranges=view.viewRange()
            scale=max((ranges[0][1]-ranges[0][0])/max(1,view.width()),(ranges[1][1]-ranges[1][0])/max(1,view.height()))
            centre=[sum(r)/2 for r in ranges]
            half=[other.width()*scale/2,other.height()*scale/2]
            other.setRange(xRange=(centre[0]-half[0],centre[0]+half[0]),yRange=(centre[1]-half[1],centre[1]+half[1]),padding=0)
        finally:self._linking_ranges=False

    def _second_view(self,visible):
        self.commit(replace(self.project,display=replace(self.project.display,secondary_visible=visible)))

    def run_simulation(self):
        if self.mask_tools.busy or self.mask_tools.stroke is not None:
            self.message.setText('Finish or cancel scene preparation before Run.');return
        if self.scene.resolution_errors:
            self.message.setText('Run blocked: '+' '.join(self.scene.resolution_errors));return
        try:
            # Every accepted physical edit already prepares this exact scene.
            # Re-rasterizing millions of cells on Run/Resume blocks the GUI.
            self.project.validate();scene=self.scene;fresh=self.lifecycle.run()
            self._rates.reset();self.rate_label.setText('Measuring rate…')
            if fresh:self.run_project=self.project;self.profiles={};self.frame=None
            self.worker.submit('start' if fresh else 'resume',self.lifecycle.identity,(scene,self.detector_specs()),self.project.settings.device)
            self.worker.submit('mode',self.lifecycle.identity,self.project.compute_mode);self._views_changed()
            self.message.setText('Experiment running. '+('Large-grid live views are reduced; Pause shows full detail. Measurements keep full resolution.' if max(scene.grid.shape)>self.worker.DISPLAY_AXIS_LIMIT else 'Intensity view is a live preview; detector windows provide completed measurements.'))
        except Exception as error:self.lifecycle.fail(str(error));self.message.setText(str(error))
        self._refresh_controls()

    def reset_simulation(self):
        self.mask_tools.cancel()
        super().reset_simulation();self.profiles={};self.run_project=None;self._plot_profiles()

    def _poll(self):
        result=self.worker.latest.take()
        if result is None or not self.lifecycle.accepts(result.identity):return
        if isinstance(result,Failure):
            self.lifecycle.fail(result.message);self.frame=None;self.profiles={};self.message.setText(result.message);self._draw();self._plot_profiles();self._refresh_controls();return
        self.frame=result
        metadata=self.metadata()
        for key,profile in self.current_frame_profiles().items():
            self.profiles[key]={**profile,'measurement_definition':measurement_definition(profile),'metadata':metadata}
        self.time_label.setText(f't = {result.time:.3f} · {result.steps:,} steps')
        self._draw();self._plot_profiles()
        self.source_tools.refresh()
        if self.lifecycle.state!=State.RUNNING or result.paused:
            self._rates.reset();self.rate_label.setText('0 steps/s · 0 frames/s')
        else:
            rate=self._rates.observe(result.steps,monotonic())
            if rate:self.rate_label.setText(f'{rate[0]:.0f} steps/s · {rate[1]:.0f} frames/s')

    def current_frame_profiles(self):
        active={d.id for d in self.project.detectors}
        return {key:profile for key,profile in (self.frame.profiles or {}).items()
                if key in active and profile['measurement_revision']==self.revisions.get(key,0)} if self.frame else {}

    def metadata(self):
        return {'scene':physical_data(self.run_project or self.project),'scene_revision':self.lifecycle.scene_revision,'run_id':self.lifecycle.run_id,'generation':self.lifecycle.generation,'engine_version':engine_version,'application_version':application_version,'grid':asdict(self.scene.grid),'dt':self.scene.grid.dt,'backend':self.frame.backend if self.frame else self.project.settings.device,'dtype':'float32','time':self.frame.time if self.frame else 0,'steps':self.frame.steps if self.frame else 0,'display_preview':bool(self.frame and self.frame.preview),'display_shape':list(self.frame.field.shape if self.frame.field is not None else self.frame.intensity.shape) if self.frame and (self.frame.field is not None or self.frame.intensity is not None) else None,
                'source_timing':source_timing(self.run_project or self.project,self.scene),'source_states':list(self.frame.source_states) if self.frame else [],'source_time_reference':'run starts at t=0; carrier and envelope share retarded support delays',
                'detectors':[{**asdict(d),'start':list(d.start),'end':list(d.end) if d.end else None} for d in self.project.detectors],
                'measurement_windows':{key:measurement_definition(profile) for key,profile in self.current_frame_profiles().items()}}

    def _plot_profiles(self,*args):
        if not hasattr(self,'profile_plot'):return
        field=self.project.display.probe_view=='Field'
        self.norm.blockSignals(True);self.norm.setItemText(1,'Shared |peak| = 1' if field else 'Shared maximum = 1');self.norm.blockSignals(False)
        column='field_values' if field else 'values'
        current=self.profiles.get(self.detector_combo.currentData())
        index=self.ref_combo.currentData();reference=self.project.references[index] if isinstance(index,int) and 0<=index<len(self.project.references) else None
        self.source_tools.measurement_context(current,reference)
        def visible_key(p):
            if p is None:return None
            return (p['detector_id'],p['measurement_revision'],p['status'],p['elapsed'],p['duration'],p['sample_count'],tuple(map(tuple,p['positions'])),tuple(p.get(column,[])),p.get('field_time') if field else None)
        key=(self.project.display.probe_view,self.detector_combo.currentData(),index,self.norm.currentText(),self.project.display.theme,self.project.display.text_scale,visible_key(current),visible_key(reference),bool(self.project.detectors))
        if getattr(self,'_profile_render_key',None)==key:return
        self._profile_render_key=key
        self.profile_plot.clear()
        self.profile_plot.setLabel('left','Field (instantaneous, relative)' if field else 'Relative intensity')
        if field:self.profile_plot.addItem(pg.InfiniteLine(pos=0,angle=0,pen=pg.mkPen('#718096',style=Qt.PenStyle.DashLine)))
        series=[('Current',current,'#65d5bd' if self.project.display.theme=='Dark' else '#147964'),('Reference',reference,'#f2bd72' if self.project.display.theme=='Dark' else '#925700')]
        origin=current or reference
        axis=0
        if origin:
            points=np.array(origin['positions']);axis=1 if np.ptp(points[:,1])>np.ptp(points[:,0]) else 0
            self.profile_plot.setLabel('bottom','y' if axis==1 else 'x',units='reference length')
        denominator=max([max((abs(v) for v in p.get(column,[])),default=0) for _,p,_ in series if p]+[1e-30]) if self.norm.currentText()!='Raw values' else 1
        for name,profile,color in series:
            if profile and column in profile:
                positions=np.array(profile['positions'])
                self.profile_plot.plot(positions[:,axis],np.array(profile[column])/denominator,pen=pg.mkPen(color,width=2),symbol='o' if len(positions)==1 else None,name=name)
                self.profile_plot.setLabel('bottom','y' if axis==1 else 'x',units='reference length')
        if field and current and column in current:self.profile_status.setText(f"Live field · t = {current['field_time']:.3f}")
        elif current and not field:self.profile_status.setText(f"{current['status'].capitalize()} · {current['elapsed']:.2f}/{current['duration']:g} time · {current['sample_count']} samples")
        else:self.profile_status.setText('Waiting for field samples.' if field and self.project.detectors else 'Waiting for detector data.' if self.project.detectors else 'Add a passive detector to measure field or intensity.')
        if field and reference and column in reference:
            self.profile_status.setText(self.profile_status.text()+f" · Reference snapshot t = {reference['field_time']:.3f}")
        if field and reference and column not in reference:
            self.profile_status.setText(self.profile_status.text()+' · This saved reference contains intensity only.')
        if current and reference and current['positions']!=reference['positions']:
            self.profile_status.setText(self.profile_status.text()+' · Different sampling paths; compare coordinates.')

    def _probe_view_changed(self,view):
        self.commit(replace(self.project,display=replace(self.project.display,probe_view=view)))

    def hold_reference(self):
        profile=self.profiles.get(self.detector_combo.currentData())
        if not profile or profile['status']!='complete':self.message.setText('Wait for a completed detector window before holding a reference.');return
        self.project=replace(self.project,references=(self.project.references+(deepcopy(profile),))[-4:]);self.lifecycle.dirty=True;self._rebuild_scene();self.ref_combo.setCurrentIndex(len(self.project.references));self._refresh_controls()

    def export_profile(self,reference=False):
        index=self.ref_combo.currentData()
        profile=self.project.references[index] if reference and isinstance(index,int) and 0<=index<len(self.project.references) else None if reference else self.profiles.get(self.detector_combo.currentData())
        if not profile or profile['status']!='complete':self.message.setText('Select a completed profile or a saved reference.');return
        quantity=self.project.display.probe_view
        if quantity=='Field' and 'field_values' not in profile:self.message.setText('This saved profile contains intensity only.');return
        path,_=QFileDialog.getSaveFileName(self,'Export '+quantity.lower(),'profile.csv','CSV (*.csv)')
        if path:
            try:export_csv(path,deepcopy(profile),quantity=quantity,assets=self.project.assets);self.message.setText('Profile exported.')
            except (OSError,ValueError) as error:self.message.setText(str(error))

    def write_png(self,path):
        metadata=export_metadata(self.metadata(),self.project.assets)
        metadata.update(view=self.project.display.view,display=asdict(self.project.display),status='live preview' if self.project.display.view=='Intensity' else 'snapshot')
        image=self.plot.grab().toImage();image.setText('wave-studio-metadata',bounded_json(metadata,indent=None).decode('utf8'))
        data=QByteArray();buffer=QBuffer(data);buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        if not image.save(buffer,'PNG'):raise OSError('Could not encode PNG.')
        if data.size()>MAX_FILE_BYTES:raise ValueError('PNG export exceeds the 32 MiB file limit.')
        atomic_write(path,bytes(data))

    def export_png(self):
        path,_=QFileDialog.getSaveFileName(self,'Export view','experiment.png','PNG (*.png)')
        if path:
            try:self.write_png(path);self.message.setText('View exported with experiment metadata.')
            except (OSError,ValueError) as error:self.message.setText(str(error))

    def confirm_discard(self):
        if not self.lifecycle.dirty:return True
        choice=QMessageBox.question(self,'Unsaved experiment','Save changes to this experiment?',QMessageBox.StandardButton.Save|QMessageBox.StandardButton.Discard|QMessageBox.StandardButton.Cancel)
        if choice==QMessageBox.StandardButton.Save:return self.save_project()
        if choice==QMessageBox.StandardButton.Discard:self._clear_recovery(self.project.id);return True
        return False

    def replace_project(self,project,path=None,*,prepared=None):
        scene=prepared if prepared is not None else compile_project(project)
        self.mask_tools.invalidate()
        self.lifecycle.reset();self.worker.submit('reset',self.lifecycle.identity)
        self.project,self.scene,self.path=project,scene,path;self.lifecycle=Lifecycle(project.id);self.frame=None;self.profiles={};self.run_project=None;self.history=History();self.revisions={};self.selected=None
        self._format_notice_shown=False
        for widget,value in ((self.view,project.display.view),(self.theme,project.display.theme),(self.secondary_view,project.display.secondary_view),(self.mode_combo,project.compute_mode),(self.probe_view,project.display.probe_view)):
            widget.blockSignals(True);widget.setCurrentText(value);widget.blockSignals(False)
        self._sync_display_controls()
        if project.display.secondary_visible:self.splitter.setSizes([500,500])
        self._apply_theme(project.display.theme);self.lifecycle.dirty=False
        self._rebuild_scene();self._refresh_controls();self.message.setText('Experiment ready. Press Run to start.');self.time_label.setText('t = 0.000 · 0 steps')
        self.plot.setRange(xRange=(0,scene.grid.width),yRange=(0,scene.grid.height),padding=.02)

    def new_project(self):
        if self.confirm_discard():self.replace_project(Project(name='Untitled experiment',objects=()))

    def open_project(self):
        path,_=QFileDialog.getOpenFileName(self,'Open experiment','','Wave Studio (*.wave.json *.json)')
        if not path:return
        self.mask_tools.open_file(path)

    def save_project(self,save_as=False):
        path=self.path
        if save_as or path is None:
            value,_=QFileDialog.getSaveFileName(self,'Save experiment','experiment.wave.json','Wave Studio (*.wave.json)')
            if not value:return False
            path=Path(value)
        if self.project.loaded_format==1 and self.path is not None and not self._format_notice_shown:
            QMessageBox.information(self,'Project format upgrade','This save uses Wave Studio project format 2. Wave Studio 0.1 cannot open the saved file. Use Save as to keep a separate copy of the original project.')
            self._format_notice_shown=True
        try:save(path,self.project)
        except (OSError,ValueError) as error:self.message.setText(str(error));return False
        self.project=replace(self.project,loaded_format=2)
        self.path=path;self.lifecycle.dirty=False;self._clear_recovery(self.project.id);self._refresh_controls();self.message.setText('Experiment saved.');return True

    def open_example(self,name):
        from wave_studio.examples import example,example_info
        item=example_info(name)
        self.mask_tools.open_file(None,loader=lambda:example(name,validate_runtime=False),ready_message=item.guide)

    def _recover_save(self):
        if not self.lifecycle.dirty:return
        try:
            self.recovery.parent.mkdir(parents=True,exist_ok=True);save(self.recovery,self.project)
            stat=self.recovery.stat();self._recovery_record=(self.project.id,stat.st_mtime_ns,stat.st_size)
        except (OSError,ValueError) as error:self.message.setText('Recovery could not be saved: '+str(error))

    def _clear_recovery(self,project_id):
        # Only delete an autosave we wrote or validated in the background.
        # Never re-decode/compile a large recovery on the GUI thread.
        try:
            if self.recovery.exists():
                stat=self.recovery.stat()
                if self._recovery_record==(project_id,stat.st_mtime_ns,stat.st_size):self.recovery.unlink();self._recovery_record=None
        except OSError:pass

    def _offer_recovery(self):
        if self.recovery.exists() and self.project.id==self._startup_project_id:
            self.mask_tools.offer_recovery()

    def select_object(self,identifier):
        for index in range(self.tree.topLevelItemCount()):
            item=self.tree.topLevelItem(index)
            if item.data(0,Qt.ItemDataRole.UserRole)==identifier:self.tree.setCurrentItem(item);return

    def canvas_click(self,event):
        if self.mask_tools.mode.currentText()!='Select':return
        if not (self.polygon_points is not None or self.measure_points is not None):
            point=self.plot.getViewBox().mapSceneToView(event.scenePos())
            tolerance=(self.plot.viewRange()[0][1]-self.plot.viewRange()[0][0])*12/max(1,self.plot.width())
            nearest=min(((math.dist((point.x(),point.y()),o.start if hasattr(o,'start') else (o.x,o.y)),o.id) for o in self.project.objects+self.project.detectors if isinstance(o,(SourceObject,DetectorObject,LensObject))),default=(float('inf'),None))
            if nearest[0]<tolerance:QTimer.singleShot(0,lambda:self.select_object(nearest[1]))
            return
        if event.button()!=Qt.MouseButton.LeftButton:return
        point=self.plot.getViewBox().mapSceneToView(event.scenePos());p=(float(point.x()),float(point.y()))
        if self.polygon_points is not None:
            self.polygon_points.append(p);self.message.setText(f'{len(self.polygon_points)} vertices. Press Enter to finish.');return
        kind,points=self.measure_points;points.append(p)
        if len(points)==(2 if kind=='distance' else 3):
            if kind=='distance':text=f'Distance: {math.dist(*points):.5f} reference lengths'
            else:
                a=np.array(points[0])-points[1];b=np.array(points[2])-points[1];den=np.linalg.norm(a)*np.linalg.norm(b)
                text=f'Angle: {math.degrees(math.acos(float(np.clip(np.dot(a,b)/den,-1,1)))):.3f}°' if den else 'Choose distinct points for an angle.'
            self.message.setText(text);line=pg.PlotDataItem([p[0] for p in points],[p[1] for p in points],pen=pg.mkPen('#f3cd7e',width=2),symbol='o');self.plot.addItem(line);self.overlays.append((line,False));self.measure_points=None

    def finish_polygon(self):
        if self.polygon_points is None:return
        obj=MaterialObject(name='Polygon',vertices=tuple(self.polygon_points))
        if self.commit(replace(self.project,objects=self.project.objects+(obj,))):self.polygon_points=None

    def start_measure(self,kind):self.measure_points=(kind,[]);self.polygon_points=None;self.message.setText('Click two endpoints.' if kind=='distance' else 'Click first point, vertex, then second point.')

    def help(self):
        QMessageBox.information(self,'Wave Studio guide','Add sources, materials, walls and passive detectors from Edit → Add. Drag objects or use Edit properties for exact coordinates. Materials later in the list override earlier materials. Source properties offer four profiles and Continuous/Pulse timing. Beam arrows/handles set direction and width; Gaussian dashed lines show the injection extent. Changing amplitude units needs explicit acknowledgement. Lens templates provide explicit front/back plane or spherical surfaces, signed radii and centre thickness. Legacy lenses retain their original contour.\n\nRun starts the experiment. Pause before physical edits; only Run starts the changed setup. Step advances a paused run once. Reset clears current results and preserves references.\n\nWaiting/Emitting/Finished follows simulation time; a finished pulse keeps propagating. The Measurements panel shows actual windows and pulse offsets. Detector intensity is mean u², not pulse energy or automatic transmission. Intensity view is a live preview of relative field squared. Detector measurements settle, accumulate over a finite window, then become complete. Choose windows long enough for propagation and beating between source frequencies. Hold a completed profile as a reference; up to four are saved with the experiment. CSV always exports raw completed values.\n\nGeometry uses fixed reference lengths. The scalar 2D model has no polarization, absolute optical power or precision 3D lens prediction. Boundaries use a damped border. Quality and compute mode are independent.\n\nRecovery: one file, at most 32 MiB, every 30 seconds while modified. Project files contain setup and references, never a resumable wave field.')

    def closeEvent(self,event):
        if not self.confirm_discard():event.ignore();return
        self.mask_tools.shutdown()
        super().closeEvent(event)
        if event.isAccepted():
            self.recovery_timer.stop()
            self._clear_recovery(self.project.id)
