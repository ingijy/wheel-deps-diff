"""Test a dependency model for this wheel inventory only. No wheel is rebuilt."""

import hashlib
import json
import re
import tempfile
from pathlib import Path

from packaging.requirements import Requirement

# Each tuple identifies an actual CPython wheel tag and its sampled marker values.
PLATFORMS = {
    "manylinux_2_35_x86_64": ("linux", "x86_64"),
    "win_amd64": ("win32", "AMD64"),
    "macosx_11_0_arm64": ("darwin", "arm64"),
    "manylinux_2_35_aarch64": ("linux", "aarch64"),
}
ML = ('(sys_platform == "linux" and platform_machine == "x86_64") or '
      '(sys_platform == "win32" and platform_machine == "AMD64")')
JUPYTER = ML + ' or (sys_platform == "darwin" and platform_machine == "arm64")'
EXPECTED = "9595bbe2c29b3340feb5ac4e45500982d685c18b0699fca7b0c558c9d12a8c8e"


def active(reqs, env):
    names = set()
    for row in reqs:
        req = Requirement(row)
        if req.marker is None or req.marker.evaluate(env):
            req.marker = None
            names.add(str(req))
    return names


def model(report):
    # Express the observed target sets once, independent of the build host.
    inventory = {f["name"].removesuffix(".metadata"): f["metadata_sha256"]
                 for g in report["groups"] for f in g["files"]}
    data = json.dumps(inventory, sort_keys=True, separators=(",", ":")).encode()
    if hashlib.sha256(data).hexdigest() != EXPECTED:
        raise ValueError("release inventory changed, re-check the platform matrix")
    common = report["common_requirements"]
    ml, = [g for g in report["groups"] if "ml" in g["provides_extra"]]
    proposed = list(common)
    for row in ml["distinct_requirements"]:
        rule = JUPYTER if Requirement(row).name in {"ipywidgets", "pywinpty"} else ML
        base, _, marker = row.partition("; ")
        clause = f"({marker}) and ({rule})" if marker else f"({rule})"
        proposed.append(f"{base}; {clause}")
    checks = set()
    caught = 0
    for group in report["groups"]:
        original = common + group["distinct_requirements"]
        for f in group["files"]:
            m = re.fullmatch(r"open3d-0\.20\.0-cp3(1[0-4])-cp3\1-(.+)\.whl\.metadata", f["name"])
            minor, tag = m.groups()
            os_name, machine = PLATFORMS[tag]
            for extra in ("", "ml"):
                env = {"sys_platform": os_name, "platform_machine": machine,
                       "python_version": "3." + minor, "extra": extra}
                observed = active(original, env)
                if active(proposed, env) != observed:
                    raise ValueError(f"changed requirements for {tag}, 3.{minor}, {extra}")
                checks.add((tag, minor, extra))
                # Removing the platform guards should be detectable.
                caught += active(common + ml["distinct_requirements"], env) != observed
    if len(checks) != 40 or caught != 15:
        raise ValueError(f"unexpected coverage {len(checks)}, negative control {caught}")
    print("Matched all 40 direct requirement sets. Unguarded control differs in 15.")
    return ('\n[[tool.uv.dependency-metadata]]\nname = "open3d"\nversion = "0.20.0"\n'
            'requires-python = ">=3.10"\nprovides-extra = ["ml"]\n'
            'requires-dist = ' + json.dumps(proposed) + '\n')


def verify(report_path, base_native, ml_native, observe):
    override = model(json.loads(report_path.read_text(encoding="utf-8")))
    print("Hypothetical resolver input", override)
    for req, expected in [("open3d==0.20.0", base_native), ("open3d[ml]==0.20.0", ml_native)]:
        with tempfile.TemporaryDirectory() as tmp:
            frozen, _ = observe(req, Path(tmp), override)
        if frozen - {"consumer"} != expected:
            raise ValueError(f"{req} package names differ from native resolution")
        print("Model matches native package names for", req)
