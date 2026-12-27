"""Numerical source adapter and pulse quality for the editor."""
from dataclasses import replace
import math
import pytest
from wave_sim2d.config import Grid,SourceTime as EngineTime
from wave_sim2d.geometry import prepare_scene
from wave_studio.domain.project import SourceObject,Project
from wave_studio.domain.profiles import SourceTime
from wave_studio.domain.quality import measures
from wave_studio.simulation.compiler import source_spec,compile_project


@pytest.mark.parametrize('profile',['point','line','uniform','gaussian'])
@pytest.mark.parametrize('mode',['continuous','pulse'])
def test_engine_adapter_preserves_geometry_time_phase_and_amplitude(profile,mode):
    obj=SourceObject(start=(24,24),end=(24,28) if profile=='line' else None,profile=profile,
                     time=SourceTime(mode,8,4),phase=.7,angle=math.pi/6,amplitude=1.2)
    spec=source_spec(obj)
    assert spec.profile==obj.profile and spec.amplitude_semantics==obj.amplitude_semantics
    assert spec.time==EngineTime(mode,8,4) and spec.angle==obj.angle and spec.phase==.7 and spec.amplitude==1.2
    scene=prepare_scene(Grid(192,192,.25,.125,0),sources=[spec])
    assert scene.sources[0].status(0)=='Waiting' and scene.source_buffer_bytes>0


def test_pulse_quality_uses_upper_bandwidth_and_editor_compiles_pulses():
    obj=SourceObject(time=SourceTime('pulse',8,4))
    continuous=measures(Project(objects=(replace(obj,time=SourceTime()),)))
    pulse=measures(Project(objects=(obj,)))
    assert continuous[0]==pytest.approx(2) and pulse[0]==pytest.approx(2/3)
    scene=compile_project(Project(objects=(obj,)))
    assert scene.sources[0].status(0)=='Waiting'
    assert scene.sources[0].status(13)=='Finished'
