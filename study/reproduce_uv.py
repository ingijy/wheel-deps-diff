"""Validate the before/after example with a real, offline uv lock and install."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]


def wheel(path: Path, metadata: bytes) -> None:
    """Build a tiny synthetic wheel with a real RECORD. No build backend needed."""
    name, version, tags = path.stem.split("-", 2)
    info = f"{name}-{version}.dist-info"
    files = {
        f"{info}/METADATA": metadata,
        f"{info}/WHEEL": (
            f"Wheel-Version: 1.0\nGenerator: study\nRoot-Is-Purelib: true\nTag: {tags}\n"
        ).encode(),
        f"{name}/__init__.py": b"",
    }
    entries = []
    with ZipFile(path, "w") as archive:
        for key, data in files.items():
            digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip("=")
            entries.append(f"{key},sha256={digest},{len(data)}\n")
            # A fixed timestamp keeps unchanged builds byte-identical across runs.
            archive.writestr(ZipInfo(key), data)
        archive.writestr(ZipInfo(f"{info}/RECORD"), "".join(entries) + f"{info}/RECORD,,\n")


def run(phase: str, base: Path) -> None:
    wheels = base / "wheels"
    wheels.mkdir()
    demo = []
    for sidecar in sorted((ROOT / "examples" / phase).glob("*.whl.metadata")):
        file = wheels / sidecar.stem
        wheel(file, sidecar.read_bytes())
        demo.append(file)
    runtime = wheels / "runtime_demo-1.0-py3-none-any.whl"
    wheel(runtime, b"Metadata-Version: 2.3\nName: runtime-demo\nVersion: 1.0\n\n")
    different = phase == "before"
    check = subprocess.run(
        [sys.executable, "-m", "wheel_deps_diff", "--json", *demo],
        cwd=ROOT, capture_output=True, text=True,
    )
    if check.returncode != int(different):
        raise RuntimeError(check.stdout + check.stderr)
    print(f"{phase}: wheel-deps-diff {json.loads(check.stdout)['status']} ({check.returncode})")

    # Serve the very same wheel bytes through a local Simple index. A flat
    # find-links directory can lead to a different metadata choice in uv.
    for project, files in (("demo", demo), ("runtime-demo", [runtime])):
        folder = base / "simple" / project
        folder.mkdir(parents=True)
        for file in files:
            shutil.copyfile(file, folder / file.name)
        (folder / "index.html").write_text(
            "\n".join(f'<a href="{f.name}">{f.name}</a>' for f in files)
        )

    for minimum in ("3.11", "3.12"):
        resolve(base / f"flat-{minimum}", phase, minimum, missing=different, flat=True)
        resolve(base / f"simple-{minimum}", phase, minimum,
                missing=different and minimum == "3.11")


def resolve(base: Path, phase: str, minimum: str, missing: bool, *, flat: bool = False) -> None:
    base.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.startswith(("UV_", "VIRTUAL_ENV"))}
    if flat:
        source = '[tool.uv]\nno-index=true\nfind-links=["../wheels"]\n'
    else:
        source = '[[tool.uv.index]]\nname="local"\nurl="../simple"\ndefault=true\n'
    python = f">={minimum}"
    (base / "pyproject.toml").write_text(
        f'[project]\nname="consumer"\nversion="1"\nrequires-python="{python}"\n'
        'dependencies=["demo==1.0"]\n' + source
    )
    print(f"  {base.name} requires-python {python}")

    def uv(*args: str, expected: int = 0) -> str:
        result = subprocess.run(
            ["uv", "--offline", "--no-cache", "--no-python-downloads", *args],
            cwd=base, env=env, capture_output=True, text=True, timeout=45,
        )
        log = result.stdout + result.stderr
        if result.returncode != expected:
            raise RuntimeError(f"uv {args} exited {result.returncode}\n{log}")
        return log

    log = uv("lock", "-v", "--python", sys.executable)
    for line in log.splitlines():
        if "Selecting: demo==" in line:
            print(" ", line)
    lock_bytes = (base / "uv.lock").read_bytes()
    lock = tomllib.loads(lock_bytes.decode())
    names = sorted(p["name"] for p in lock["package"])
    print("  lock:", ", ".join(names))
    [demo] = [p for p in lock["package"] if p["name"] == "demo"]
    direct = any(edge["name"] == "runtime-demo" for edge in demo.get("dependencies", []))
    if lock["requires-python"] != python or direct != ("runtime-demo" in names):
        raise RuntimeError("unexpected Python range or runtime dependency source")
    if direct == missing:
        raise RuntimeError("uv resolution changed, inspect which wheel supplied metadata")
    uv("sync", "--frozen", "--no-build", "--python", sys.executable)
    if (base / "uv.lock").read_bytes() != lock_bytes:
        raise RuntimeError("frozen sync modified the lock")
    installed = list((base / ".venv").glob("lib/python*/site-packages/demo-*.dist-info/METADATA"))
    if len(installed) != 1 or installed[0].read_bytes() != next(
        (ROOT / "examples" / phase).glob("*manylinux*.metadata")
    ).read_bytes():
        raise RuntimeError("installed METADATA does not match the Linux wheel")
    print("  sync: installed Linux metadata, verified byte for byte")
    result = uv("pip", "check", expected=int(missing))
    if missing and "runtime-demo" not in result:
        raise RuntimeError("expected a missing runtime-demo diagnostic")
    print(f"  uv pip check ({int(missing)}): {result.strip().splitlines()[-1]}")


if __name__ == "__main__":
    if (sys.platform, platform.machine(), sys.version_info[:2]) != ("linux", "x86_64", (3, 12)):
        raise SystemExit("Run on Linux x86_64, CPython 3.12 and uv 0.13.13.")
    print(platform.python_implementation(), platform.python_version(),
          subprocess.check_output(["uv", "--version"], text=True).strip())
    for case in ["before", "after"]:
        with tempfile.TemporaryDirectory() as temp:
            run(case, Path(temp))
