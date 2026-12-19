"""Check two real cp39 wheels, then replace only the Linux input with a local build."""

import hashlib
import json
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

from release_checks import WHEEL

BASE = "https://files.pythonhosted.org/packages/"
LINUX = "p4p-4.3.1-cp39-cp39-manylinux2014_x86_64.whl"
MAC = "p4p-4.3.1-cp39-cp39-macosx_11_0_universal2.whl"
# Pin the two exact published metadata files used by the direct and narrow probes.
SIDECARS = {
    LINUX: ("75/9d/25655675f2b160b8e434cc58af8ed89d25f8995a1019ddc6464dd409003c/", "0d6241e43e705d651b1e6d3d22e8d1614cb834c0d80357221b4353cba32c6e93"),
    MAC: ("72/b0/343756672b4291d7056ace62cb3efd1f1fe7d05503da43ea16137edec006/", "516f9c2fc773c18f8c54ccba4090d574a14ef9bd9ac0800fba6fa99947dbf62f"),
}


def compare(inputs, expected):
    result = subprocess.run(["uvx", "--isolated", "--no-build", "--with", "packaging==26.4",
                             "--from", WHEEL, "wheel-deps-diff", *map(str, inputs),
                             "--target", "linux-x64@3.9.25", "--json"],
                            capture_output=True, text=True, timeout=90)
    if result.returncode not in (0, 1):
        raise RuntimeError(result.stderr + result.stdout)
    data = json.loads(result.stdout)
    print("Pair", [p.name for p in inputs], result.returncode, data["status"])
    for group in data["groups"]:
        print("  group", group["id"], group["distinct_requirements"], group["files"])
    if (result.returncode != expected or data["status"] != ("match", "different")[expected]
            or data["wheel_count"] != 2 or data["project"] != "p4p" or data["version"] != "4.3.1"):
        raise ValueError("unexpected comparison")


def main(rebuilt):
    if rebuilt.name != LINUX or not rebuilt.is_file():
        raise ValueError("pass the rebuilt cp39 x86-64 wheel")
    with tempfile.TemporaryDirectory() as tmp:
        paths = {}
        for name, (prefix, digest) in SIDECARS.items():
            filename = name + ".metadata"
            with urllib.request.urlopen(BASE + prefix + filename, timeout=30) as stream:
                blob = stream.read(1_000_000)
            if hashlib.sha256(blob).hexdigest() != digest:
                raise ValueError(f"published METADATA changed for {name}")
            paths[name] = Path(tmp) / filename
            paths[name].write_bytes(blob)
        compare([paths[MAC], paths[LINUX]], 1)
        compare([paths[MAC], rebuilt], 0)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
