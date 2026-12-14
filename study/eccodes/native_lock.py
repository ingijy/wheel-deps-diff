"""Create portable uv projects for PyPI, paired rebuilds and a Linux target."""

import hashlib
import json
import platform
import shutil
import subprocess
import sys
import tomllib
from email.parser import BytesParser
from pathlib import Path
from zipfile import ZipFile

from packaging.markers import Marker
from packaging.requirements import Requirement

GENERIC = "eccodes-2.50.1-py3-none-any.whl"
WINDOWS = "eccodes-2.50.1-cp312-cp312-win_amd64.whl"
PROJECT = """\
[project]
name = "consumer"
version = "1"
requires-python = ">=3.11"
dependencies = ["eccodes==2.50.1"]
"""

INDEX = """\
[tool.uv.sources]
eccodes = { index = "rebuilt" }

[[tool.uv.index]]
name = "rebuilt"
url = "simple"
explicit = true
"""

LINUX_TARGET = """\
[tool.uv]
required-environments = [
    "sys_platform == 'linux' and platform_machine == 'x86_64' and python_version == '3.12'",
]
"""


def digest(data):
    return hashlib.sha256(data).hexdigest()


def inspect(wheel, marked):
    with ZipFile(wheel) as z:
        data = z.read("eccodes-2.50.1.dist-info/METADATA")
        deps = BytesParser().parsebytes(data).get_all("Requires-Dist", [])
        dlls = {n: digest(z.read(n)) for n in z.namelist() if n.lower().endswith(".dll")}
        extension = any(n.startswith("eccodes/_eccodes.") and n.endswith(".pyd")
                        for n in z.namelist())
    print(wheel, digest(wheel.read_bytes()), "Requires-Dist", deps)
    if wheel.name == WINDOWS:
        if not extension or "eccodes/eccodes.dll" not in dlls:
            raise RuntimeError("Windows wheel missing extension or ecCodes DLL")
        print("  DLL hashes:", dlls)
    elif dlls or extension:
        raise RuntimeError("unexpected Windows binaries in generic wheel")
    reqs = {Requirement(x) for x in deps}
    expected = {Requirement(x) for x in ("numpy", "attrs", "cffi", "findlibs")}
    if marked:
        expected.add(Requirement("eccodeslib; platform_system != 'Windows'"))
    if reqs != expected or len(deps) != len(expected):
        raise RuntimeError("unexpected direct dependencies")
    return dlls


def prepare_pair(base, phase, policy):
    folder = base / "simple" / "eccodes"
    folder.mkdir(parents=True)
    fixed = phase == "after"
    sources = [Path("wheels", phase, WINDOWS), Path("wheels", GENERIC)]
    links = []
    hashes = {}
    for path in sources:
        target = folder / path.name
        shutil.copyfile(path, target)
        sha = digest(target.read_bytes())
        hashes[target.name] = "sha256:" + sha
        links.append(f'<a href="{target.name}#sha256={sha}">{target.name}</a><br>')
    (folder / "index.html").write_text("<html><body>\n" + "\n".join(links) + "\n</body></html>")
    (base / "pyproject.toml").write_text(PROJECT + policy + INDEX)
    check = subprocess.run(
        [sys.executable, "-I", "-m", "wheel_deps_diff", "--json", str(folder)],
        text=True, capture_output=True, timeout=60,
    )
    if check.returncode != int(not fixed):
        raise RuntimeError(check.stdout + check.stderr)
    print(base.name, "wheel-deps-diff", json.loads(check.stdout)["status"], check.returncode)
    return hashes


def check_edges(edges, fixed):
    # uv can select different runtime versions for different platforms.
    if not fixed and edges:
        raise RuntimeError("unexpected runtime in the control lock")
    for os_name, system, arch in (("win32", "Windows", "AMD64"),
                                  ("linux", "Linux", "x86_64"),
                                  ("darwin", "Darwin", "arm64")):
        env = {"sys_platform": os_name, "platform_system": system, "platform_machine": arch}
        active = [e for e in edges if "marker" not in e or Marker(e["marker"]).evaluate(env)]
        if len(active) != int(fixed and system != "Windows"):
            raise RuntimeError(f"unexpected active runtime edges on {system}: {active}")
        print(f"  {system}: {len(active)} active eccodeslib edge(s)")


def make_project(phase):
    base = Path("cases", phase)
    fixed = phase in {"after", "targeted"}
    public = phase == "published"
    options = ["--exclude-newer", "2026-12-12T00:00:00Z"]
    if public:
        base.mkdir(parents=True)
        (base / "pyproject.toml").write_text(PROJECT)
        pins = json.loads((Path(__file__).resolve().parents[1] / "pairs.json").read_text())
        hashes = {name: "sha256:" + pins[name]["wheel"] for name in (WINDOWS, GENERIC)}
        options += ["--no-config", "--default-index", "https://pypi.org/simple"]
    elif phase == "targeted":
        # Keep the patched wheels. Replace the date cutoff with a platform requirement.
        hashes = prepare_pair(base, "after", LINUX_TARGET)
        options = []
    else:
        hashes = prepare_pair(base, phase, "")
        # Local files have no PyPI upload time. Keep the same cutoff for all dependencies.
        options += ["--exclude-newer-package", "eccodes=false"]
    proc = subprocess.run(
        ["uv", "lock", "-v", "--no-cache", "--no-build", "--no-python-downloads",
         "--python", sys.executable, *options],
        cwd=base, text=True, capture_output=True, timeout=180,
    )
    if proc.returncode:
        raise RuntimeError(proc.stderr[-3000:])
    chosen = [line for line in proc.stderr.splitlines() if "Selecting: eccodes==" in line]
    print(phase, "metadata selection:", chosen)
    lock = (base / "uv.lock").read_bytes()
    print("  uv.lock sha256:", digest(lock))
    packages = tomllib.loads(lock.decode())["package"]
    for package in packages:
        if package["name"] in {"eccodeslib", "eckitlib"}:
            files = [(w.get("url") or w["path"]).rsplit("/", 1)[-1]
                     for w in package.get("wheels", [])]
            print("  runtime:", package["name"], package["version"],
                  "wheel count:", len(files), "cp312 Linux x86-64 candidates:",
                  [n for n in files if "linux" in n and "x86_64" in n
                   and ("cp312" in n or "py3-" in n)])
    [pkg] = [p for p in packages if p["name"] == "eccodes"]
    if public:
        actual = {w["url"].rsplit("/", 1)[-1]: w["hash"] for w in pkg["wheels"]}
        if not hashes.items() <= actual.items():
            raise RuntimeError("published wheel digests differ from the recorded pair")
    else:
        actual = {Path(w["path"]).name: w["hash"] for w in pkg["wheels"]}
        if actual != hashes or pkg["source"] != {"registry": "simple"}:
            raise RuntimeError("expected both rebuilt wheels in the lock")
    edges = [e for e in pkg["dependencies"] if e["name"] == "eccodeslib"]
    print("  direct lock edges to eccodeslib:", edges)
    selected = WINDOWS.replace("cp312", "cp311") if public else WINDOWS
    if not any(selected in line for line in chosen):
        raise RuntimeError("uv selected different metadata, reassess the control")
    check_edges(edges, fixed)


if __name__ == "__main__":
    print(platform.platform(), sys.version, subprocess.check_output(["uv", "--version"], text=True))
    inspect(Path("wheels", GENERIC), True)
    before = inspect(Path("wheels/before", WINDOWS), False)
    after = inspect(Path("wheels/after", WINDOWS), True)
    if before != after:
        raise RuntimeError("bundled DLL bytes differ")
    for case in ("before", "after", "published", "targeted"):
        make_project(case)
