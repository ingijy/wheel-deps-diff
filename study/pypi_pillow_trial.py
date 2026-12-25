"""Live PyPI metadata trial against the Pillow 13.0.0 public release.

This reads and hash-checks PyPI metadata sidecars; it does not download or
install Pillow wheels and does not claim to validate native runtime behavior.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from email.parser import BytesParser
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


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
        # With --json the CLI writes input errors to stdout, even on exit 2.
        if run.stderr:
            print(run.stderr[-4000:].rstrip(), file=sys.stderr)
        if run.stdout:
            print(run.stdout[-4000:].rstrip(), file=sys.stderr)
        return run.returncode

    report = json.loads(run.stdout)
    digest_files = {}
    for group in report["groups"]:
        for file in group["files"]:
            digest_files.setdefault(file["metadata_sha256"], []).append(file["name"])

    sidecar_headers = {}
    line_endings = {}
    reference = None
    equal_after_crlf_to_lf = None
    if len(digest_files) > 1:
        request = Request(
            "https://pypi.org/pypi/pillow/13.0.0/json",
            headers={"User-Agent": "wheel-deps-diff/0.1 (public release study)"},
        )
        with urlopen(request, timeout=30) as response:
            release = json.load(response)
        by_filename = {item["filename"]: item for item in release["urls"]}
        for digest, names in sorted(digest_files.items()):
            # The CLI reports sidecars, while the release index lists wheels.
            filename = min(names).removesuffix(".metadata")
            item = by_filename[filename]
            parts = urlsplit(item["url"])
            if parts.scheme != "https" or parts.netloc != "files.pythonhosted.org":
                raise ValueError("unexpected PyPI file host")
            sidecar_request = Request(
                item["url"] + ".metadata",
                headers={"User-Agent": "wheel-deps-diff/0.1 (public release study)"},
            )
            with urlopen(sidecar_request, timeout=30) as response:
                metadata = response.read(4 * 1024 * 1024 + 1)
            if len(metadata) > 4 * 1024 * 1024:
                raise ValueError("metadata sidecar too large")
            actual_digest = hashlib.sha256(metadata).hexdigest()
            if actual_digest != digest:
                raise ValueError("metadata sidecar digest disagrees with tool output")
            # Compare the entire verified payload, including the description.
            # Preserve bare CR, whitespace, header order and the final newline.
            pairs = metadata.count(b"\r\n")
            line_endings[digest] = {
                "bytes": len(metadata),
                "crlf": pairs,
                "lf": metadata.count(b"\n") - pairs,
                "bare_cr": metadata.count(b"\r") - pairs,
            }
            normalized = metadata.replace(b"\r\n", b"\n")
            if reference is None:
                reference = normalized
                equal_after_crlf_to_lf = True
            elif normalized != reference:
                equal_after_crlf_to_lf = False
            message = BytesParser().parsebytes(metadata)
            sidecar_headers[digest] = {
                key: message.get_all(key, [])
                for key in sorted(set(message.keys()))
            }

    differing_headers = {}
    if sidecar_headers:
        all_keys = sorted({key for headers in sidecar_headers.values() for key in headers})
        for key in all_keys:
            values = {
                digest: headers.get(key, [])
                for digest, headers in sidecar_headers.items()
            }
            if len({json.dumps(value, sort_keys=True) for value in values.values()}) > 1:
                differing_headers[key] = values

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
        "representative_sidecar_header_differences": differing_headers,
        "representative_line_endings": line_endings,
        "equal_after_crlf_to_lf": equal_after_crlf_to_lf,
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
