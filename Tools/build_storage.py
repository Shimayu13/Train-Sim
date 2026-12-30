"""Inspect local build storage. --clean removes ignored debug outputs. Add --caches for project-local Xcode and SwiftPM caches."""
import argparse
from pathlib import Path
import shutil
import subprocess

root = Path(__file__).resolve().parents[1]
build = Path("Local/DerivedData/Build")
targets = [build / "Products" / variant for variant in ("Debug", "Debug-iphonesimulator")]


swift = Path("Packages/TrainSimKit/.build/out")
caches = [swift / "Products/Debug", build.parent / "Index.noindex",
          build / "Intermediates.noindex", swift / "Intermediates.noindex"]
for base in (build.parent, swift):
    caches.extend(base / name for name in (
        "CompilationCache.noindex", "ModuleCache.noindex",
        "SDKExplicitPrecompiledModules", "SDKStatCaches.noindex"))


def git(*args):
    return subprocess.check_output(["git", *args], cwd=root)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clean", action="store_true")
    parser.add_argument("--caches", action="store_true")
    args = parser.parse_args()
    selected = targets + caches if args.caches else targets
    for path in [*selected, "Local/M3", ".git/lfs", "Local/LfsArchive", "Packages/TrainSimKit/Sources/TrainSimGraphics/Resources"]:
        if (root / path).exists():
            subprocess.run(["du", "-sh", path], cwd=root, check=True)
    from lfs_storage import report
    report()
    before = shutil.disk_usage(root).free
    print(f"Available: {before / 2**30:.2f} GiB", flush=True)
    if not args.clean:
        return
    active = subprocess.check_output(["ps", "-A", "-o", "comm="], text=True)
    for line in active.splitlines():
        if Path(line.strip()).name in {"TrainSimMac", "TrainSimPad", "xcodebuild", "XCBBuildService", "swift-build", "swift-test", "swift-frontend", "swift-package", "xctest"}:
            raise SystemExit("Close TrainSim and Xcode builds first.")
    if any(Path(line.strip()).name == "Xcode" for line in active.splitlines()):
        opened = subprocess.check_output(["lsof", "-nP", "-Fn"], text=True, errors="replace")
        if any("n" + str(root / path) + "/" in opened for path in selected):
            raise SystemExit("Build files are in use.")
    for path in selected:
        folder = root / path
        if folder.resolve() != folder or git("ls-files", "--", str(path)):
            raise SystemExit(f"Unsafe build path: {path}")
        if folder.exists() and not git("check-ignore", str(path)):
            raise SystemExit(f"Not ignored: {path}")
    for path in selected:
        if (root / path).is_dir():
            shutil.rmtree(root / path)
    after = shutil.disk_usage(root).free
    print(f"Available: {after / 2**30:.2f} GiB (change {(after-before) / 2**30:+.2f} GiB)")


if __name__ == "__main__":
    main()
