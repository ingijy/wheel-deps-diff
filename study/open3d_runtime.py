"""Exercise Open3D's lazy ML import with three fresh Linux environments.

Run only on a disposable Linux x86-64 host with CPython 3.11 and uv 0.14.0.
This installs and imports public wheels. The checkout and target wheels stay
unchanged. No GPU, dataset or model download is needed.
"""

import hashlib
import importlib.metadata as metadata
import json
import os
import platform
import subprocess
import sys
import tempfile
from pathlib import Path

PIN = "open3d[ml]==0.20.0"
SIDE = "open3d-0.20.0-cp311-cp311-manylinux_2_35_x86_64.whl.metadata"


def probe():
    """Run under the isolated target interpreter, without the study packages."""
    dist = metadata.distribution("open3d")
    meta = dist.locate_file("open3d-0.20.0.dist-info/METADATA")
    digest = hashlib.sha256(meta.read_bytes()).hexdigest()
    packages = {d.name.lower().replace("_", "-"): d.version for d in metadata.distributions()}
    import open3d

    if open3d.__version__ != "0.20.0" or not open3d._build_config["BUNDLE_OPEN3D_ML"]:
        raise ValueError("expected the Linux wheel with bundled ML code")
    print("import open3d OK", open3d.__version__, "METADATA", digest)
    try:
        from open3d.ml.utils import Config
    except ImportError as exc:
        if "Open3D-ML requires the 'addict' package" not in str(exc) or "addict" in packages:
            raise
        print("ML import failed", str(exc))
        result = "missing addict"
    else:
        if Config({"value": 42})["value"] != 42:
            raise ValueError("ML Config round trip failed")
        print("ML import and Config round trip OK")
        result = "ok"
    print(json.dumps({"packages": packages, "digest": digest, "result": result}))


def install(folder, label, digest):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("UV_", "PIP_", "PYTHON", "VIRTUAL_ENV", "OPEN3D_ML_ROOT"))}
    env["UV_CACHE_DIR"] = str(folder.parent / "cache")
    env["XDG_CONFIG_HOME"] = str(folder / "config")
    env["OPENBLAS_NUM_THREADS"] = "1"

    def uv(*args):
        subprocess.run(["uv", "--no-python-downloads", *args], env=env, cwd=folder,
                       check=True, timeout=240)

    exe = str(folder / ".venv/bin/python")
    print("Install", label)
    if label == "native":
        uv("venv", "--python", sys.executable, ".venv")
        uv("pip", "install", "--python", exe, "--no-config", "--no-build",
           "--default-index", "https://pypi.org/simple",
           "--exclude-newer", "2026-12-19T00:00:00Z", PIN)
    else:
        lock = folder / "uv.lock"
        before = lock.read_bytes()
        uv("sync", "--python", sys.executable, "--frozen", "--no-build", "--no-install-project")
        if before != lock.read_bytes():
            raise ValueError("frozen sync changed the lock")
        print("Lock unchanged", hashlib.sha256(before).hexdigest())

    out = subprocess.check_output([exe, "-I", str(Path(__file__).resolve()), "--probe"],
                                  env=env, cwd=folder, text=True, timeout=90)
    lines = out.strip().splitlines()
    print(*lines[:-1], sep="\n")
    record = json.loads(lines[-1])
    if record["digest"] != digest:
        raise ValueError("installed METADATA differs from the verified wheel sidecar")
    print(label, "distributions", len(record["packages"]), "ML", record["result"])
    return record


def main():
    from open3d_lock import observe
    from open3d_markers import model

    if (sys.platform, platform.machine(), sys.version_info[:2]) != ("linux", "x86_64", (3, 11)):
        raise SystemExit("Use Linux x86-64 and CPython 3.11.")
    print(sys.version, subprocess.check_output(["uv", "--version"], text=True).strip())
    report = json.loads(Path("release-reports/open3d==0.20.0.json").read_text())
    override = model(report)
    [digest] = [f["metadata_sha256"] for g in report["groups"] for f in g["files"]
                if f["name"] == SIDE]
    results = {}
    with tempfile.TemporaryDirectory() as tmp:
        for label in ("published", "native", "modeled"):
            folder = Path(tmp) / label
            folder.mkdir()
            if label != "native":
                observe(PIN, folder, override if label == "modeled" else "")
            results[label] = install(folder, label, digest)

    frozen, native, modeled = (results[k]["packages"] for k in ("published", "native", "modeled"))
    print("Only in native vs published lock", sorted(native.keys() - frozen.keys()))
    print("Only in published lock vs native", sorted(frozen.keys() - native.keys()))
    print("Native and modeled names and versions match", native == modeled)
    if [results[k]["result"] for k in ("published", "native", "modeled")] != [
        "missing addict", "ok", "ok"
    ] or native != modeled:
        raise ValueError("outcome changed, inspect the three installations")


if __name__ == "__main__":
    if sys.argv[1:] == ["--probe"]:
        probe()
    else:
        main()
