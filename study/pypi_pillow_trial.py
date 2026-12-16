"""Live PyPI metadata trial against the Pillow 13.0.0 public release.

This reads and hash-checks PyPI metadata sidecars; it does not download or
install Pillow wheels and does not claim to validate native runtime behavior.
"""
from __future__ import annotations

import json
import subprocess
import sys


def main() -> int:
    command = [
        sys.executable, "-m", "wheel_deps_diff", "--pypi", "pillow==13.0.0",
        "--json",
        "--target", "linux-x64@3.12.0",
        "--target", "linux-arm64@3.12.0",
        "--target", "windows-x64@3.12.0",
        "--target", "macos-arm64@3.12.0",
    ]
    run = subprocess.run(command, text=True, capture_output=True, timeout=240)
    if run.returncode not in (0, 1):
        print(run.stderr[-4000:], file=sys.stderr)
        return run.returncode or 2

    report = json.loads(run.stdout)
    digest_files = {}
    for group in report["groups"]:
        for file in group["files"]:
            digest_files.setdefault(file["metadata_sha256"], []).append(file["name"])

    result = {
        "project": report["project"],
        "version": report["version"],
        "status": report["status"],
        "wheel_count": report["wheel_count"],
        "metadata_groups": len(report["groups"]),
        "group_sizes": [len(group["files"]) for group in report["groups"]],
        "metadata_digests": sorted(digest_files),
        "digest_file_counts": {digest: len(names) for digest, names in sorted(digest_files.items())},
        "digest_file_examples": {digest: sorted(names)[:5] for digest, names in sorted(digest_files.items())},
        "normalized_groups": [
            {
                "requires_python": group.get("requires_python"),
                "provides_extra": group.get("provides_extra"),
                "distinct_requirements": group.get("distinct_requirements"),
                "file_count": len(group["files"]),
            }
            for group in report["groups"]
        ],
        "scenario_differences": {
            scenario["target"]: scenario["differs"]
            for scenario in report["scenarios"]
        },
        "scope": "PyPI metadata sidecars only; no wheel installation or runtime tests",
    }
    rendered = json.dumps(result, sort_keys=True, indent=2)
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
