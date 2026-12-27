"""Source interaction, bounded schedule display and explicit pulse measurement context."""
from dataclasses import replace
import math
import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel,QDialog
from wave_studio.domain.project import SourceObject
from wave_studio.domain.profiles import SourceTime
from wave_studio.simulation.lifecycle import State
from wave_studio.simulation.source_timing import source_timing
from .source_dialog import SourceDialog,PROFILES,AMPLITUDES

SOURCE_NAMES=tuple(PROFILES.values())


class SourceTools:
    def __init__(self,window):
        self.window=window
        self.caption=QLabel();self.caption.setWordWrap(True)
        self.measure_note=QLabel();self.measure_note.setWordWrap(True)
        self.measure_note.setAccessibleName('Detector window and pulse timing')

    def dialog(self,obj,new=False):
        w=self.window;before=w.project
        def candidate(value):
            return replace(before,objects=before.objects+(value,)) if new else w.candidate_object(value)
        dialog=SourceDialog(obj,lambda value:w.validate_candidate(candidate(value)),w)
        w.mask_tools.dialog=dialog
        accepted=dialog.exec()==QDialog.DialogCode.Accepted
        w.mask_tools.dialog=None;dialog.deleteLater()
        if accepted and w.project is before:
            w.commit(candidate(dialog.result_object),after=lambda:w.select_object(obj.id))

    def add(self,name):
        w=self.window
        if w.lifecycle.state==State.RUNNING:w.message.setText('Pause before adding a source.');return
        profile=next(key for key,value in PROFILES.items() if value==name)
        obj=SourceObject(name=name,start=(8,16),end=(6,25) if profile=='line' else None,profile=profile)
        if profile=='line':obj=replace(obj,start=(6,7))
        if profile in ('uniform','gaussian'):
            s=w.project.settings
            obj=replace(obj,start=(s.width*.35,s.height/2),wavelength=1,waist_radius=2,
                        aperture=min(8,s.height*.5),time=SourceTime(start_time=8))
        self.dialog(obj,True)

    @staticmethod
    def describe(obj):
        text=f'{obj.name} · {PROFILES[obj.profile]}\n{AMPLITUDES[obj.profile]}: {obj.amplitude:g} · Reference wavelength: {obj.wavelength:g} · phase: {math.degrees(obj.phase):g}°\n'
        text+=f'{obj.time.mode.title()} · start: {obj.time.start_time:g}'
        if obj.time.mode=='pulse':text+=f' · duration: {obj.time.duration:g} ({obj.time.duration/obj.wavelength:g} periods)'
        if obj.profile in ('uniform','gaussian'):text+=f'\nCentre: {obj.start} · direction: {math.degrees(obj.angle):g}° · '+(f'aperture: {obj.aperture:g}' if obj.profile=='uniform' else f'1/e waist: {obj.waist_radius:g}')
        return text

    def draw_beam(self,obj,pen):
        w=self.window;c,s=math.cos(obj.angle),math.sin(obj.angle)
        half=obj.aperture/2 if obj.profile=='uniform' else obj.waist_radius
        points=[(obj.start[0]-s*v,obj.start[1]+c*v) for v in (-half,half)]
        roi=pg.LineSegmentROI(points,pen=pen)
        def get():
            a,b=w.roi_points(roi);width=math.dist(a,b)
            return replace(obj,start=((a[0]+b[0])/2,(a[1]+b[1])/2),angle=math.atan2(-(b[0]-a[0]),b[1]-a[1]),
                           **({'aperture':width} if obj.profile=='uniform' else {'waist_radius':width/2}))
        arrow=pg.PlotDataItem(pen=pen);w.plot.addItem(arrow);w.overlays.append((arrow,True))
        centre=pg.ScatterPlotItem(size=8,pen=pen,brush=pen.color());w.plot.addItem(centre);w.overlays.append((centre,True))
        extent=pg.PlotDataItem(pen=pg.mkPen(pen.color(),width=1,style=Qt.PenStyle.DashLine)) if obj.profile=='gaussian' else None
        if extent:w.plot.addItem(extent);w.overlays.append((extent,True))
        def update(*args):
            value=get();x,y=value.start;c,s=math.cos(value.angle),math.sin(value.angle)
            length=max(.5,min(w.project.settings.width,w.project.settings.height)*.07)
            tx,ty=x+c*length,y+s*length
            vertices=[(x,y),(tx,ty),(tx-c*length*.3-s*length*.16,ty-s*length*.3+c*length*.16),(tx,ty),
                      (tx-c*length*.3+s*length*.16,ty-s*length*.3-c*length*.16)]
            arrow.setData([p[0] for p in vertices],[p[1] for p in vertices]);centre.setData([x],[y])
            if extent:extent.setData([x+s*4*value.waist_radius,x-s*4*value.waist_radius],
                                     [y-c*4*value.waist_radius,y+c*4*value.waist_radius])
        roi.sigRegionChanged.connect(update);update()
        roi.setToolTip('Drag the aperture to move; drag its endpoints to rotate/resize. Gaussian handles show the 1/e waist; dashed line shows the ±4 waist injection extent.')
        return roi,get

    def refresh(self):
        w=self.window
        if not hasattr(w,'tree'):return
        objects=[o for o in w.project.objects if isinstance(o,SourceObject)]
        time=w.frame.time if w.frame else 0.
        states=w.frame.source_states if w.frame else tuple(p.status(0) for p in w.scene.sources)
        statuses=dict(zip((o.id for o in objects),states))
        for i in range(w.tree.topLevelItemCount()):
            item=w.tree.topLevelItem(i);item.setText(1,statuses.get(item.data(0,Qt.ItemDataRole.UserRole),''))
            item.setToolTip(1,f'Scheduled source state at simulation t={time:.6g}; beam support delays are included.')
        self.caption.setText(f'Source schedule at t = {time:.3f}'+(' · not running' if not w.lifecycle.run_id else ' · paused' if w.lifecycle.state==State.PAUSED else '')+
                             ('\nFinished pulses keep propagating; the simulation continues.' if objects and all(s=='Finished' for s in states) else ''))

    def measurement_context(self,current,reference):
        w=self.window;origin=current or reference
        if origin:
            begin,end=origin['begin'],origin['begin']+origin['duration']
            text=f"{'Current' if current else 'Reference'} window [{begin:.5g}, {end:.5g}] · activation {origin.get('activated',0):.5g}. "
            timings=origin.get('metadata',{}).get('source_timing',[])
        else:
            detector=next((d for d in w.project.detectors if d.id==w.detector_combo.currentData()),None)
            if not detector:self.measure_note.setText('Mean u² over an explicit detector window; not pulse energy or automatic transmission.');return
            begin,end=detector.settling,detector.settling+detector.window
            text=f'Planned fresh-run window [{begin:g}, {end:g}], relative to detector activation. '
            timings=source_timing(w.project,w.scene)
        pulses=[t for t in timings if t['mode']=='pulse']
        selected=[t for t in pulses if t['source_id']==w.selected]
        for timing in (selected or pulses)[:3]:
            text+=(f"{timing['name']}: pulse start {timing['start_time']:g}, support emits [{timing['first_activity']:.5g}, {timing['last_activity']:.5g}]; "
                   f"window begins {begin-timing['start_time']:+.5g} from pulse start. ")
            if end<=timing['first_activity']:text+='This window ends before this source emits. '
        if len(pulses)>3 and not selected:text+=f'{len(pulses)} pulse sources; full timings are preserved in exports. '
        text+='Mean u², not pulse energy or automatic transmission. Allow for travel time and late waves; source finish does not imply pulse passage at a detector.'
        self.measure_note.setText(text)

    @staticmethod
    def detector_help():
        return ('Settling and window duration are relative to detector activation, acknowledged by the worker. '
                'Editing a detector while running starts only its new window at that time. The plot shows actual window bounds and pulse offsets. '
                'The value is mean u², not pulse energy; allow for travel time and late waves.')
