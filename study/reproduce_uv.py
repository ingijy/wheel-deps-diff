"""Validate the before/after example with a real, offline uv lock and install."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path
from zipfile import ZipFile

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
            archive.writestr(key, data)
        archive.writestr(f"{info}/RECORD", "".join(entries) + f"{info}/RECORD,,\n")


def run(phase: str, base: Path) -> None:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("UV_", "VIRTUAL_ENV"))}
    wheels = base / "wheels"
    wheels.mkdir()
    demo = []
    for sidecar in sorted((ROOT / "examples" / phase).glob("*.whl.metadata")):
        file = wheels / sidecar.stem
        wheel(file, sidecar.read_bytes())
        demo.append(file)
    wheel(wheels / "runtime_demo-1.0-py3-none-any.whl",
          b"Metadata-Version: 2.3\nName: runtime-demo\nVersion: 1.0\n\n")
    (base / "pyproject.toml").write_text(
        '[project]\nname="consumer"\nversion="1"\nrequires-python=">=3.11"\n'
        'dependencies=["demo==1.0"]\n[tool.uv]\nno-index=true\nfind-links=["wheels"]\n'
    )
    different = phase == "before"
    check = subprocess.run(
        [sys.executable, "-m", "wheel_deps_diff", "--json", *demo],
        cwd=ROOT, capture_output=True, text=True,
    )
    if check.returncode != int(different):
        raise RuntimeError(check.stdout + check.stderr)
    print(f"{phase}: wheel-deps-diff {json.loads(check.stdout)['status']} ({check.returncode})")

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
    lock = tomllib.loads((base / "uv.lock").read_text())
    names = sorted(p["name"] for p in lock["package"])
    print("  lock:", ", ".join(names))
    if ("runtime-demo" in names) == different:
        raise RuntimeError("uv resolution changed, inspect which wheel supplied metadata")
    uv("sync", "--frozen", "--python", sys.executable)
    installed = list((base / ".venv").glob("lib/python*/site-packages/demo-*.dist-info/METADATA"))
    if len(installed) != 1 or installed[0].read_bytes() != next(
        (ROOT / "examples" / phase).glob("*manylinux*.metadata")
    ).read_bytes():
        raise RuntimeError("installed METADATA does not match the Linux wheel")
    print("  sync: installed Linux metadata, verified byte for byte")
    result = uv("pip", "check", expected=int(different))
    if different and "runtime-demo" not in result:
        raise RuntimeError("expected a missing runtime-demo diagnostic")
    print(f"  uv pip check ({int(different)}): {result.strip().splitlines()[-1]}")


if __name__ == "__main__":
    if (sys.platform, platform.machine(), sys.version_info[:2]) != ("linux", "x86_64", (3, 12)):
        raise SystemExit("Run on Linux x86_64, CPython 3.12 and uv 0.13.13.")
    print(platform.python_implementation(), platform.python_version(),
          subprocess.check_output(["uv", "--version"], text=True).strip())
    for case in ["before", "after"]:
        with tempfile.TemporaryDirectory() as temp:
            run(case, Path(temp))
