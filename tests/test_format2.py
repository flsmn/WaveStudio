"""Format-2 contracts: migration, shared assets, provenance and hostile inputs."""
from copy import deepcopy
from dataclasses import FrozenInstanceError,replace
from importlib.resources import files
import base64
import json
from pathlib import Path
import zlib

import numpy as np
import pytest
from wave_sim2d.config import Grid,Source,Material,Wall
from wave_sim2d.geometry import prepare_scene,lens_vertices
from wave_studio.domain.assets import MaskAsset,asset_table,prune_assets
from wave_studio.domain.profiles import SourceTime,LensSurface,LENS_SHAPES
from wave_studio.domain.project import (Project,SourceObject,RasterMaskObject,LensObject,DetectorObject)
from wave_studio.domain.history import History,with_current_references
from wave_studio.persistence.projects import encode,decode,save,load,physical_data,scene_data
from wave_studio.persistence.exports import export_csv,export_metadata
from wave_studio.persistence.mask_assets import decode_assets
from wave_studio.simulation.specifications import describe_project
from wave_studio.simulation.compiler import compile_project


def mask_project():
    asset=MaskAsset.from_array([[1,0,0],[0,1,1]])
    mask=RasterMaskObject(asset_hash=asset.digest,width=6,height=4)
    return Project(objects=(mask,),assets=(asset,))


def reference(project):
    return {'status':'complete','detector_id':'detector','measurement_revision':0,'begin':1.,
            'duration':2.,'elapsed':2.,'sample_count':4,'axis':[0.,1.],
            'positions':[[2.,3.],[2.,4.]],'values':[.1,.2],
            'metadata':{'scene':physical_data(project),'run_id':'old-run','engine_version':'0.1.0.dev5',
                        'grid':{'nx':256,'ny':256},'dt':.0625,'backend':'cpu','dtype':'float32','time':3.}}


def test_source_profiles_time_and_amplitude_semantics_roundtrip():
    sources=[]
    for profile in ('point','line','uniform','gaussian'):
        for mode in ('continuous','pulse'):
            sources.append(SourceObject(profile=profile,start=(24.,24.),end=(24.,28.) if profile=='line' else None,
                           time=SourceTime(mode,8.,8.),angle=.3,amplitude=1.7,phase=.4))
    project=Project(settings=replace(Project().settings,width=48,height=48),objects=tuple(sources))
    restored=decode(encode(project))
    assert restored==project
    wire=json.loads(encode(project))
    assert wire['version']==2
    assert [o['amplitude_semantics'] for o in wire['project']['objects']]==[
        'integrated_forcing','integrated_forcing','forcing_per_length','forcing_per_length',
        'incident_field','incident_field','incident_field','incident_field']
    assert describe_project(restored).objects[7].time==SourceTime('pulse',8.,8.)
    with pytest.raises(FrozenInstanceError):restored.objects[0].time.duration=4.
    assert len(compile_project(restored).sources)==8


@pytest.mark.parametrize('shape',LENS_SHAPES)
def test_two_surface_lenses_roundtrip_without_legacy_reinterpretation(shape):
    lens=LensObject.general(shape,angle=.47,x=18.,y=16.)
    project=Project(objects=(lens,))
    assert decode(encode(project))==project
    spec=describe_project(project).objects[0]
    assert spec.geometry_version=='two_surface_v1' and spec.front==lens.front
    assert (compile_project(project).refractive_index>1).any()


@pytest.mark.parametrize('source',[
    SourceObject(profile='point',end=(10.,12.)),SourceObject(profile='line'),
    SourceObject(profile='unknown'),SourceObject(profile='gaussian',waist_radius=3.9),
    SourceObject(time=SourceTime('pulse',0,3.99)),SourceObject(time=SourceTime(start_time=-1)),
    SourceObject(time=SourceTime('other')),SourceObject(time=SourceTime(duration=float('inf'))),
])
def test_invalid_source_definitions_are_rejected(source):
    with pytest.raises(ValueError):encode(Project(objects=(source,)))


@pytest.mark.parametrize('lens',[
    LensObject.general(thickness=.1),LensObject.general(front=LensSurface('spherical',4.)),
    LensObject.general(back=LensSurface('plane',12.)),LensObject.general(thickness=-1.),
    LensObject(geometry_version='unknown'),LensObject(thickness=2.),
    LensObject.general(front=LensSurface('spherical',float('inf'))),
])
def test_invalid_lens_surfaces_or_crossing_are_rejected(lens):
    with pytest.raises(ValueError):encode(Project(objects=(lens,)))


def test_asset_is_canonical_immutable_shared_and_self_contained(tmp_path):
    project=mask_project();asset=project.assets[0]
    assert asset.packed==b'\x8c'  # row-major, MSB first, with two zero padding bits
    np.testing.assert_array_equal(asset.to_array(),[[1,0,0],[0,1,1]])
    assert not asset.to_array().flags.writeable
    with pytest.raises(FrozenInstanceError):asset.width=9
    project=replace(project,objects=project.objects+(replace(project.objects[0],id='second',mode='material'),))
    path=tmp_path/'portable.wave.json';save(path,project)
    wire=json.loads(path.read_bytes())
    assert len(wire['project']['assets'])==1
    assert all(o['asset_hash']==asset.digest for o in wire['project']['objects'])
    restored=load(path)
    assert restored==project
    specs=describe_project(restored).objects
    assert specs[0].packed is specs[1].packed is restored.assets[0].packed
    assert not list(tmp_path.glob('*.png'))


def test_frozen_reference_retains_deleted_mask_and_csv_resolves_assets(tmp_path):
    original=mask_project();held=reference(original)
    current=replace(original,objects=(),references=(held,))
    current=prune_assets(current)
    assert current.assets==original.assets
    restored=decode(encode(current))
    assert restored.references[0]==held
    assert 'assets' not in held['metadata']['scene']
    path=tmp_path/'reference.csv'
    export_csv(path,held,assets=restored.assets)
    exported=json.loads(path.read_text().splitlines()[1].removeprefix('# metadata: '))
    exported_scene=exported['metadata']['scene']
    assert decode_assets(exported_scene['assets'])==original.assets
    assert exported_scene['objects'][0]['asset_hash']==original.assets[0].digest
    assert held==reference(original)
    with pytest.raises(ValueError,match='missing mask'):export_csv(path,held)
    assert prune_assets(replace(current,references=())).assets==()
    assert 'assets' in scene_data(original)
    # The same resolver is used by PNG metadata, independent of image encoding.
    assert export_metadata(held['metadata'],restored.assets)['scene']==exported_scene


def test_history_counts_shared_backings_evicts_and_preserves_recent_references(monkeypatch):
    import wave_studio.domain.history as history_module
    monkeypatch.setattr(history_module,'HISTORY_MASK_BYTES',4)
    history=History();project=Project(objects=())
    for i in range(12):
        asset=MaskAsset(8,1,bytes([i]))
        candidate=replace(project,name=str(i),assets=(asset,))
        history.push(project,candidate);project=candidate
        assert history.mask_bytes<=4
    assert len(history.undo_stack)<12
    retained=history.mask_bytes
    history.undo();assert history.mask_bytes==retained
    history.redo();assert history.mask_bytes==retained
    common=mask_project();shared=History()
    for i in range(120):shared.push(common,replace(common,name=str(i)))
    assert len(shared.undo_stack)==100 and shared.mask_bytes==1
    first=MaskAsset(16,1,b'\x80\x00')
    copied=MaskAsset(16,1,bytes(bytearray(first.packed)))
    separate=History()
    separate.push(Project(name='Before',objects=(),assets=(first,)),Project(name='After',objects=(),assets=(copied,)))
    assert first.digest==copied.digest and separate.mask_bytes==4
    empty=Project(id=common.id,objects=())
    frozen=replace(common,references=(reference(common),))
    target=with_current_references(empty,frozen).validate()
    assert target.objects==() and target.references==frozen.references and target.assets==common.assets


def expected_v1_scene(data):
    s=data['settings']
    grid=Grid(round(s['width']/s['dx']),round(s['height']/s['dx']),s['dx'],s['dx']*s['courant'],s['border_width'],s['border_rate'])
    materials=[];walls=[];sources=[]
    for raw in data['objects']:
        obj={k:v for k,v in raw.items() if k not in ('type','id','name')}
        if raw['type']=='SourceObject':
            obj['start']=tuple(obj['start'])
            if obj.get('end') is not None:obj['end']=tuple(obj['end'])
            sources.append(Source(**obj))
        elif raw['type']=='WallObject':walls.append(Wall(**obj))
        elif raw['type']=='LensObject':
            vertices=lens_vertices(obj['x'],obj['y'],obj['radius'],obj['aperture'],obj['angle'])
            materials.append(Material(vertices,obj['refractive_index'],obj['damping_rate']))
        elif raw['type']=='MaterialObject':
            materials.append(Material(tuple(tuple(p) for p in obj['vertices']),obj['refractive_index'],obj['damping_rate']))
    return prepare_scene(grid,materials,walls,sources)


@pytest.mark.parametrize('name',['double-slit','refraction','biconvex-lens'])
def test_v1_examples_migrate_without_changing_prepared_physics_or_original(tmp_path,name):
    raw=files('wave_studio').joinpath('data','examples',name+'.wave.json').read_bytes()
    envelope=json.loads(raw);assert envelope['version']==1
    legacy=envelope['project']
    # An actual historical reference: retain its scene and metadata verbatim.
    scene={k:deepcopy(legacy[k]) for k in ('id','name','reference_length','settings','objects')}
    held=reference(Project());held['metadata'].update(scene=scene,engine_version='0.1.0.dev1',historical_measurement='finite-window-u2')
    legacy['references']=[held]
    raw=json.dumps(envelope).encode()
    path=tmp_path/'legacy.wave.json';path.write_bytes(raw)
    project=load(path)
    assert path.read_bytes()==raw and project.loaded_format==1
    assert project.references[0]==held
    for obj in project.objects:
        if isinstance(obj,SourceObject):assert obj.time==SourceTime() and obj.profile==('point' if obj.end is None else 'line')
        if isinstance(obj,LensObject):assert obj.geometry_version=='legacy_biconvex_v1'
    before=expected_v1_scene(legacy);after=compile_project(project)
    for name in ('refractive_index','material_damping','border_damping','walls'):
        np.testing.assert_array_equal(getattr(before,name),getattr(after,name))
    for old,new in zip(before.sources,after.sources):
        np.testing.assert_array_equal(old.indices,new.indices)
        np.testing.assert_array_equal(old.weights,new.weights)
        assert (old.omega,old.amplitude,old.phase)==(new.omega,new.amplitude,new.phase)
    saved=encode(project)
    assert json.loads(saved)['version']==2 and decode(saved)==project
    assert decode(saved).references[0]==held


@pytest.mark.parametrize('damage',['hash','padding','dimensions','encoding','missing','trailing','truncated','bomb','base64','extra_padding'])
def test_bad_mask_assets_are_rejected_before_project_replacement(damage):
    project=mask_project();data=json.loads(encode(project))
    key=project.assets[0].digest;entry=data['project']['assets'][key]
    if damage=='hash':entry['payload']=base64.b64encode(zlib.compress(b'\x00')).decode()
    elif damage=='padding':entry['payload']=base64.b64encode(zlib.compress(b'\x8d')).decode()
    elif damage=='dimensions':entry['width']=True
    elif damage=='encoding':entry['encoding']='future-encoding'
    elif damage=='missing':data['project']['assets']={}
    elif damage=='trailing':entry['payload']=base64.b64encode(zlib.compress(b'\x8c')+zlib.compress(b'\x00')).decode()
    elif damage=='truncated':entry['payload']=base64.b64encode(zlib.compress(b'\x8c')[:-1]).decode()
    elif damage=='bomb':entry['payload']=base64.b64encode(zlib.compress(b'x'*100000)).decode()
    elif damage=='base64':entry['payload']='!!!!'
    else:entry['payload']+='===='
    with pytest.raises(ValueError):decode(json.dumps(data))
    assert project.assets[0].packed==b'\x8c'


def test_aggregate_mask_limits_precede_any_decompression(monkeypatch):
    import wave_studio.persistence.mask_assets as codec
    def never():raise AssertionError('Decompression must not start before complete asset preflight')
    monkeypatch.setattr(codec.zlib,'decompressobj',never)
    entry={'width':2048,'height':2048,'encoding':codec.ENCODING,'payload':''}
    with pytest.raises(ValueError,match='16,000,000'):decode_assets({f'{i:064x}':entry for i in range(4)})
    with pytest.raises(ValueError,match='256'):decode_assets({f'{i:064x}':entry for i in range(257)})


def test_duplicate_json_hashes_unknown_versions_and_missing_temporal_schema():
    payload=encode(mask_project()).decode()
    duplicated=payload.replace('"version": 2','"version": 2, "version": 2',1)
    with pytest.raises(ValueError,match='Duplicate'):decode(duplicated)
    data=json.loads(encode(Project()))
    data['project']['objects'][0].pop('time')
    with pytest.raises(ValueError,match='explicit'):decode(json.dumps(data))
    for version in (True,3,'2'):
        data=json.loads(encode(Project()));data['version']=version
        with pytest.raises(ValueError):decode(json.dumps(data))


def test_file_budget_and_failed_mask_save_preserve_previous_bytes(tmp_path,monkeypatch):
    import wave_studio.persistence.projects as persistence
    original=mask_project();path=tmp_path/'recovery.wave.json';save(path,original)
    before=path.read_bytes()
    with monkeypatch.context() as scoped:
        scoped.setattr(persistence.os,'replace',lambda *args:(_ for _ in ()).throw(OSError('disk failed')))
        with pytest.raises(OSError):save(path,replace(original,name='Changed'))
    assert path.read_bytes()==before and len(list(tmp_path.iterdir()))==1
    with monkeypatch.context() as scoped:
        scoped.setattr(persistence,'MAX_FILE_BYTES',128)
        with pytest.raises(ValueError,match='32 MiB'):save(path,original)
        with pytest.raises(ValueError,match='32 MiB'):load(path)
    assert path.read_bytes()==before
    assert load(path)==original


def test_mask_edit_interns_assets_and_preserves_reference_ownership_at_budget(monkeypatch):
    import wave_studio.domain.assets as assets_module
    from wave_studio.domain.assets import replace_mask_asset
    monkeypatch.setattr(assets_module,'MAX_ASSET_PIXELS',6)
    original=mask_project();obj=original.objects[0]
    asset=MaskAsset.from_array([[0,1,0],[1,0,0]])
    changed=replace_mask_asset(original,obj.id,asset)
    assert changed.assets==(asset,) and original.assets[0].packed==b'\x8c'
    # Returning to identical content reuses the existing immutable allocation.
    duplicate=MaskAsset(asset.width,asset.height,bytes(bytearray(asset.packed)))
    assert replace_mask_asset(changed,obj.id,duplicate).assets[0] is asset
    held=replace(original,references=(reference(original),))
    with pytest.raises(ValueError,match='pixel'):replace_mask_asset(held,obj.id,asset)
    assert held.objects[0].asset_hash==original.assets[0].digest
    monkeypatch.setattr(assets_module,'MAX_ASSET_PIXELS',12)
    changed=replace_mask_asset(held,obj.id,asset)
    assert set(a.digest for a in changed.assets)=={asset.digest,original.assets[0].digest}
    assert decode(encode(changed)).references==held.references


def test_standalone_scene_roundtrip_is_independent_of_project_asset_registry():
    from wave_studio.persistence.projects import scene_from_data
    project=mask_project()
    standalone=json.loads(json.dumps(scene_data(project)))
    restored=scene_from_data(standalone)
    assert restored.objects==project.objects and restored.assets==project.assets
    standalone['assets']={}
    with pytest.raises(ValueError,match='missing mask'):scene_from_data(standalone)


def test_duplicate_asset_hash_and_overdeep_json_are_rejected():
    project=mask_project();raw=encode(project).decode();key=project.assets[0].digest
    entry=json.dumps(json.loads(raw)['project']['assets'][key])
    # Two entries with the same hash must fail before the parser can overwrite one.
    duplicate=raw.replace('"assets": {','"assets": {"'+key+'": '+entry+',',1)
    with pytest.raises(ValueError,match='Duplicate'):decode(duplicate)
    with pytest.raises(ValueError):decode('['*1500+'0'+']'*1500)
    malformed=json.loads(encode(Project()))
    malformed['project']['objects'][0]['time']={}
    with pytest.raises(ValueError,match='explicit'):decode(json.dumps(malformed))
