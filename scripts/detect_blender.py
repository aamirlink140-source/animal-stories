#!/usr/bin/env python3
"""Find Blender (or install a portable copy). Prints the executable path on stdout.

Usage:  python scripts/detect_blender.py [--install] [--version 4.2.3]
Search order: $BLENDER_PATH, ./tools/blender, PATH, common install folders.
"""
import argparse, glob, os, platform, re, shutil, subprocess, sys, tarfile, urllib.request, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
log = lambda *a: print(*a, file=sys.stderr)


def blender_version(exe):
    try:
        out = subprocess.run([str(exe), "--version"], capture_output=True, text=True, timeout=60).stdout
        m = re.search(r"Blender\s+(\d+\.\d+(?:\.\d+)?)", out)
        return m.group(1) if m else None
    except Exception:
        return None


def candidates():
    if os.environ.get("BLENDER_PATH"):
        yield os.environ["BLENDER_PATH"]
    for p in glob.glob(str(TOOLS / "blender*" / "blender*")) + glob.glob(str(TOOLS / "blender*" / "Blender*" / "Contents" / "MacOS" / "Blender")):
        if Path(p).is_file() and os.access(p, os.X_OK):
            yield p
    w = shutil.which("blender")
    if w:
        yield w
    system = platform.system()
    if system == "Windows":
        yield from glob.glob(r"C:\Program Files\Blender Foundation\Blender*\blender.exe")
    elif system == "Darwin":
        yield "/Applications/Blender.app/Contents/MacOS/Blender"
    else:
        yield from ["/usr/bin/blender", "/usr/local/bin/blender", "/snap/bin/blender", os.path.expanduser("~/blender/blender")]


def find_blender():
    for c in candidates():
        if c and Path(c).exists():
            v = blender_version(c)
            if v:
                return str(c), v
    return None, None


def install_blender(version):
    system, machine = platform.system(), platform.machine().lower()
    short = ".".join(version.split(".")[:2])
    base = f"https://download.blender.org/release/Blender{short}"
    TOOLS.mkdir(exist_ok=True)
    if system == "Linux" and machine in ("x86_64", "amd64"):
        name = f"blender-{version}-linux-x64.tar.xz"
    elif system == "Windows":
        name = f"blender-{version}-windows-x64.zip"
    else:
        log("Automatic install is supported on Linux x64 and Windows.")
        log("macOS: run  brew install --cask blender  then set BLENDER_PATH if needed.")
        return None
    archive = TOOLS / name
    log(f"Downloading {base}/{name} ...")
    urllib.request.urlretrieve(f"{base}/{name}", archive)
    log("Extracting ...")
    if name.endswith(".zip"):
        zipfile.ZipFile(archive).extractall(TOOLS)
    else:
        with tarfile.open(archive) as t:
            t.extractall(TOOLS)
    archive.unlink()
    return find_blender()[0]


def ensure(version="4.2.3", install=True):
    exe, v = find_blender()
    if exe:
        return exe, v
    if not install:
        return None, None
    log("Blender not found - installing a portable copy into ./tools ...")
    install_blender(version)
    return find_blender()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--install", action="store_true", help="download Blender if missing")
    ap.add_argument("--version", default="4.2.3")
    a = ap.parse_args()
    exe, v = ensure(a.version, a.install)
    if not exe:
        log("ERROR: Blender not found. Install it from https://www.blender.org/download/ "
            "or run with --install, or set BLENDER_PATH.")
        sys.exit(1)
    log(f"Found Blender {v}")
    print(exe)