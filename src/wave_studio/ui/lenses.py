"""Lens editor transactions and overlays built from the engine contour."""
from dataclasses import replace
import math
import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog
from wave_studio.domain.project import LensObject
from wave_studio.simulation.lifecycle import State
from .lens_dialog import LensDialog,LENS_NAMES


class LensTools:
    def __init__(self,window):self.window=window

    def dialog(self,obj,new=False):
        w=self.window;before=w.project
        def candidate(value):return replace(before,objects=before.objects+(value,)) if new else w.candidate_object(value)
        dialog=LensDialog(obj,lambda value:w.validate_candidate(candidate(value)),w);w.mask_tools.dialog=dialog
        accepted=dialog.exec()==QDialog.DialogCode.Accepted
        w.mask_tools.dialog=None;dialog.deleteLater()
        if accepted and w.project is before:w.commit(candidate(dialog.result_object),after=lambda:w.select_object(obj.id))

    def add(self,name):
        w=self.window
        if w.lifecycle.state==State.RUNNING:w.message.setText('Pause before adding a lens.');return
        shape=next(key for key,label in LENS_NAMES.items() if label==name)
        self.dialog(LensObject.general(shape,name=name,x=w.project.settings.width*.6,y=w.project.settings.height/2),True)

    @staticmethod
    def describe(obj):
        lens=obj.engine_lens
        text=f'{obj.name}\nCentre: ({obj.x:g}, {obj.y:g}) · rotation: {math.degrees(obj.angle):g}° · aperture: {obj.aperture:g}\nn: {obj.refractive_index:g} · damping: {obj.damping_rate:g}\n'
        if obj.geometry_version=='legacy_biconvex_v1':return text+f'Legacy biconvex · radius: {obj.radius:g} · zero edge thickness retained'
        def surface(s):return 'plane' if s.kind=='plane' else f'spherical R={s.radius:+g}'
        return text+f'Front: {surface(obj.front)} · Back: {surface(obj.back)}\nCentre thickness: {obj.thickness:g} · edge: {lens.edge_thickness:.5g} · minimum: {lens.minimum_thickness:.5g}'

    def draw(self,obj,pen):
        w=self.window;outline=pg.PlotDataItem(pen=pen);w.plot.addItem(outline);w.overlays.append((outline,True))
        def contour(value):
            points=value.engine_lens.vertices();points=points+(points[0],)
            outline.setData([p[0] for p in points],[p[1] for p in points])
        contour(obj)
        if obj.geometry_version=='legacy_biconvex_v1':
            roi=pg.TargetItem(pos=(obj.x,obj.y),size=12,pen=pen,movable=True)
            return roi,lambda:replace(obj,x=float(roi.pos().x()),y=float(roi.pos().y()))
        c,s=math.cos(obj.angle),math.sin(obj.angle);h=obj.aperture/2
        roi=pg.LineSegmentROI([(obj.x-s*b,obj.y+c*b) for b in (-h,h)],pen=pen)
        def get():
            a,b=w.roi_points(roi)
            return replace(obj,x=(a[0]+b[0])/2,y=(a[1]+b[1])/2,angle=math.atan2(a[0]-b[0],b[1]-a[1]),aperture=math.dist(a,b))
        axis=pg.PlotDataItem(pen=pg.mkPen(pen.color(),style=Qt.PenStyle.DashLine));w.plot.addItem(axis);w.overlays.append((axis,True))
        def update(*args):
            value=get();c,s=math.cos(value.angle),math.sin(value.angle);length=max(1.,value.thickness)
            axis.setData([value.x-c*length,value.x+c*length],[value.y-s*length,value.y+s*length])
            try:contour(value)
            except (ValueError,TypeError,OverflowError):pass  # release rejects the whole invalid edit
        roi.sigRegionChanged.connect(update);update()
        roi.setToolTip('Drag to move; drag aperture endpoints to rotate/resize. Dashed line is the local optical axis; exact radii/thickness are in Edit.')
        return roi,get
