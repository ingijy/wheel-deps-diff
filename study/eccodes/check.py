"""Reproduce a proposed Windows metadata fix using pinned upstream inputs."""

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile
import tomllib
from email.parser import BytesParser
from pathlib import Path

from packaging.markers import Marker
from packaging.requirements import Requirement

HERE = Path(__file__).resolve().parent
SETUP_SHA = "5af547c915e550f0a34d228746bd10ea34aee0814d5fd5ea70600efa6878f834"
SCRIPT = "scripts/wheel-windows.sh"
COMMAND = "python setup.py --binary-wheel bdist_wheel"


def generate(source, base, version, windows, flag):
    # No shell build script, binary extension or package import is needed.
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        work = Path(tmp)
        # On Windows --binary-wheel scans this directory for bundled DLLs.
        # dist_info does not compile or copy them.
        (work / "eccodes").mkdir()
        for path in ("setup.py", "setup.cfg", "README.rst", "CHANGELOG.rst", "gribapi/bindings.py"):
            dest = work / path
            dest.parent.mkdir(exist_ok=True)
            dest.write_bytes((source / path).read_bytes().replace(b"\r\n", b"\n"))
        if hashlib.sha256((work / "setup.py").read_bytes()).hexdigest() != SETUP_SHA:
            raise RuntimeError("unexpected setup.py revision")
        env = dict(os.environ)
        env.pop("DEPEND_ON_ECCODESLIB", None)
        if flag:
            env["DEPEND_ON_ECCODESLIB"] = "1"
        args = ["--binary-wheel"] if windows else []
        result = subprocess.run([sys.executable, "-I", "setup.py", *args, "dist_info"],
                                env=env, cwd=work, capture_output=True, timeout=45)
        if result.returncode:
            raise RuntimeError(result.stderr.decode(errors="replace"))
        info = work / f"eccodes-{version}.dist-info" / "METADATA"
        if not info.is_file():
            raise RuntimeError(f"expected ecCodes {version} metadata, check the source revision")
        return info.read_bytes()


def project_lock(root, lines):
    root.mkdir()
    (root / "pyproject.toml").write_text(
        '[project]\nname="consumer"\nversion="1"\nrequires-python=">=3.11"\n'
        'dependencies=["eccodes==2.50.1"]\n[[tool.uv.dependency-metadata]]\n'
        'name="eccodes"\nversion="2.50.1"\nrequires-dist=' + json.dumps(lines) + "\n"
    )
    subprocess.run(["uv", "lock", "--python", sys.executable, "--no-python-downloads",
                    "--no-build", "--no-cache", "--exclude-newer", "2026-12-12T00:00:00Z",
                    "--default-index", "https://pypi.org/simple"],
                   cwd=root, check=True, timeout=120)
    lock = tomllib.loads((root / "uv.lock").read_text())
    [parent] = [p for p in lock["package"] if p["name"] == "eccodes"]
    edges = [e for e in parent["dependencies"] if e["name"] == "eccodeslib"]
    print("  uv lock with metadata override:", edges)
    if edges:
        for platform_name, wanted in (("linux", True), ("darwin", True), ("win32", False)):
            present = any("marker" not in edge or
                          Marker(edge["marker"]).evaluate({"sys_platform": platform_name})
                          for edge in edges)
            if present != wanted:
                raise RuntimeError(f"unexpected lock condition for {platform_name}")
        print("  lock condition verified for Linux, macOS and Windows")
    return edges


def check(source, root, online, version):
    (root / "scripts").mkdir()
    script = root / SCRIPT
    script.write_bytes((source / SCRIPT).read_bytes().replace(b"\r\n", b"\n"))
    original = script.read_text()
    if original.splitlines().count(COMMAND) != 1:
        raise RuntimeError("unexpected Windows packaging command")
    if '"DEPEND_ON_ECCODESLIB": "1"' not in (source / ".github/workflows/cd.yml").read_text():
        raise RuntimeError("unexpected generic release settings")
    subprocess.run(["git", "apply", str(HERE / "windows.patch")], cwd=root, check=True)
    if script.read_text() != original.replace(COMMAND, "DEPEND_ON_ECCODESLIB=1 " + COMMAND):
        raise RuntimeError("unexpected patch")
    print("patch applies, one scoped environment assignment")
    generic = generate(source, root, version, windows=False, flag=True)
    for phase, fixed in (("before", False), ("after", True)):
        pair = root / phase
        pair.mkdir()
        win = generate(source, root, version, windows=True, flag=fixed)
        (pair / f"eccodes-{version}-cp312-cp312-win_amd64.whl.metadata").write_bytes(win)
        (pair / f"eccodes-{version}-py3-none-any.whl.metadata").write_bytes(generic)
        diff = subprocess.run(
            [sys.executable, *(["-I"] if sys.flags.isolated else []),
             "-m", "wheel_deps_diff", "--json", str(pair)],
            capture_output=True, text=True, timeout=30,
        )
        if diff.returncode != int(not fixed):
            raise RuntimeError(diff.stdout + diff.stderr)
        deps = BytesParser().parsebytes(win).get_all("Requires-Dist", [])
        report = json.loads(diff.stdout)
        if report["version"] != version:
            raise RuntimeError("unexpected binding version in comparison")
        print(version, phase, report["status"], deps)
        parsed = [Requirement(dep) for dep in deps]
        for system, wanted in (("Linux", fixed), ("Darwin", fixed), ("Windows", False)):
            active = any(r.name == "eccodeslib" and
                         (not r.marker or r.marker.evaluate({"platform_system": system}))
                         for r in parsed)
            if active != wanted:
                raise RuntimeError(f"unexpected marker result on {system}")
            print(f"  {system}: eccodeslib active={active}")
        if online and bool(project_lock(root / ("lock-" + phase), deps)) != fixed:
            raise RuntimeError("unexpected direct lock edge")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("--binding-version", choices=("2.50.1", "2.51.0"), default="2.50.1")
    parser.add_argument("--lock", action="store_true", help="query PyPI with uv")
    args = parser.parse_args()
    if args.lock and args.binding_version != "2.50.1":
        parser.error("--lock is pinned to the historical 2.50.1 experiment")
    print(platform.system(), platform.python_version())
    with tempfile.TemporaryDirectory() as folder:
        check(args.source.resolve(), Path(folder), args.lock, args.binding_version)
