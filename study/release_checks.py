"""Check specific public releases using the published wheel. No target installs."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

WHEEL = (
    "https://github.com/ingijy/wheel-deps-diff/releases/download/v0.1.0/"
    "wheel_deps_diff-0.1.0-py3-none-any.whl"
    "#sha256=302f5ce774467247d6646df46c713f58367ff382822fc645f2481ed99ee6a68e"
)
# Cases from upstream reports, plus a subset of the historical examples in
# https://discuss.python.org/t/enforcing-consistent-metadata-for-packages/50008/6
# chosen for multi-platform native wheels. This is not a prevalence sample.
CASES = {
    "torch==2.16.0": [],
    "open3d==0.19.0": [],
    "open3d==0.20.0": ["--extra", "ml"],
    "ray==2.61.0": [],
    "onnxruntime==1.32.0": [],
    "onnxruntime-gpu==1.32.0": [],
    "mediapipe==1.5.0": [],
    "pyresample==1.35.0": [],
    "pysam==0.24.1": [],
    "vispy==0.17.0": [],
    "gensim==4.4.0": [],
    "eccodes==2.50.1": [],
    "sherpa-onnx==2.0.4": [],
}


def summarize(report):
    groups = report["groups"]
    inventory = {f["name"].removesuffix(".metadata"): f["metadata_sha256"]
                 for g in groups for f in g["files"]}
    if len(inventory) != report["wheel_count"] or report["source"]["yanked_wheels"]:
        raise ValueError("incomplete inventory or yanked files, review manually")
    fingerprint = hashlib.sha256(
        json.dumps(inventory, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    print("inventory", len(inventory), fingerprint, "payloads",
          report["source"]["verified_metadata_payloads"])
    print("group sizes", [len(g["files"]) for g in groups])
    if len(groups) < 2:
        return
    for g in groups:
        print("group", g["id"], "python", repr(g["requires_python"]),
              "extras", g["provides_extra"], "distinct", g["distinct_requirements"])
        for f in g["files"]:
            print(" ", g["id"], f["name"], f["metadata_sha256"])
    for s in report["scenarios"]:
        print("scenario", s["target"], s["groups"] if s["differs"] else "same")


def trial(pin, args, out):
    cmd = ["uvx", "--isolated", "--no-build", "--with", "packaging==26.4",
           "--from", WHEEL, "wheel-deps-diff", "--pypi", pin, *args, "--json"]
    print("trial", pin, args)
    run = subprocess.run(cmd, capture_output=True, text=True, timeout=150)
    if run.returncode not in (0, 1) or not run.stdout.strip():
        raise RuntimeError((run.stderr + run.stdout)[-650:])
    report = json.loads(run.stdout)
    if (report["status"] != ("match", "different")[run.returncode]
            or report["project"] + "==" + report["version"] != pin):
        raise ValueError("unexpected release or exit status")
    print("exit", run.returncode, report["status"])
    summarize(report)
    (out / (pin + ".json")).write_text(run.stdout, encoding="utf-8")


if __name__ == "__main__":
    print(sys.version, subprocess.check_output(["uv", "--version"], text=True).strip())
    output = Path("release-reports")
    output.mkdir(exist_ok=True)
    failed = []
    for name in sys.argv[1:] or CASES:
        try:
            trial(name, CASES[name], output)
        except (RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
            print("incomplete", name, repr(exc))
            failed.append(name)
    if failed:
        raise SystemExit(f"Incomplete trials: {failed}")
