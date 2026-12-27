"""Bounded format-2 mask codec. Decode only after aggregate preflight."""
import base64
import binascii
import zlib
from wave_studio.domain.assets import MaskAsset,asset_table,mask_dimensions,MAX_ASSETS,MAX_ASSET_PIXELS

ENCODING = 'bitpack-zlib-base64-v1'


def encode_assets(assets):
    return {key:{'width':a.width,'height':a.height,'encoding':ENCODING,
                 'payload':base64.b64encode(zlib.compress(a.packed)).decode('ascii')}
            for key,a in asset_table(assets).items()}


def decode_assets(raw):
    if not isinstance(raw,dict) or len(raw)>MAX_ASSETS:
        raise ValueError('Invalid mask asset table (maximum 256 assets).')
    total = 0
    specifications = []
    for key,entry in raw.items():
        if not isinstance(key,str) or len(key)!=64 or any(c not in '0123456789abcdef' for c in key):
            raise ValueError('Invalid mask asset hash.')
        if not isinstance(entry,dict) or set(entry)!={'width','height','encoding','payload'}:
            raise ValueError('Invalid mask asset entry.')
        width,height = entry['width'],entry['height']
        expected = mask_dimensions(width,height)
        total += width*height
        if total>MAX_ASSET_PIXELS:
            raise ValueError('Mask assets exceed the 16,000,000 pixel limit.')
        if entry['encoding']!=ENCODING or not isinstance(entry['payload'],str):
            raise ValueError('Unsupported mask asset encoding.')
        # Reject huge compressed inputs before ASCII/Base64/decompression allocations.
        if len(entry['payload'])>4*((2*expected+1024+2)//3):
            raise ValueError('Compressed mask payload exceeds its allocation limit.')
        specifications.append((key,entry,expected))
    assets = []
    for key,entry,expected in specifications:
        try:
            compressed = base64.b64decode(entry['payload'],validate=True)
            if base64.b64encode(compressed).decode('ascii')!=entry['payload']:
                raise ValueError('Mask Base64 must be canonical.')
            decoder = zlib.decompressobj()
            packed = decoder.decompress(compressed,expected+1)
            if len(packed)!=expected or not decoder.eof or decoder.unconsumed_tail or decoder.unused_data:
                raise ValueError('Mask stream has a wrong length, is incomplete or has trailing data.')
            asset = MaskAsset(entry['width'],entry['height'],packed)
            if asset.digest!=key:
                raise ValueError('Mask content hash does not match.')
            assets.append(asset)
        except (binascii.Error,zlib.error,UnicodeError) as error:
            raise ValueError('Invalid compressed mask payload.') from error
    return tuple(assets)
