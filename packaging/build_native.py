"""Build a native application from an explicitly supplied pair of wheels."""
import argparse
import hashlib
import json
import tomllib
import zipfile
from email.parser import BytesParser
import os
from pathlib import Path
import shutil
import subprocess
import sys

parser=argparse.ArgumentParser()
parser.add_argument('--engine-wheel',type=Path,required=True)
parser.add_argument('--studio-wheel',type=Path,required=True)
parser.add_argument('--distpath',type=Path,help='Separate output folder to preserve an existing/running bundle.')
args=parser.parse_args()
root=Path(__file__).resolve().parents[1]
wheels=[p.resolve(strict=True) for p in (args.engine_wheel,args.studio_wheel)]
if any(p.suffix!='.whl' for p in wheels):parser.error('Both inputs must be wheel files.')
def wheel_metadata(path):
    with zipfile.ZipFile(path) as archive:
        names = [n for n in archive.namelist() if n.endswith('.dist-info/METADATA')]
        if len(names) != 1:
            parser.error('Expected one distribution metadata file per wheel.')
        return BytesParser().parsebytes(archive.read(names[0]))

engine, studio = map(wheel_metadata, wheels)
project = tomllib.loads((root / 'pyproject.toml').read_text())['project']
if engine['Name'] != 'wave-simulator-2d' or studio['Name'] != 'wave-studio':
    parser.error('Supply engine and Studio wheels in the indicated order.')
if studio['Version'] != project['version'] or f"wave-simulator-2d=={engine['Version']}" not in (studio.get_all('Requires-Dist') or []):
    parser.error('Wheel versions must match the Studio source version and exact engine pin.')
if f"wave-simulator-2d=={engine['Version']}" not in project['dependencies']:
    parser.error('Engine wheel differs from source engine pin.')
identity = {'studio_version': studio['Version'], 'engine_version': engine['Version'],
            'wheel_sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in wheels},
            'example_sha256': {}}
with zipfile.ZipFile(wheels[1]) as archive:
    for name in archive.namelist():
        if name.startswith('wave_studio/data/examples/') and name.endswith('.json'):
            identity['example_sha256'][Path(name).name] = hashlib.sha256(archive.read(name)).hexdigest()

stage=root/'build'/'wheel-runtime'
# This is exclusively a generated staging directory owned by this build script.
if stage.exists():shutil.rmtree(stage)
stage.mkdir(parents=True)
subprocess.run([sys.executable,'-m','pip','install','--no-deps','--target',str(stage),*[str(p) for p in wheels]],check=True)
(stage/'wave_studio'/'build-identity.json').write_text(json.dumps(identity, indent=2)+'\n')
env={**os.environ,'PYINSTALLER_CONFIG_DIR':str(root/'.pyinstaller')}
command=[sys.executable,'-m','PyInstaller','--noconfirm']
if args.distpath:command+=['--distpath',str(args.distpath.resolve())]
subprocess.run([*command,str(root/'packaging'/'wave-studio.spec')],cwd=root,env=env,check=True)
