"""Read-only Train-Sim LFS inventory. Never run a clean filter or prune."""
from pathlib import Path
import hashlib
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
GIB = 2**30


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for data in iter(lambda: f.read(4 << 20), b""):
            h.update(data)
    return h.hexdigest()


def protected():
    # Include dangling pointer blobs, index entries and reflog-only versions.
    keep = set()
    objects = git("cat-file", "--batch-all-objects",
                  "--batch-check=%(objectname) %(objecttype) %(objectsize)")
    for row in objects.splitlines():
        key, kind, size = row.split()
        if kind == b"blob" and int(size) <= 1024:
            data = git("cat-file", "blob", key.decode())
            keep.update(re.findall(r"(?m)^oid sha256:([a-f0-9]{64})\s*$",
                                   data.decode("ascii", "ignore")))
    # The project's attributes use literal resource paths, including untracked packs.
    for line in (ROOT / ".gitattributes").read_text().splitlines():
        if "filter=lfs" not in line or line.lstrip().startswith("#"):
            continue
        path = ROOT / line.split()[0]
        if not path.is_file():
            raise RuntimeError(f"Check missing or nonliteral LFS path: {path}")
        keep.add(digest(path))
        if path.stat().st_size <= 1024:
            keep.update(re.findall(r"oid sha256:([a-f0-9]{64})", path.read_text()))
    return keep


def report():
    base = ROOT / ".git/lfs"
    keep = protected()
    files = [p for p in (base / "objects").glob("*/*/*") if p.is_file()]
    old = [p for p in files if p.name not in keep]
    tmp = [p for p in (base / "tmp").glob("*") if p.is_file()]
    for label, paths in [("LFS objects", files), ("No detected reference", old),
                         ("Temporary", tmp)]:
        size = sum(p.stat().st_size for p in paths)
        print(f"{label}: {len(paths)} files, {size/GIB:.2f} GiB")
        if paths is not files and size >= GIB:
            print("容量注意：退避候補を確認してください。自動削除は行いません。")
    return old, tmp


if __name__ == "__main__":
    report()
