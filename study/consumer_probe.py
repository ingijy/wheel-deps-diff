"""Compare uv's direct and frozen installs in disposable Linux x86-64 envs.

Read wheel_followup.py reports first. Network access to PyPI is needed.
Only p4p is imported, and only for an in-process value round trip.
"""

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

P = "p4p==4.3.1"
U = "uncompyle6==3.9.3"
CAP = "numpy<2; python_version == '3.9' and sys_platform == 'linux' and platform_machine == 'x86_64'"
RESOLVE = ["--no-build", "--default-index", "https://pypi.org/simple",
           "--exclude-newer", "2026-12-19T00:00:00Z", "-v"]
SMOKE = """from p4p import Type, Value
v = Value(Type([('n','i')]), {'n': 42})
if v.n != 42:
    raise ValueError('p4p round trip failed')
print('value', v.n)
"""


def run(folder, *args, strict=True):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("UV_", "PIP_", "PYTHON", "VIRTUAL_ENV"))}
    env.update(UV_CACHE_DIR=str(folder / "cache"), OPENBLAS_NUM_THREADS="1")
    cmd = ["uv", "--no-python-downloads", *args] if args[0] != "probe" else args[1:]
    r = subprocess.run(cmd, cwd=folder, text=True, env=env, timeout=130, capture_output=True)
    for line in r.stderr.splitlines():
        if ("Selecting: " in line or ".whl.metadata" in line) and any(
                s in line for s in ("p4p-", "uncompyle6-", "p4p==", "uncompyle6==")):
            print(" ", line)
    if strict and r.returncode:
        raise RuntimeError(f"{args[0]} failed: {(r.stdout + r.stderr)[-1300:]}")
    return r


def inspect(folder, pin):
    report = json.loads(Path("release-reports", pin + ".json").read_text(encoding="utf-8"))
    lib, version = pin.split("==")
    [site] = (folder / ".venv/lib").glob("python*/site-packages")
    meta = (site / f"{lib}-{version}.dist-info/METADATA").read_bytes()
    sha = hashlib.sha256(meta).hexdigest()
    matched = [f["name"] for g in report["groups"] for f in g["files"]
               if f["metadata_sha256"] == sha]
    if not matched:
        raise ValueError("Installed METADATA does not match the verified inventory")
    print("  installed METADATA", sha, "matching sidecars", len(matched))
    print("  requires", BytesParser().parsebytes(meta).get_all("Requires-Dist"))
    deps = {}
    for path in site.glob("*.dist-info/METADATA"):
        headers = BytesParser().parsebytes(path.read_bytes(), headersonly=True)
        deps[headers["Name"].lower().replace("_", "-")] = headers["Version"]
    print("  installed", sorted(deps.items()))
    if deps.get(lib) != version:
        raise ValueError("wrong project version")
    return sha, deps


def observe(folder, pin, py, mode, requires, extra):
    exe = str(folder / ".venv/bin/python")
    print("Probe", pin, py, mode, requires, extra)
    if mode == "direct":
        run(folder, "venv", "--python", py, ".venv")
        run(folder, "pip", "install", "--python", exe, pin, *RESOLVE)
    else:
        (folder / "pyproject.toml").write_text(
            '[project]\nname="consumer"\nversion="1"\nrequires-python='
            + json.dumps(requires) + "\ndependencies=" + json.dumps([pin, *extra]) + "\n",
            encoding="utf-8")
        run(folder, "lock", "--python", py, *RESOLVE)
        lock = folder / "uv.lock"
        before = lock.read_bytes()
        print("  lock", [(p["name"], p["version"]) for p in tomllib.loads(before.decode())["package"]
                         if p["name"] in {"numpy", "xdis", "p4p", "uncompyle6"}])
        run(folder, "sync", "--python", py, "--frozen", "--no-build", "--no-install-project")
        if lock.read_bytes() != before:
            raise ValueError("Frozen sync changed the lock")
    sha, deps = inspect(folder, pin)
    check = run(folder, "pip", "check", "--python", exe, strict=False)
    print("  check", check.returncode, (check.stdout + check.stderr).strip()[-680:])
    smoke = None
    if pin == P:
        smoke = run(folder, "probe", exe, "-I", "-c", SMOKE, strict=False)
        print("  smoke", smoke.returncode, (smoke.stdout + smoke.stderr).strip()[-1100:])
    dep = "numpy" if pin == P else "xdis"
    print("RESULT", pin, mode, requires, dep, deps.get(dep), "check", check.returncode,
          "smoke", smoke.returncode if smoke else "not run", "METADATA", sha[:10])


if __name__ == "__main__":
    if (sys.platform, platform.machine(), sys.version_info[:2]) != ("linux", "x86_64", (3, 12)):
        raise SystemExit("Use Linux x86-64 and CPython 3.12 as the driver.")
    failures = []
    for pin, py, spec, cap in [(U, sys.executable, ">=3.12,<3.13", "xdis<6.2"),
                                (P, sys.executable, ">=3.9", CAP),
                                (P, "3.9", ">=3.9", CAP)]:
        cases = [("direct", "-", []), ("frozen", spec, []), ("capped", spec, [cap])]
        if py == "3.9":
            cases.append(("narrow", ">=3.9,<3.10", []))
        for mode, requires, extra in cases:
            try:
                with tempfile.TemporaryDirectory() as tmp:
                    observe(Path(tmp), pin, py, mode, requires, extra)
            except (RuntimeError, subprocess.TimeoutExpired, ValueError) as exc:
                failures.append((pin, py, mode))
                print("incomplete", pin, py, mode, str(exc))
    if failures:
        raise SystemExit(f"Review incomplete probes: {failures}")
