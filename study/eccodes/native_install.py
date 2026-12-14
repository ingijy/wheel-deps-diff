"""Sync each frozen lock and exercise its installed package on a fresh host."""

import ctypes
import hashlib
import json
import platform
import subprocess
import sys
from importlib.metadata import distribution, distributions
from pathlib import Path
from zipfile import ZipFile

WINDOWS = sys.platform == "win32"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check_loaded(path):
    """Verify both the loader's file and its ownership by the installed package."""
    owner = "eccodes" if WINDOWS else "eccodeslib"
    dist = distribution(owner)
    owned = {Path(dist.locate_file(f)).resolve() for f in dist.files}
    if path not in owned or not path.is_relative_to(Path(sys.prefix).resolve()):
        raise RuntimeError(f"library outside installed {owner}: {path}")
    if WINDOWS:
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.GetModuleHandleW.argtypes = [ctypes.c_wchar_p]
        kernel.GetModuleHandleW.restype = ctypes.c_void_p
        kernel.GetModuleFileNameW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint32]
        module = kernel.GetModuleHandleW(path.name)
        buf = ctypes.create_unicode_buffer(32768)
        if not module or not kernel.GetModuleFileNameW(module, buf, len(buf)):
            raise ctypes.WinError(ctypes.get_last_error())
        if Path(buf.value).resolve() != path:
            raise RuntimeError(f"unexpected loaded DLL: {buf.value}")
    else:
        maps = Path("/proc/self/maps").read_text().splitlines()
        if not any(line.endswith(" " + str(path)) for line in maps):
            raise RuntimeError("library absent from /proc/self/maps")
    print("  loaded:", path, "sha256:", digest(path.read_bytes()))


def check_install(phase):
    tag = "cp312-cp312-win_amd64" if WINDOWS else "py3-none-any"
    wheel = Path("simple/eccodes", f"eccodes-2.50.1-{tag}.whl")
    dist = distribution("eccodes")
    if phase == "published":
        pins = json.loads((Path(__file__).resolve().parents[1] / "pairs.json").read_text())
        data = Path(dist.locate_file("eccodes-2.50.1.dist-info/METADATA")).read_bytes()
        if digest(data) != pins[wheel.name]["metadata"]:
            raise RuntimeError("installed PyPI metadata differs from the pinned wheel")
        print("  installed PyPI wheel:", wheel.name, "metadata sha256:", digest(data))
        return
    print("  installed wheel:", wheel.name, "sha256:", digest(wheel.read_bytes()))
    with ZipFile(wheel) as z:
        for name in ("METADATA", "WHEEL"):
            rel = f"eccodes-2.50.1.dist-info/{name}"
            if Path(dist.locate_file(rel)).read_bytes() != z.read(rel):
                raise RuntimeError(f"{name} differs from the expected wheel")
        if WINDOWS:
            dll = "eccodes/eccodes.dll"
            if Path(dist.locate_file(dll)).read_bytes() != z.read(dll):
                raise RuntimeError("installed DLL differs from the wheel")


def probe(phase):
    """Run inside the freshly synced venv under Python isolated mode."""
    packages = {d.name.lower(): d.version for d in distributions()}
    print("  installed:", dict(sorted(packages.items())))
    missing = not WINDOWS and phase in {"before", "published"}
    if ("eccodeslib" in packages) != (not WINDOWS and not missing):
        raise RuntimeError("unexpected eccodeslib installation state")
    check_install(phase)
    try:
        import eccodes
    except RuntimeError as exc:
        if missing and str(exc) == "Cannot find the ecCodes library":
            print("  expected import failure:", exc)
            return
        raise
    if missing:
        raise RuntimeError("unexpected working Linux control, check for a system library")
    check_loaded(Path(eccodes.codes_get_library_path()).resolve())
    version = eccodes.codes_get_api_version()
    print("  API version:", version)
    if WINDOWS and str(version) != "2.50.1":
        raise RuntimeError("unexpected native Windows version")
    handle = eccodes.codes_grib_new_from_samples("GRIB2")
    try:
        message = eccodes.codes_get_message(handle)
    finally:
        eccodes.codes_release(handle)
    decoded = eccodes.codes_new_from_message(message)
    try:
        if eccodes.codes_get(decoded, "edition") != 2:
            raise RuntimeError("wrong edition after decoding")
        print("  GRIB2 sample round trip:", len(message), "bytes")
    finally:
        eccodes.codes_release(decoded)


def install(phase):
    base = Path("cases", phase)
    py = base / ".venv" / ("Scripts/python.exe" if WINDOWS else "bin/python")
    if (base / ".venv").exists():
        raise RuntimeError("expected a fresh project")
    lock = base / "uv.lock"
    sha = digest(lock.read_bytes())
    print(phase, "uv.lock sha256:", sha, flush=True)
    subprocess.run(
        ["uv", "sync", "--frozen", "--no-cache", "--no-build", "--no-python-downloads",
         "--python", sys.executable],
        cwd=base, check=True, timeout=180,
    )
    if digest(lock.read_bytes()) != sha:
        raise RuntimeError("lock changed")
    check = subprocess.run(
        ["uv", "pip", "check", "--python", str(py.absolute())],
        cwd=base, capture_output=True, text=True, timeout=45,
    )
    log = check.stdout + check.stderr
    print("  uv pip check:", check.returncode, log.strip(), flush=True)
    missing = not WINDOWS and phase in {"before", "published"}
    if check.returncode != int(missing) or (missing and "eccodeslib" not in log):
        raise RuntimeError("unexpected dependency check result")
    subprocess.run([str(py.absolute()), "-I", str(Path(__file__).resolve()), phase],
                   cwd=base, check=True, timeout=90)


if __name__ == "__main__":
    if len(sys.argv) == 2:
        probe(sys.argv[1])
    else:
        if sys.platform not in {"linux", "win32"} or sys.version_info[:2] != (3, 12):
            raise SystemExit("Use CPython 3.12 on Linux x86_64 or Windows x64")
        print(platform.platform(), sys.version, subprocess.check_output(["uv", "--version"], text=True))
        for case in ("published", "before", "after", "targeted"):
            install(case)
