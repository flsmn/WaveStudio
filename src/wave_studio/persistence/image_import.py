"""Bounded Qt PNG/JPEG decoding outside the GUI; model stores only binary bits."""
from dataclasses import dataclass
from pathlib import Path
import numpy as np
from PySide6.QtCore import QByteArray,QBuffer,QIODevice,QSize,Qt
from PySide6.QtGui import QImage,QImageReader,QImageIOHandler
from wave_studio.domain.assets import MaskAsset,mask_dimensions

MAX_INPUT_BYTES=16*1024**2
MAX_DECODE_AXIS=4096
WORK_BYTES=128*1024**2
# Process-wide Qt guard complements explicit source/target/allocation checks.
QImageReader.setAllocationLimit(128)


@dataclass(frozen=True)
class ImageInfo:
    data: bytes
    format: str
    width: int
    height: int
    transformation: int
    bytes_per_pixel: int = 4


@dataclass(frozen=True)
class ImagePlanes:
    grey: np.ndarray
    alpha: np.ndarray


def _reader(data):
    buffer=QBuffer();buffer.setData(QByteArray(data));buffer.open(QIODevice.OpenModeFlag.ReadOnly)
    reader=QImageReader(buffer);reader.setAutoTransform(True)
    return buffer,reader


def inspect_image(path):
    with Path(path).open('rb') as stream:data=stream.read(MAX_INPUT_BYTES+1)
    if len(data)>MAX_INPUT_BYTES:raise ValueError('Image exceeds the 16 MiB input limit.')
    buffer,reader=_reader(data)
    kind=bytes(reader.format()).decode('ascii','replace').lower()
    if kind not in ('png','jpg','jpeg'):raise ValueError('Choose a PNG or JPEG image.')
    size=reader.size()
    if not size.isValid() or min(size.width(),size.height())<1:raise ValueError('Image dimensions are invalid.')
    if max(size.width(),size.height())>MAX_DECODE_AXIS:
        raise ValueError('Source images may be at most 4096 pixels per axis. Resize this image before importing.')
    transform=reader.transformation().value
    w,h=size.width(),size.height()
    if transform & 4:w,h=h,w
    depth=max(32,QImage.toPixelFormat(reader.imageFormat()).bitsPerPixel())
    return ImageInfo(data,kind,w,h,transform,(depth+7)//8)


def decode_image(info,width,height,allow_resize=False,cancel=None):
    mask_dimensions(width,height)
    if (width,height)!=(info.width,info.height) and not allow_resize:
        raise ValueError('Select Resize image explicitly to change the canonical mask resolution.')
    if width>info.width or height>info.height:raise ValueError('Import cannot create image detail by upscaling.')
    # Include a previous GUI plane cache / in-flight result and preview staging.
    reserve=2*len(info.data)+info.width*info.height*info.bytes_per_pixel+width*height*10+22*1024**2
    if reserve>WORK_BYTES:raise ValueError('Import workspace exceeds 128 MiB. Choose a smaller mask resolution.')
    if cancel and cancel.is_set():raise ValueError('Import cancelled.')
    buffer,reader=_reader(info.data)
    # setScaledSize precedes auto orientation. No Qt 6.12-only API is required.
    sw,sh=(height,width) if info.transformation & 4 else (width,height)
    reader.setScaledSize(QSize(sw,sh))
    image=reader.read()
    if image.isNull():raise ValueError('Could not decode image: '+reader.errorString())
    if image.width()!=width or image.height()!=height:
        raise ValueError('Decoder returned unexpected oriented image dimensions.')
    if cancel and cancel.is_set():raise ValueError('Import cancelled.')
    image=image.convertToFormat(QImage.Format.Format_RGBA8888)
    rgba=np.ndarray((height,width,4),dtype=np.uint8,buffer=image.constBits(),
                    strides=(image.bytesPerLine(),4,1))
    grey=np.empty((height,width),dtype=np.uint8);alpha=np.empty_like(grey)
    for lo in range(0,height,64):
        if cancel and cancel.is_set():raise ValueError('Import cancelled.')
        row=rgba[lo:lo+64]
        grey[lo:lo+64]=((row[:,:,0].astype(np.uint16)*77+row[:,:,1].astype(np.uint16)*150+
                        row[:,:,2].astype(np.uint16)*29+128)>>8).astype(np.uint8)
        alpha[lo:lo+64]=row[:,:,3]
    grey.setflags(write=False);alpha.setflags(write=False)
    return ImagePlanes(grey,alpha)


def threshold_mask(planes,threshold=127,invert=False,alpha_threshold=1):
    if type(threshold) is not int or not 0<=threshold<=255 or type(alpha_threshold) is not int or not 1<=alpha_threshold<=255:
        raise ValueError('Grey threshold is 0–255; alpha threshold is 1–255.')
    selected=planes.grey<=threshold
    if invert:selected=~selected
    selected&=planes.alpha>=alpha_threshold  # alpha zero is always empty, even inverted
    return MaskAsset.from_array(selected)
