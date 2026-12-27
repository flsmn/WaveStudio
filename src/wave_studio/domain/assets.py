"""Immutable, content-addressed binary masks; no images or device tensors."""
from dataclasses import dataclass, field
import hashlib

MAX_MASK_AXIS = 2048
MAX_ASSET_PIXELS = 16_000_000
MAX_ASSETS = 256
HISTORY_MASK_BYTES = 64*1024**2


def mask_dimensions(width, height):
    if any(type(v) is not int or not 1 <= v <= MAX_MASK_AXIS for v in (width,height)):
        raise ValueError('Mask dimensions must be whole numbers between 1 and 2048.')
    return (width*height+7)//8


@dataclass(frozen=True, slots=True)
class MaskAsset:
    width: int
    height: int
    packed: bytes
    digest: str = field(init=False)

    def __post_init__(self):
        expected = mask_dimensions(self.width,self.height)
        if type(self.packed) is not bytes or len(self.packed) != expected:
            raise ValueError('Mask packed length does not match its dimensions.')
        padding = (-self.width*self.height)%8
        if padding and self.packed[-1] & ((1<<padding)-1):
            raise ValueError('Mask padding bits must be zero.')
        digest = hashlib.sha256(f'wave-mask-v1\n{self.width}\n{self.height}\n'.encode('ascii'))
        digest.update(self.packed)
        object.__setattr__(self,'digest',digest.hexdigest())

    @classmethod
    def from_array(cls, pixels):
        import numpy as np
        array = np.asarray(pixels)
        if array.ndim != 2:
            raise ValueError('A mask needs a two-dimensional binary array.')
        height,width = array.shape
        mask_dimensions(width,height)
        if array.dtype.kind not in 'buif' or not np.all((array==0)|(array==1)):
            raise ValueError('Mask pixels must be binary, zero or one.')
        return cls(width,height,np.packbits(array.astype(bool),bitorder='big').tobytes())

    def to_array(self):
        import numpy as np
        result = np.unpackbits(np.frombuffer(self.packed,dtype=np.uint8),count=self.width*self.height,
                               bitorder='big').reshape(self.height,self.width).astype(bool)
        result.setflags(write=False)
        return result


def asset_table(assets):
    if not isinstance(assets,tuple) or len(assets)>MAX_ASSETS:
        raise ValueError('A project supports at most 256 unique mask assets.')
    table = {}
    pixels = 0
    for asset in assets:
        if not isinstance(asset,MaskAsset) or asset.digest in table:
            raise ValueError('Mask assets must be valid and have distinct hashes.')
        pixels += asset.width*asset.height
        if pixels>MAX_ASSET_PIXELS:
            raise ValueError('Mask assets exceed the 16,000,000 pixel project/reference limit.')
        table[asset.digest] = asset
    return table


def object_asset_hashes(objects):
    from .project import RasterMaskObject
    return {o.asset_hash for o in objects if isinstance(o,RasterMaskObject)}


def reference_asset_hashes(references):
    hashes = set()
    for reference in references:
        if not isinstance(reference,dict) or not isinstance(reference.get('metadata'),dict):
            raise ValueError('Reference metadata must be an object.')
        scene = reference.get('metadata',{}).get('scene',{})
        if not isinstance(scene,dict):
            raise ValueError('Reference scene must be an object.')
        for obj in scene.get('objects',[]):
            if isinstance(obj,dict) and obj.get('type')=='RasterMaskObject':
                value = obj.get('asset_hash')
                if not isinstance(value,str):
                    raise ValueError('Reference mask hash is missing.')
                hashes.add(value)
    return hashes


def merge_assets(*collections):
    # Reuse the first immutable instance for each hash across edits/references.
    table = {}
    for assets in collections:
        for asset in assets:
            table.setdefault(asset.digest,asset)
    result = tuple(table.values())
    asset_table(result)
    return result


def prune_assets(project):
    from dataclasses import replace
    used = object_asset_hashes(project.objects)|reference_asset_hashes(project.references)
    return replace(project,assets=tuple(a for a in project.assets if a.digest in used))


def replace_mask_asset(project,object_id,asset):
    """Commit one immutable mask edit, retaining assets held by references.

    Filter unreachable old content BEFORE checking the aggregate pixel budget;
    replacing a full-budget mask must not count the obsolete version twice.
    """
    from dataclasses import replace
    from .project import RasterMaskObject
    if not isinstance(asset,MaskAsset):raise ValueError('Expected an immutable mask asset.')
    target=next((o for o in project.objects if o.id==object_id and isinstance(o,RasterMaskObject)),None)
    if target is None:raise ValueError('Mask object was not found.')
    objects=tuple(replace(o,asset_hash=asset.digest) if o.id==object_id else o for o in project.objects)
    used=object_asset_hashes(objects)|reference_asset_hashes(project.references)
    table={a.digest:a for a in project.assets}
    table.setdefault(asset.digest,asset)
    result=replace(project,objects=objects,assets=tuple(a for key,a in table.items() if key in used))
    return result.validate()
