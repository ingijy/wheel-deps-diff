"""Check fixed public wheel pairs. Never install the sampled distributions."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import tempfile
from email.parser import BytesParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
from urllib.request import Request, urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
ARM = (r"cp311-cp311-.*armv7l", r"cp312-cp312-.*aarch64")
# (project, release, wheel selectors, dependency, expected on first/second)
CASES = [
    ("eccodes", "2.50.1", (r"cp312-cp312-win_amd64", r"py3-none-any"),
     "eccodeslib", (False, True)),
    ("sherpa-onnx", "1.13.8", ARM, "sherpa-onnx-core", (False, True)),
    ("sherpa-onnx", "2.0.4", ARM, "sherpa-onnx-core", (True, True)),
]


def get(url: str, limit: int) -> bytes:
    request = Request(url, headers={"User-Agent": "wheel-deps-diff/0.1 (public release study)"})
    with urlopen(request, timeout=40) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("response too large")
    return data


def pair(project: str, version: str, selectors: tuple[str, str],
         dependency: str, expected: tuple[bool, bool], folder: Path) -> None:
    index = json.loads(get(f"https://pypi.org/pypi/{project}/{version}/json", 2**22))
    prefix = project.replace("-", "_") + "-" + version + "-"
    files = [item for item in index["urls"] if item["packagetype"] == "bdist_wheel"]
    print(f"{project} {version} (two of {len(files)} wheels)")
    pinned = json.loads((ROOT / "study" / "pairs.json").read_text())
    observed = []
    hashes = {}
    for selector in selectors:
        pattern = re.escape(prefix) + selector + r"\.whl"
        candidates = [item for item in files if re.fullmatch(pattern, item["filename"])
                      and "musllinux" not in item["filename"]]
        if len(candidates) != 1:
            raise ValueError(f"selector {selector} matched {len(candidates)} wheels")
        item = candidates[0]
        url, name = item["url"], item["filename"]
        parts = urlsplit(url)
        if (parts.scheme != "https" or parts.netloc != "files.pythonhosted.org"
                or not re.fullmatch(r"[A-Za-z0-9_.+-]+", name)
                or unquote(parts.path.split("/")[-1]) != name):
            raise ValueError("unexpected file source")
        data = get(url, 32 * 1024**2)
        sha = hashlib.sha256(data).hexdigest()
        if sha != item["digests"]["sha256"]:
            raise ValueError("wheel checksum mismatch")
        path = folder / name
        path.write_bytes(data)
        with ZipFile(path) as archive:
            [info] = [i for i in archive.infolist() if i.filename.endswith(".dist-info/METADATA")]
            if info.file_size > 4 * 1024**2:
                raise ValueError("oversized metadata")
            metadata = archive.read(info)
        if get(url + ".metadata", 4 * 1024**2) != metadata:
            raise ValueError("PyPI sidecar and embedded METADATA disagree")
        hashes[name] = hashlib.sha256(metadata).hexdigest()
        if pinned.get(name) != {"wheel": sha, "metadata": hashes[name]}:
            raise ValueError("payload differs from recorded checksums")
        fields = BytesParser().parsebytes(metadata).get_all("Requires-Dist", [])
        relevant = [f for f in fields if re.match(re.escape(dependency) + r"\b", f, re.I)]
        observed.append(bool(relevant))
        print(f"  {name}  wheel={sha}  metadata={hashes[name]}")
        print(f"    {dependency}: {ascii(relevant)}")

    result = subprocess.run(
        [sys.executable, "-m", "wheel_deps_diff", "--json", str(folder),
         "--target", "linux-arm64@3.12.0", "--target", "windows-x64@3.12.0"],
        cwd=ROOT, capture_output=True, text=True, timeout=30,
    )
    if result.returncode not in (0, 1):
        raise RuntimeError(result.stdout + result.stderr)
    report = json.loads(result.stdout)
    reported = {f["name"]: f["metadata_sha256"] for g in report["groups"] for f in g["files"]}
    active = {s["target"]: s["differs"] for s in report["scenarios"]}
    print(f"  {report['status']}  active differences: {active}")
    different = expected[0] != expected[1]
    if tuple(observed) != expected or hashes != reported or result.returncode != int(different):
        raise ValueError("observations changed, inspect the raw evidence")
    if active["linux-arm64@3.12.0"] != different:
        raise ValueError("unexpected Linux marker result")
    if project == "eccodes" and active["windows-x64@3.12.0"]:
        raise ValueError("unexpected Windows marker result")


if __name__ == "__main__":
    for case in CASES:
        with tempfile.TemporaryDirectory() as tmp:
            pair(*case, Path(tmp))
