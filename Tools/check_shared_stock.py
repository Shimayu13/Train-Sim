"""Compare packaged resources, including every train mesh and material tag."""
import argparse
import filecmp
from pathlib import Path
import struct

def resources(app):
    bundle = 'TrainSimKit_TrainSimGraphics.bundle'
    if (app / 'Contents').is_dir():
        return app / 'Contents/Resources' / bundle / 'Contents/Resources'
    return app / bundle

def check(mac, pad):
    left, right = map(resources, (mac, pad))
    def names(folder):
        return {p.name for p in folder.iterdir() if p.is_file() and p.name != 'Info.plist'}
    a,b = names(left), names(right)
    if a != b:
        raise SystemExit(f'Only Mac: {sorted(a-b)}, only iPad: {sorted(b-a)}')
    _, different, errors = filecmp.cmpfiles(left, right, sorted(a), shallow=False)
    if different or errors:
        raise SystemExit(f'Different: {different}, unreadable: {errors}')
    pack = left / 'OfunaTraffic.bin'
    with pack.open('rb') as f:
        magic, paths, meshes, cars = struct.unpack('<4sIII', f.read(16))
    if magic != b'M3V1' or min(paths,meshes,cars) == 0:
        raise SystemExit('Invalid traffic header')
    print(f'{len(a)} matching resources, {pack.stat().st_size} traffic bytes, {meshes} meshes, {cars} instances')

if __name__ == '__main__':
    products = Path('Local/DerivedData/Build/Products')
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('--mac', type=Path, default=products/'Debug/TrainSimMac.app')
    args.add_argument('--pad', type=Path, default=products/'Debug-iphonesimulator/TrainSimPad.app')
    options = args.parse_args()
    check(options.mac, options.pad)
