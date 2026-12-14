"""Compare whole PyPI releases and observe the corresponding uv lock edges."""

import hashlib
import json
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PINS = [("eccodes", "2.50.1", "eccodeslib"),
        ("sherpa-onnx", "1.13.8", "sherpa-onnx-core"),
        ("sherpa-onnx", "2.0.4", "sherpa-onnx-core")]


EXPECTED = {
    ("eccodes", "2.50.1"): ("576deac399aa0e87231520c66151391011eb9724fb66000a6e0af1cdb6dac4c3", [6, 1], False),
    ("sherpa-onnx", "1.13.8"): ("16f7d180cd771426dff2bd469ee1c1dbb7c29a04db52a33096f16324a74aa8eb", [58, 7], False),
    ("sherpa-onnx", "2.0.4"): ("4b0d37aab4cd807336f353fb8052b4ff365d2ae542ef011fcf1468b8b2993dd3", [73], True),
}


def report(project, version):
    run = subprocess.run(
        [sys.executable, "-m", "wheel_deps_diff", "--pypi", project + "==" + version,
         "--json", "--target", "linux-arm64@3.12.0", "--target", "windows-x64@3.12.0"],
        cwd=ROOT, text=True, capture_output=True, timeout=180,
    )
    if run.returncode not in (0, 1):
        raise RuntimeError(run.stderr + run.stdout)
    detail = json.loads(run.stdout)
    inventory = {}
    for group in detail["groups"]:
        files = group["files"]
        print("  group", group["id"], "count", len(files), "requires_python",
              repr(group["requires_python"]), "extras", group["provides_extra"],
              "distinct", group["distinct_requirements"])
        for file in files:
            inventory[file["name"].removesuffix(".metadata")] = file["metadata_sha256"]
        print("  examples", files[0]["name"], "...", files[-1]["name"])
    canonical = json.dumps(inventory, sort_keys=True, separators=(",", ":")).encode()
    digest = hashlib.sha256(canonical).hexdigest()
    print("  inventory", len(inventory), "sha256", digest)
    print("  source", detail["source"])
    print("  common", detail["common_requirements"])
    print("  scenario differences", {s["target"]: s["differs"] for s in detail["scenarios"]})
    expected_digest, counts, _ = EXPECTED[project, version]
    if digest != expected_digest or [len(g["files"]) for g in detail["groups"]] != counts:
        raise ValueError("the index or normalized group sizes have changed")
    return inventory


def observe_lock(project, version, dependency):
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        (base / "pyproject.toml").write_text(
            '[project]\nname="consumer"\nversion="1"\nrequires-python=">=3.11"\n'
            f'dependencies=["{project}=={version}"]\n'
        )
        run = subprocess.run(
            ["uv", "lock", "--python", sys.executable, "--no-python-downloads", "-v",
             "--no-build", "--no-config", "--no-cache", "--default-index", "https://pypi.org/simple",
             "--exclude-newer", "2026-12-12T00:00:00Z"],
            cwd=base, text=True, capture_output=True, timeout=120,
        )
        if run.returncode:
            raise RuntimeError("could not generate the public lock: " + run.stderr[-800:])
        for line in run.stderr.splitlines():
            if f"Selecting: {project}==" in line:
                print(" ", line)
        lock = tomllib.loads((base / "uv.lock").read_text())
        [package] = [p for p in lock["package"] if p["name"] == project]
        edges = [r for r in package.get("dependencies", []) if r["name"] == dependency]
        print(f"  direct lock edges to {dependency}: {edges}")
        return bool(edges)


if __name__ == "__main__":
    print(subprocess.check_output(["uv", "--version"], text=True).strip(), sys.version)
    verified = json.loads((ROOT / "study" / "pairs.json").read_text())
    all_files = {}
    for name, pin, dep in PINS:
        print(name, pin)
        all_files.update(report(name, pin))
        if observe_lock(name, pin, dep) != EXPECTED[name, pin][2]:
            raise ValueError("observed lock edge has changed")
    for wheel, evidence in verified.items():
        if all_files.get(wheel) != evidence["metadata"]:
            raise ValueError(f"index differs from the embedded payload for {wheel}")
    print(f"Cross-checked {len(verified)} embedded digests against {len(all_files)} index entries.")
