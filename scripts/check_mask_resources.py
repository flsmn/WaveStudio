"""Maximum admitted PNG/canonical conversion, separate from native interaction QA."""
import argparse,gc,hashlib,json,platform,resource,time
from pathlib import Path
from PySide6.QtCore import QCoreApplication,Qt
from PySide6.QtGui import QImage
from wave_studio.persistence.image_import import inspect_image,decode_image,threshold_mask

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output-dir',type=Path,required=True)
    args=parser.parse_args();args.output_dir.mkdir(parents=True,exist_ok=True)
    policy_path=ROOT/'validation/plans/v02-mask-resource-v1.json';policy=json.loads(policy_path.read_text())
    app=QCoreApplication.instance() or QCoreApplication([])
    source=args.output_dir/'max-input.png'
    image=QImage(policy['source_axis'],policy['source_axis'],QImage.Format.Format_RGBA8888);image.fill(Qt.GlobalColor.black)
    if not image.save(str(source),'PNG'):raise RuntimeError('Could not create maximum-size fixture.')
    del image;gc.collect();start=time.perf_counter()
    info=inspect_image(source);axis=policy['canonical_axis']
    reserved=2*len(info.data)+info.width*info.height*info.bytes_per_pixel+axis*axis*10+22*1024**2
    planes=decode_image(info,axis,axis,allow_resize=True);asset=threshold_mask(planes)
    assert asset.width==axis and asset.height==axis and all(b==255 for b in asset.packed)
    rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    rss_bytes=int(rss if platform.system()=='Darwin' else rss*1024)
    result={'policy':policy,'platform':platform.platform(),'source_pixels':[info.width,info.height],
            'canonical_pixels':[asset.width,asset.height],'input_bytes':len(info.data),
            'reserved_working_bytes':reserved,'peak_rss_bytes':rss_bytes,'elapsed_seconds':time.perf_counter()-start,
            'mask_hash':asset.digest,'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
                for p in (Path(__file__),policy_path,ROOT/'src/wave_studio/persistence/image_import.py')},
            'passed':reserved<=policy['working_limit_bytes'] and rss_bytes<=policy['standalone_peak_rss_limit_bytes']}
    source.unlink()
    (args.output_dir/'mask-resource-results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2));return 0 if result['passed'] else 1


if __name__=='__main__':raise SystemExit(main())
