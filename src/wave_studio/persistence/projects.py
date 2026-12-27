"""Atomic, bounded format-2 projects with in-memory format-1 migration."""
from dataclasses import asdict,fields
import json
import math
import os
from pathlib import Path
import tempfile
from wave_studio.domain.project import (Project,SimulationSettings,DisplaySettings,SourceObject,
    MaterialObject,WallObject,LensObject,DetectorObject,RasterMaskObject)
from wave_studio.domain.profiles import SourceTime,LensSurface
from wave_studio.domain.assets import asset_table,merge_assets,object_asset_hashes
from wave_studio.simulation.compiler import compile_project
from wave_studio.simulation.specifications import describe_project,runtime_unavailable
from .mask_assets import encode_assets,decode_assets

FORMAT_VERSION=2
MAX_FILE_BYTES=32*1024**2
TYPES={c.__name__:c for c in (SourceObject,MaterialObject,WallObject,LensObject,RasterMaskObject)}
SCENE_KEYS=('id','name','reference_length','settings','objects')


def _object_data(obj):
    data={'type':type(obj).__name__,**asdict(obj)}
    if isinstance(obj,SourceObject):data['amplitude_semantics']=obj.amplitude_semantics
    return data


def project_data(project):
    data={f.name:getattr(project,f.name) for f in fields(project)
          if f.name not in ('objects','settings','display','assets','loaded_format')}
    data['settings']=asdict(project.settings)
    data['display']=asdict(project.display)
    data['objects']=[_object_data(o) for o in project.objects]
    data['detectors']=[asdict(d) for d in project.detectors]
    data['assets']=encode_assets(project.assets)
    return data


def physical_data(project):
    # Frozen scenes reference the shared project asset table. Exports resolve it.
    data={key:getattr(project,key) for key in SCENE_KEYS if key not in ('objects','settings')}
    data.update(format='wave-studio-scene',version=FORMAT_VERSION,settings=asdict(project.settings),
                objects=[_object_data(o) for o in project.objects])
    return json.loads(json.dumps(data,allow_nan=False))


def scene_data(project):
    """Self-contained physical scene for interchange, including required assets."""
    result=physical_data(project)
    used=object_asset_hashes(project.objects)
    result['assets']=encode_assets(tuple(a for a in project.assets if a.digest in used))
    return result


def _tuples(data):
    data=dict(data)
    for name in ('start','end'):
        if data.get(name) is not None:data[name]=tuple(data[name])
    if 'vertices' in data:data['vertices']=tuple(tuple(p) for p in data['vertices'])
    return data


def _finite_tree(value,depth=0):
    if depth>40:raise ValueError('Project nesting is too deep.')
    if isinstance(value,float) and not math.isfinite(value):raise ValueError('Project contains a non-finite number.')
    if isinstance(value,str) and len(value)>4*1024**2:raise ValueError('Project string exceeds the allocation limit.')
    if isinstance(value,dict):
        if len(value)>20000:raise ValueError('Project object exceeds the size limit.')
        if any(not isinstance(key,str) for key in value):raise ValueError('Project object keys must be strings.')
        for child in value.values():_finite_tree(child,depth+1)
    if isinstance(value,(list,tuple)):
        if len(value)>20000:raise ValueError('Project array exceeds the size limit.')
        for child in value:_finite_tree(child,depth+1)
    if value is not None and not isinstance(value,(str,int,float,bool,dict,list,tuple)):
        raise ValueError('Project contains a value that cannot be represented as JSON.')


def _objects(raw_objects,version):
    if not isinstance(raw_objects,list) or len(raw_objects)>256:
        raise ValueError('A scene supports at most 256 objects.')
    objects=[]
    for entry in raw_objects:
        raw=dict(entry)
        cls=TYPES[raw.pop('type')]
        semantics=raw.pop('amplitude_semantics',None) if cls is SourceObject else None
        if version==1:
            if cls is RasterMaskObject:raise ValueError('Format 1 cannot contain raster masks.')
            if cls is SourceObject:
                if any(k in raw for k in ('profile','time','angle','aperture','waist_radius')):
                    raise ValueError('Format 1 cannot contain version-2 source fields.')
                raw['profile']='point' if raw.get('end') is None else 'line'
                raw['time']=SourceTime()
            elif cls is LensObject:
                if any(k in raw for k in ('geometry_version','shape','thickness','front','back')):
                    raise ValueError('Format 1 cannot contain version-2 lens fields.')
                raw['geometry_version']='legacy_biconvex_v1'
        else:
            if cls is SourceObject:
                if not isinstance(raw.get('profile'),str) or not isinstance(raw.get('time'),dict):
                    raise ValueError('Format-2 sources need explicit profile and time definitions.')
                if set(raw['time'])!={'mode','start_time','duration'}:
                    raise ValueError('Source time fields must be explicit and complete.')
                raw['time']=SourceTime(**raw['time'])
            elif cls is LensObject:
                if 'geometry_version' not in raw:raise ValueError('Format-2 lens geometry version is missing.')
                for name in ('front','back'):
                    if raw.get(name) is not None:raw[name]=LensSurface(**raw[name])
        obj=cls(**_tuples(raw))
        if semantics is not None and (version==1 or semantics!=obj.amplitude_semantics):
            raise ValueError('Source amplitude semantics do not match its profile/version.')
        objects.append(obj)
    return tuple(objects)


def _parse_scene_project(scene,assets):
    if not isinstance(scene,dict):raise ValueError('Reference scene must be an object.')
    scene=dict(scene)
    version=scene.pop('version',1)
    scene_format=scene.pop('format',None)
    if type(version) is not int or version not in (1,2) or (version==2 and scene_format!='wave-studio-scene'):
        raise ValueError('Unsupported reference scene format.')
    if 'assets' in scene:
        if version!=2:raise ValueError('Legacy scenes cannot contain mask assets.')
        assets=merge_assets(assets,decode_assets(scene.pop('assets')))
    if set(scene)!=set(SCENE_KEYS):raise ValueError('Reference physical scene fields are invalid.')
    scene['objects']=_objects(scene['objects'],version)
    scene['settings']=SimulationSettings(**scene['settings'])
    return Project(**scene,assets=assets).validate()


def _scene_project(scene,assets):
    try:return _parse_scene_project(scene,assets)
    except (KeyError,TypeError,AttributeError,OverflowError,RecursionError) as error:
        raise ValueError(f'Invalid reference scene: {error}') from error


def scene_from_data(data):
    """Read an independently exported physical scene, with its embedded assets."""
    _finite_tree(data)
    project=_scene_project(data,())
    describe_project(project)
    return project


def validate_reference(ref,assets=()):
    _finite_tree(ref)
    if not isinstance(ref,dict) or ref.get('status')!='complete':raise ValueError('Only completed reference profiles may be stored.')
    if not isinstance(ref.get('metadata'),dict) or not all(k in ref['metadata'] for k in ('scene','run_id','engine_version','grid','dt','backend','dtype','time')):
        raise ValueError('Reference origin metadata is missing.')
    _scene_project(ref['metadata']['scene'],assets)
    values,axis,positions=ref.get('values'),ref.get('axis'),ref.get('positions')
    if not isinstance(values,list) or not 1<=len(values)<=2048 or not isinstance(axis,list) or len(axis)!=len(values) or not isinstance(positions,list) or len(positions)!=len(values):
        raise ValueError('Reference profile dimensions are invalid.')
    def number(v):return not isinstance(v,bool) and isinstance(v,(int,float)) and math.isfinite(v)
    if any(not number(v) or v<0 for v in values):raise ValueError('Reference intensities must be nonnegative finite numbers.')
    if 'field_values' in ref:
        samples=ref['field_values'];time=ref.get('field_time')
        if not isinstance(samples,list) or len(samples)!=len(values) or any(not number(v) for v in samples):
            raise ValueError('Reference field samples must be finite numbers matching the sampling path.')
        if not number(time) or time<0:raise ValueError('Reference field snapshot time is invalid.')
    if any(not isinstance(p,list) or len(p)!=2 or any(not number(v) for v in p) for p in positions):
        raise ValueError('Reference coordinates are invalid.')
    if any(not number(v) for v in axis) or any(b<a for a,b in zip(axis,axis[1:])):raise ValueError('Reference axis must be ordered.')
    if not number(ref.get('duration')) or ref['duration']<=0 or type(ref.get('sample_count')) is not int or ref['sample_count']<1:
        raise ValueError('Reference measurement metadata is invalid.')


def from_data(data,version=FORMAT_VERSION,*,validate_runtime=True):
    try:
        if type(version) is not int or version not in (1,2):raise ValueError('Unsupported project data version.')
        _finite_tree(data)
        data=dict(data)
        if 'loaded_format' in data:raise ValueError('File provenance cannot be supplied as project content.')
        if version==1:
            if 'assets' in data:raise ValueError('Format 1 cannot contain mask assets.')
            assets=()
        else:
            assets=decode_assets(data.pop('assets'))
        data['objects']=_objects(data['objects'],version)
        data['settings']=SimulationSettings(**data['settings'])
        data['display']=DisplaySettings(**data['display'])
        raw_detectors=data.get('detectors',[])
        raw_references=data.get('references',[])
        if not isinstance(raw_detectors,list) or len(raw_detectors)>16 or not isinstance(raw_references,list) or len(raw_references)>4:
            raise ValueError('Limit: 16 detectors and 4 references.')
        data['detectors']=tuple(DetectorObject(**_tuples(d)) for d in raw_detectors)
        data['references']=tuple(raw_references)
        data['assets']=assets
        project=Project(**data,loaded_format=version).validate()
        describe_project(project)
        for ref in project.references:
            if 'assets' in ref.get('metadata',{}).get('scene',{}):
                raise ValueError('Project references must use the shared project asset table.')
            validate_reference(ref,assets)
        # Preserve established runtime admission for all legacy-executable scenes.
        if validate_runtime and not runtime_unavailable(project):compile_project(project)
        return project
    except (KeyError,TypeError,AttributeError,OverflowError,RecursionError) as error:
        raise ValueError(f'Invalid project content: {error}') from error


def bounded_json(data,indent=2):
    _finite_tree(data)
    chunks=[];size=0
    for piece in json.JSONEncoder(indent=indent,allow_nan=False).iterencode(data):
        encoded=piece.encode('utf8');size+=len(encoded)
        if size>MAX_FILE_BYTES:raise ValueError('Project/export exceeds the 32 MiB file limit.')
        chunks.append(encoded)
    return b''.join(chunks)


def encode(project):
    project.validate()
    describe_project(project)
    for reference in project.references:
        if 'assets' in reference.get('metadata',{}).get('scene',{}):
            raise ValueError('Project references must use the shared project asset table.')
        validate_reference(reference,project.assets)
    return bounded_json({'format':'wave-studio','version':FORMAT_VERSION,'project':project_data(project)})


def _unique_object(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError('Duplicate JSON key: '+key)
        result[key]=value
    return result


def decode(raw,*,validate_runtime=True):
    if not isinstance(raw,(bytes,bytearray,str)):raise ValueError('Project input must be JSON bytes or text.')
    if len(raw)>MAX_FILE_BYTES:raise ValueError('Project exceeds the 32 MiB file limit.')
    if isinstance(raw,str):
        try:raw=raw.encode('utf8')
        except UnicodeError as error:raise ValueError('Project input is not valid UTF-8 text.') from error
    if len(raw)>MAX_FILE_BYTES:raise ValueError('Project exceeds the 32 MiB file limit.')
    try:
        data=json.loads(raw,object_pairs_hook=_unique_object)
        if data.get('format')!='wave-studio' or type(data.get('version')) is not int or data['version'] not in (1,2):
            raise ValueError('Unsupported Wave Studio project version.')
        if set(data)!={'format','version','project'}:raise ValueError('Invalid project envelope fields.')
        return from_data(data['project'],data['version'],validate_runtime=validate_runtime)
    except (json.JSONDecodeError,UnicodeError,TypeError,AttributeError,KeyError,RecursionError) as error:
        raise ValueError(f'Cannot read project: {error}') from error


def atomic_write(path,content):
    path=Path(path)
    temp=None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent,prefix='.'+path.name,suffix='.tmp',delete=False) as stream:
            temp=Path(stream.name)
            stream.write(content);stream.flush();os.fsync(stream.fileno())
        os.replace(temp,path)
    finally:
        if temp is not None and temp.exists():temp.unlink()


def save(path,project):atomic_write(path,encode(project))
def load(path,*,validate_runtime=True):
    with Path(path).open('rb') as stream:return decode(stream.read(MAX_FILE_BYTES+1),validate_runtime=validate_runtime)
