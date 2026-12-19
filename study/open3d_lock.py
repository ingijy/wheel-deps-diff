"""Compare native and universal resolutions of the same public Open3D pin.

Run this script in a temporary directory on Linux x86-64 with CPython 3.11
and uv 0.14.0. It does not install or import Open3D or build source packages.
"""

import json
import os
import platform
import re
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

# Focus on two unambiguous requirements unique to the ML extra, plus controls.
WATCH = {"open3d", "addict", "pyquaternion", "ipywidgets", "numpy"}
OPTIONS = ["--python", sys.executable, "--no-build", "--no-cache", "--no-config",
           "--default-index", "https://pypi.org/simple",
           "--exclude-newer", "2026-12-19T00:00:00Z", "-v"]


def uv(folder, *args, stdin=None):
    run = subprocess.run(["uv", "--no-python-downloads", *args], cwd=folder,
                         input=stdin, text=True, capture_output=True, timeout=120,
                         env={**os.environ, "XDG_CONFIG_HOME": str(folder / "config")})
    for line in run.stderr.splitlines():
        if "Selecting: open3d==" in line or "extra named" in line or (
            "open3d-0.20.0-" in line and ".whl.metadata" in line
        ):
            print(" ", line)
    if run.returncode:
        raise RuntimeError(f"uv {args[0]} failed: {run.stderr[-1400:]}")
    return run.stdout


def observe(requirement, folder, override=""):
    (folder / "pyproject.toml").write_text(
        '[project]\nname = "consumer"\nversion = "1"\nrequires-python = ">=3.11,<3.12"\n'
        f'dependencies = ["{requirement}"]\n' + override, encoding="utf-8")
    print("trial", requirement)
    # Both locks read their own pyproject. --no-config would discard the model.
    uv(folder, "lock", *(opt for opt in OPTIONS if opt != "--no-config"))
    lock = tomllib.loads((folder / "uv.lock").read_text(encoding="utf-8"))
    [dist] = [d for d in lock["package"] if d["name"] == "open3d"]
    print("  direct", sorted(d["name"] for d in dist.get("dependencies", [])))
    print("  optional", dist.get("optional-dependencies", {}))
    print("  all platforms in lock", sorted(WATCH & {d["name"] for d in lock["package"]}))

    # Compare the frozen tree on this host to a separate host-specific resolution.
    tree = json.loads(uv(folder, "tree", "--frozen", "--offline", "--format", "json",
                         "--python", sys.executable, "--no-config"))
    frozen = {d["name"] for d in tree["resolution"].values() if d.get("kind") == "package"}
    if override:
        return frozen, None
    compiled = uv(folder, "pip", "compile", "-", "--no-header", "--no-annotate",
                  *OPTIONS, stdin=requirement + "\n")
    native = set(re.findall(r"^([\w.-]+)==", compiled, re.M))
    if not {"open3d", "numpy"} <= (frozen & native):
        raise ValueError("lost a control package, inspect resolver output")
    print("  frozen tree", sorted(WATCH & frozen))
    print("  native compile", sorted(WATCH & native))
    print("  only in native compile", sorted(native - frozen))
    print("  only in frozen tree", sorted(frozen - native - {"consumer"}))
    return frozen, native


if __name__ == "__main__":
    if (sys.platform, platform.machine(), sys.version_info[:2]) != ("linux", "x86_64", (3, 11)):
        raise SystemExit("Use Linux x86-64 and CPython 3.11.")
    print(sys.version, subprocess.check_output(["uv", "--version"], text=True).strip())
    with tempfile.TemporaryDirectory() as tmp:
        base_lock, base_native = observe("open3d==0.20.0", Path(tmp))
    with tempfile.TemporaryDirectory() as tmp:
        ml_lock, ml_native = observe("open3d[ml]==0.20.0", Path(tmp))
    print("extra adds to frozen tree", sorted(ml_lock - base_lock))
    print("extra adds to native compile", sorted(ml_native - base_native))
    if sys.argv[1:] == ["--model"]:
        from open3d_markers import verify

        verify(Path("release-reports/open3d==0.20.0.json"), base_native, ml_native, observe)
