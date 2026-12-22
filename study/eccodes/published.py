"""Compare the published 2.51.0 sidecars with a frozen CPython 3.12 install."""

import hashlib
import json
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

CUTOFF = "2026-12-21T00:00:00Z"
WINDOWS = sys.platform == "win32"
PROJECT = """[project]
name = "consumer"
version = "1"
requires-python = ">=3.11"
dependencies = ["eccodes==2.51.0"]
"""


def compare():
    result = subprocess.run(
        [sys.executable, "-I", "-m", "wheel_deps_diff", "--pypi", "eccodes==2.51.0", "--json"],
        text=True, capture_output=True, timeout=120,
    )
    if result.returncode not in (0, 1):
        raise RuntimeError(result.stdout + result.stderr)
    report = json.loads(result.stdout)
    print("checker exit", result.returncode, report["source"])
    for group in report["groups"]:
        print([f["name"] for f in group["files"]], group["distinct_requirements"])
    print("active differences", {s["target"]: s["differs"] for s in report["scenarios"]})
    tag = "cp312-cp312-win_amd64" if WINDOWS else "py3-none-any"
    [digest] = [f["metadata_sha256"] for g in report["groups"] for f in g["files"]
                if f["name"] == f"eccodes-2.51.0-{tag}.whl.metadata"]
    return digest


def install(root, expected):
    (root / "pyproject.toml").write_text(PROJECT)
    options = ["--no-build", "--no-cache", "--no-python-downloads", "--python", sys.executable]
    index = ["--default-index", "https://pypi.org/simple", "--exclude-newer", CUTOFF]
    proc = subprocess.run(["uv", "lock", "-v", "--no-config", *options, *index],
                          cwd=root, text=True, stderr=subprocess.PIPE, timeout=120)
    if proc.returncode:
        raise RuntimeError(proc.stderr[-1200:])
    print([line for line in proc.stderr.splitlines() if "Selecting: eccodes==" in line])
    lock = (root / "uv.lock").read_bytes()
    [pkg] = [p for p in tomllib.loads(lock.decode())["package"] if p["name"] == "eccodes"]
    print("lock sha256", hashlib.sha256(lock).hexdigest(), pkg.get("dependencies", []), flush=True)
    subprocess.run(["uv", "sync", "--frozen", "--no-config", *options],
                   cwd=root, check=True, timeout=180)
    if (root / "uv.lock").read_bytes() != lock:
        raise RuntimeError("frozen lock changed")
    py = root / ".venv" / ("Scripts/python.exe" if WINDOWS else "bin/python")
    code = """from importlib.metadata import distribution
import hashlib
data = distribution('eccodes').locate_file('eccodes-2.51.0.dist-info/METADATA').read_bytes()
print(hashlib.sha256(data).hexdigest())"""
    actual = subprocess.check_output([py, "-I", "-c", code], text=True).strip()
    if actual != expected:
        raise RuntimeError("installed metadata differs from the published sidecar")
    print("installed metadata sha256", actual, flush=True)
    check = ["uv", "pip", "check", "--python", py]
    probe = [py, "-I", "-c", "import eccodes; print(eccodes.codes_get_api_version())"]
    result = subprocess.run(check, text=True, capture_output=True)
    print(result.stdout, result.stderr, flush=True)
    if result.returncode:
        if WINDOWS or result.returncode != 1 or "eccodeslib" not in result.stdout + result.stderr:
            raise RuntimeError("unexpected dependency check failure")
        attempt = subprocess.run(probe, text=True, capture_output=True, timeout=45)
        if (attempt.returncode != 1 or not attempt.stderr.rstrip().endswith(
                "RuntimeError: Cannot find the ecCodes library")):
            raise RuntimeError("unexpected import result: " + attempt.stdout + attempt.stderr)
        print("frozen import failed:", attempt.stderr, flush=True)
        # Change only the disposable environment after observing the frozen failure.
        subprocess.run(["uv", "pip", "install", "--python", py, "--no-build", "--no-cache",
                        *index, "eccodeslib==2.50.2.38"], check=True, timeout=120)
        subprocess.run(check, check=True)
    print("API version after adding the runtime" if result.returncode else "frozen API version")
    subprocess.run(probe, check=True, timeout=45)


if __name__ == "__main__":
    if sys.version_info[:2] != (3, 12) or sys.platform not in {"linux", "win32"}:
        raise SystemExit("Use CPython 3.12 on Linux x86-64 or Windows x64")
    with tempfile.TemporaryDirectory() as folder:
        install(Path(folder), compare())
