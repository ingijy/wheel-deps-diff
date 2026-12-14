"""Reproduce Wetterdienst #4695 against the original and corrected wheel pairs.

Run from the root of this study on Linux x86-64 with Python 3.12. The two
recorded road weather reports come from the Wetterdienst 0.205.0 test suite.
"""

import hashlib
import subprocess
import sys
import tomllib
from importlib.metadata import version
from io import BytesIO
from pathlib import Path

SAMPLES = (
    "swis2-ISXD70_DWKK_LATEST-HH---bin",
    "swis2-ISXD70_DWLH_LATEST-LH---bin",
)


def decode(phase, directory):
    from wetterdienst.util.eccodes import bufr_is_available

    print("wetterdienst", version("wetterdienst"), "pdbufr", version("pdbufr"),
          "eccodes", version("eccodes"), flush=True)
    ready = bufr_is_available()
    print(phase, "bufr_is_available:", ready)
    if phase == "before":
        if ready:
            raise RuntimeError("Control has a reader, check for a system installation")
        return
    if not ready:
        raise RuntimeError("Reader unavailable with the corrected wheel pair")

    import eccodes
    from wetterdienst.provider.dwd.road.api import DwdRoadRequest, DwdRoadValues
    from wetterdienst.util.network import File

    library = Path(eccodes.codes_get_library_path()).resolve()
    if not library.is_relative_to(Path(sys.prefix).resolve()) or "eccodeslib" not in library.parts:
        raise RuntimeError(f"unexpected loaded library: {library}")
    print("library:", library)
    parameters = list(DwdRoadRequest.metadata["15_minutes"]["data"])
    parse = DwdRoadValues._DwdRoadValues__parse_dwd_road_weather_data
    for name in SAMPLES:
        data = (directory / name).read_bytes()
        report = File(url=name, content=BytesIO(data), status=200)
        readings = parse(report, parameters).drop_nulls("value")
        print(name, len(data), "bytes, non-null readings:", readings.height,
              "stations:", readings["station_id"].n_unique())
        if readings.is_empty():
            raise RuntimeError("a nonempty weather report returned no readings")


def trial(phase, directory):
    from native_lock import WINDOWS, prepare_pair

    root = Path("weather-cases", phase)
    prepare_pair(root, phase, "")
    project = root / "pyproject.toml"
    project.write_text(project.read_text().replace(
        '["eccodes==2.50.1"]', '["wetterdienst[bufr]==0.205.0", "eccodes==2.50.1"]'
    ))
    result = subprocess.run(
        ["uv", "lock", "-v", "--no-build", "--no-python-downloads", "--python", sys.executable,
         "--exclude-newer", "2026-12-12T00:00:00Z", "--exclude-newer-package", "eccodes=false"],
        cwd=root, text=True, capture_output=True, timeout=200,
    )
    if result.returncode:
        raise RuntimeError(result.stderr[-2500:])
    selected = [s for s in result.stderr.splitlines() if "Selecting: eccodes==" in s]
    print(phase, selected, flush=True)
    if not any(WINDOWS in line for line in selected):
        raise RuntimeError("resolver did not read the Windows wheel")
    lock = (root / "uv.lock").read_bytes()
    packages = tomllib.loads(lock.decode())["package"]
    [binding] = [p for p in packages if p["name"] == "eccodes"]
    edges = [d for d in binding.get("dependencies", []) if d["name"] == "eccodeslib"]
    print(phase, "lock sha256", hashlib.sha256(lock).hexdigest(), "runtime edges:", edges)
    if binding["source"] != {"registry": "simple"} or bool(edges) != (phase == "after"):
        raise RuntimeError("unexpected lock source or runtime dependency")
    subprocess.run(["uv", "sync", "--frozen", "--no-build", "--no-python-downloads",
                    "--python", sys.executable], cwd=root, check=True, timeout=240)
    if lock != (root / "uv.lock").read_bytes():
        raise RuntimeError("lock changed during sync")
    py = (root / ".venv/bin/python").absolute()
    check = subprocess.run(["uv", "pip", "check", "--python", str(py)],
                           cwd=root, text=True, capture_output=True, timeout=30)
    log = check.stdout + check.stderr
    print(phase, "dependency check:", check.returncode, log.strip(), flush=True)
    if check.returncode != int(phase == "before") or (phase == "before" and "eccodeslib" not in log):
        raise RuntimeError("unexpected dependency check")
    subprocess.run([str(py), "-I", str(Path(__file__).resolve()), phase, str(directory)],
                   cwd=root, check=True, timeout=90)


if __name__ == "__main__":
    if len(sys.argv) == 3:
        decode(sys.argv[1], Path(sys.argv[2]))
    else:
        for case in ("before", "after"):
            trial(case, Path(sys.argv[1]).resolve())
