
#!/usr/bin/env python3
"""Find or install the project's compatible Blender version.

Usage:
    python scripts/detect_blender.py
    python scripts/detect_blender.py --install
    python scripts/detect_blender.py --install --version 4.2.3

Search order:
    BLENDER_PATH
    ./tools
    System PATH
    Common installation folders

The executable path is printed to stdout.
Diagnostic messages go to stderr.
"""

import argparse
import glob
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"


def log(*args):
    print(*args, file=sys.stderr)


def blender_version(executable):
    """Return the installed Blender version, or None."""
    try:
        result = subprocess.run(
            [str(executable), "--version"],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )

        output = result.stdout + "\n" + result.stderr
        match = re.search(
            r"Blender\s+(\d+\.\d+\.\d+)",
            output,
        )

        return match.group(1) if match else None

    except (OSError, subprocess.SubprocessError):
        return None


def candidates():
    """Yield possible Blender executable locations."""
    configured = os.environ.get("BLENDER_PATH")

    if configured:
        path = Path(configured).expanduser()

        if path.is_dir():
            executable = (
                path / "blender.exe"
                if platform.system() == "Windows"
                else path / "blender"
            )
            yield str(executable)
        else:
            yield str(path)

    patterns = [
        str(TOOLS / "blender*" / "blender"),
        str(TOOLS / "blender*" / "blender.exe"),
        str(
            TOOLS / "blender*" / "Blender.app"
            / "Contents" / "MacOS" / "Blender"
        ),
    ]

    for pattern in patterns:
        yield from glob.glob(pattern)

    system_path = shutil.which("blender")

    if system_path:
        yield system_path

    system = platform.system()

    if system == "Windows":
        yield from glob.glob(
            r"C:\Program Files\Blender Foundation\Blender*\blender.exe"
        )

    elif system == "Darwin":
        yield "/Applications/Blender.app/Contents/MacOS/Blender"

    else:
        yield from [
            "/usr/bin/blender",
            "/usr/local/bin/blender",
            "/snap/bin/blender",
            os.path.expanduser("~/blender/blender"),
        ]


def find_blender(required_version=None):
    """Find Blender, preferring the requested exact version."""
    found = []

    seen = set()

    for candidate in candidates():
        if not candidate:
            continue

        path = Path(candidate).expanduser()

        try:
            resolved = str(path.resolve())
        except OSError:
            continue

        if resolved in seen:
            continue

        seen.add(resolved)

        if not path.is_file():
            continue

        if platform.system() != "Windows" and not os.access(path, os.X_OK):
            continue

        version = blender_version(path)

        if not version:
            continue

        found.append((resolved, version))

        if required_version and version == required_version:
            return resolved, version

    if found:
        if required_version:
            log(
                "No exact Blender version found. "
                f"Requested {required_version}; available: "
                + ", ".join(version for _, version in found)
            )

        return found[0]

    return None, None


def safe_extract_tar(archive, destination):
    """Extract a tar archive without allowing path traversal."""
    destination = destination.resolve()

    with tarfile.open(archive, "r:xz") as tar:
        for member in tar.getmembers():
            target = (destination / member.name).resolve()

            if not target.is_relative_to(destination):
                raise ValueError(
                    f"Unsafe archive path: {member.name}"
                )

        tar.extractall(destination)


def safe_extract_zip(archive, destination):
    """Extract a ZIP archive without allowing path traversal."""
    destination = destination.resolve()

    with zipfile.ZipFile(archive) as zip_file:
        for member in zip_file.infolist():
            target = (destination / member.filename).resolve()

            if not target.is_relative_to(destination):
                raise ValueError(
                    f"Unsafe archive path: {member.filename}"
                )

        zip_file.extractall(destination)


def install_blender(version):
    """Download and install the requested Blender version."""
    system = platform.system()
    machine = platform.machine().lower()

    short_version = ".".join(version.split(".")[:2])

    base_url = (
        "https://download.blender.org/release/"
        f"Blender{short_version}"
    )

    if system == "Linux" and machine in ("x86_64", "amd64"):
        filename = f"blender-{version}-linux-x64.tar.xz"

    elif system == "Windows" and machine in ("amd64", "x86_64"):
        filename = f"blender-{version}-windows-x64.zip"

    else:
        log(
            "Automatic installation supports Linux x64 "
            "and Windows x64 only."
        )
        return None

    TOOLS.mkdir(parents=True, exist_ok=True)

    archive = TOOLS / filename
    url = f"{base_url}/{filename}"

    log(f"Downloading Blender {version}...")
    log(f"Source: {url}")

    request = urllib.request.Request(
        url,
        headers={"User-Agent": "AnimalStories-Blender-Installer"},
    )

    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            with archive.open("wb") as output:
                shutil.copyfileobj(response, output)

        if archive.stat().st_size < 10_000_000:
            raise ValueError("Downloaded Blender archive is unexpectedly small.")

        log("Download complete. Extracting Blender...")

        if filename.endswith(".zip"):
            safe_extract_zip(archive, TOOLS)
        else:
            safe_extract_tar(archive, TOOLS)

        log("Extraction complete.")

    except Exception:
        if archive.exists():
            archive.unlink()
        raise

    finally:
        if archive.exists():
            archive.unlink()

    executable, installed_version = find_blender(version)

    if not executable:
        raise RuntimeError(
            f"Blender {version} was downloaded but could not be detected."
        )

    if installed_version != version:
        raise RuntimeError(
            f"Expected Blender {version}, found {installed_version}."
        )

    return executable


def ensure(version="4.2.3", install=False):
    """Return the required Blender executable and version."""
    executable, installed_version = find_blender(version)

    if executable:
        return executable, installed_version

    if not install:
        return None, None

    log(f"Blender {version} not found.")
    log("Installing a portable copy into the tools directory...")

    install_blender(version)

    return find_blender(version)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--install",
        action="store_true",
        help="Download Blender if the required version is missing.",
    )

    parser.add_argument(
        "--version",
        default="4.2.3",
        help="Required Blender version. Default: 4.2.3",
    )

    args = parser.parse_args()

    if not re.fullmatch(r"\d+\.\d+\.\d+", args.version):
        log("ERROR: Version must use the format X.Y.Z.")
        return 2

    try:
        executable, version = ensure(
            version=args.version,
            install=args.install,
        )

        if not executable:
            log(
                f"ERROR: Blender {args.version} was not found. "
                "Run with --install or set BLENDER_PATH."
            )
            return 1

        log(f"Found Blender {version}.")
        print(executable)

        return 0

    except Exception as exc:
        log(f"ERROR: Blender setup failed: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
