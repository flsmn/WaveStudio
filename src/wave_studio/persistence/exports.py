import csv
import io
from .projects import (atomic_write,validate_reference,bounded_json,_scene_project,MAX_FILE_BYTES)
from .mask_assets import encode_assets
from wave_studio.domain.assets import object_asset_hashes


def export_metadata(metadata,assets=()):
    """Resolve a frozen scene with the shared registry before leaving the project."""
    result=dict(metadata)
    scene=_scene_project(result['scene'],assets)
    if result['scene'].get('version')==2:
        physical=dict(result['scene'])
        used=object_asset_hashes(scene.objects)
        physical['assets']=encode_assets(tuple(a for a in scene.assets if a.digest in used))
        result['scene']=physical
    return result


def export_csv(path,result,quantity='Intensity',*,assets=()):
    validate_reference(result,assets)
    if quantity not in ('Intensity','Field'):raise ValueError('Unsupported export quantity.')
    field=quantity=='Field'
    if field and 'field_values' not in result:raise ValueError('This profile contains intensity only; no field snapshot is available.')
    values=result['field_values'] if field else result['values']
    stream=io.StringIO(newline='')
    stream.write('# Wave Studio signed field snapshot; position: project reference length; field: relative\n' if field else '# Wave Studio relative intensity; position: project reference length; intensity: relative field squared\n')
    metadata={k:v for k,v in result.items() if k not in ('values','field_values','axis','positions')}
    metadata['metadata']=export_metadata(result['metadata'],assets)
    if field:metadata.update(quantity='Field',method='bilinear signed field snapshot',time=result['field_time'])
    stream.write('# metadata: '+bounded_json(metadata,indent=None).decode('utf8')+'\n')
    writer=csv.writer(stream)
    writer.writerow(['distance_reference_length','x_reference_length','y_reference_length','relative_field' if field else 'relative_mean_field_squared'])
    for distance,point,value in zip(result['axis'],result['positions'],values):writer.writerow([distance,*point,value])
    content=stream.getvalue().encode('utf8')
    if len(content)>MAX_FILE_BYTES:raise ValueError('CSV export exceeds the 32 MiB file limit.')
    atomic_write(path,content)
