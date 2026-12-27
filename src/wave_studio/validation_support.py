"""Source/data identity and resource observations for opt-in local acceptance."""
import hashlib,json,platform,resource,sys
from pathlib import Path
import torch
import wave_sim2d


def runtime_hashes():
    if getattr(sys, 'frozen', False):
        # The bundle contains compiled modules. Report the identity of the
        # supplied wheels recorded at build time, and check bundled examples.
        manifest = Path(sys._MEIPASS) / 'wave_studio' / 'build-identity.json'
        identity = json.loads(manifest.read_text())
        for name, digest in identity['example_sha256'].items():
            data = (manifest.parent / 'data' / 'examples' / name).read_bytes()
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError('Bundled example differs from wheel: ' + name)
        return identity
    root=Path(__file__).resolve().parents[2];engine=Path(wave_sim2d.__file__).resolve().parents[1]
    paths=sorted((root/'src').rglob('*.py'))+sorted((root/'src/wave_studio/data/examples').glob('*.json'))+sorted((engine/'wave_sim2d').glob('*.py'))+[root/'pyproject.toml',engine/'pyproject.toml']
    return {str(p.relative_to(root.parent)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def memory_sample():
    rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result={'rss_peak_bytes':int(rss if platform.system()=='Darwin' else rss*1024)}
    if torch.backends.mps.is_available():result.update(mps_current_bytes=torch.mps.current_allocated_memory(),mps_driver_bytes=torch.mps.driver_allocated_memory())
    return result


def write_report(path,result):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(result,indent=2)+'\n')
