from wave_sim2d.config import Grid, Material, Source, SourceTime, Wall
from wave_sim2d.geometry import prepare_scene
from wave_sim2d.measurements import Detector
from wave_studio.domain.project import MaterialObject, SourceObject, WallObject, LensObject,RasterMaskObject
from wave_studio.domain.assets import asset_table
from wave_sim2d.masks import RasterMask


def source_spec(obj):
    """Qt-free engine adapter preserving amplitude and time semantics."""
    return Source(obj.start,obj.end,obj.wavelength,obj.amplitude,obj.phase,obj.profile,
                  SourceTime(obj.time.mode,obj.time.start_time,obj.time.duration),
                  obj.angle,obj.aperture,obj.waist_radius)


def compile_project(project,*,source_buffer_limit_bytes=None):
    project.validate()
    from .specifications import runtime_unavailable
    missing=runtime_unavailable(project)
    if missing:raise ValueError('This project can be stored, but execution is not implemented yet in the editor for '+missing+'.')
    s = project.settings
    from wave_studio.domain.resources import project_rejection
    reason=project_rejection(project,round(s.width/s.dx),round(s.height/s.dx))
    if reason:raise ValueError(reason)
    if s.quality!='Custom':
        from wave_studio.domain.quality import estimate,PRESETS,wall_cell_ties
        e=estimate(project,s.quality,s.dx);wave_cells,feature_cells,budget=PRESETS[s.quality]
        if not e.supported:raise ValueError(e.reason)
        if wall_cell_ties(project,s.dx) or e.cells_per_wavelength<wave_cells-1e-7 or e.cells_per_feature is not None and e.cells_per_feature<feature_cells-1e-7 or e.phase_radians>budget+1e-7:
            raise ValueError('This grid no longer meets the selected quality. Reapply the preset or choose Custom.')
    grid = Grid(round(s.width/s.dx),round(s.height/s.dx),s.dx,s.dx*s.courant,s.border_width,s.border_rate,s.max_axis_cells)
    materials, walls, sources = [], [], []
    assets=asset_table(project.assets)
    for obj in project.objects:
        if isinstance(obj,MaterialObject):
            materials.append(Material(obj.vertices,obj.refractive_index,obj.damping_rate))
        elif isinstance(obj,LensObject):
            materials.append(obj.engine_lens)
        elif isinstance(obj,WallObject):
            walls.append(Wall(obj.x,obj.y,obj.width,obj.height))
        elif isinstance(obj,SourceObject):
            sources.append(source_spec(obj))
        elif isinstance(obj,RasterMaskObject):
            mask=RasterMask(assets[obj.asset_hash].to_array(),obj.x,obj.y,obj.width,obj.height,obj.angle,
                            obj.mode,obj.refractive_index,obj.damping_rate,obj.name)
            (walls if obj.mode=='wall' else materials).append(mask)
    for detector in project.detectors: detector_spec(detector,0).validate(grid)
    from wave_studio.domain.resources import project_buffer_bytes
    from wave_sim2d.sources import SOURCE_BUFFER_LIMIT
    remaining=s.buffer_limit_mib*1024**2-project_buffer_bytes(project,grid.nx,grid.ny)
    if source_buffer_limit_bytes is not None:remaining=min(remaining,source_buffer_limit_bytes)
    if sources and remaining<1:raise ValueError('No numerical buffer budget remains for source preparation.')
    return prepare_scene(grid,materials,walls,sources,
                         source_buffer_limit_bytes=min(SOURCE_BUFFER_LIMIT,max(1,remaining)))


def detector_spec(obj,revision):
    return Detector(obj.id,obj.start,obj.end,obj.samples,obj.settling,obj.window,revision)
