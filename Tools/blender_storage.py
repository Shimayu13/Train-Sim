"""Verify old M3 Blender files or extract an original copy without overwriting."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import os

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "Local/BlenderArchive"


def extract(source, expected, destination=None):
    h = hashlib.sha256()
    with subprocess.Popen(["zstd", "-dc", str(source)], stdout=subprocess.PIPE) as proc:
        for data in iter(lambda: proc.stdout.read(4 << 20), b""):
            h.update(data)
            if destination is not None:
                destination.write(data)
        if proc.wait() or h.hexdigest() != expected:
            raise ValueError(f"Original checksum mismatch: {source}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extract", metavar="Local/M3/FILE")
    args = parser.parse_args()
    records = [json.loads(line) for line in (ARCHIVE / "manifest.jsonl").read_text().splitlines()]
    count = 0
    saved = 0
    for row in records:
        if args.extract and args.extract != row["path"]:
            continue
        src = ROOT / row["path"]
        if src.resolve() != src or ".." in src.parts or ROOT / "Local/M3" not in src.parents:
            raise ValueError(src)
        if args.extract:
            dest = ARCHIVE / "restored" / src.relative_to(ROOT / "Local/M3")
            dest.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=dest.parent) as tmp:
                extract(src, row["sha256"], tmp)
                tmp.flush()
                os.link(tmp.name, dest)
            print(dest)
        else:
            extract(src, row["sha256"])
        count += 1
        saved += row["size"] - src.stat().st_size
    if not count:
        raise SystemExit("No matching Blender files")
    print(f"Verified {count} files, saved {saved / 2**30:.2f} GiB")


if __name__ == "__main__":
    main()
