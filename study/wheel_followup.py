"""Check pinned public releases, with no installation of target wheels."""

import subprocess
import sys
from pathlib import Path

from release_checks import trial

# First 11 revisit examples discussed in 2024 at
# https://discuss.python.org/t/enforcing-consistent-metadata-for-packages/50008/6
# The rest sample native packages built for multiple targets or interpreters.
PINS = (
    "apache-beam==2.78.0",
    "lmdb==3.0.0",
    "embreex==4.4.0.post1",
    "nagisa==0.3.2",
    "nmslib==2.1.2",
    "pyodps==0.13.3.1",
    "nlopt==2.11.0",
    "xdis==6.3.1",
    "spark-parser==1.9.0",
    "uncompyle6==3.9.3",
    "vowpalwabbit==9.11.9",
    "xgboost==3.4.1",
    "tesserocr==2.13.0",
    "faiss-cpu==1.16.1",
    "wxpython==4.4.0",
    "epicscorelibs==7.0.11.99.0.0",
    "p4p==4.3.1",
    "openvino==2026.5.1",
    "hdbscan==0.8.44",
    "pymupdf==2.3",
    "pyqt6==6.12.1",
    "pyside6-essentials==6.12.1",
    "pyopencl==2026.1.5",
    "confluent-kafka==2.16.2",
    "jaxlib==0.12.1",
    "onnx==1.24.0",
    "pyscipopt==6.3.0",
    "ortools==9.15.6755",
    "vtk==9.7.2",
    "pyarrow==26.0.1",
)


if __name__ == "__main__":
    print(sys.version, subprocess.check_output(["uv", "--version"], text=True).strip())
    reports = Path("release-reports")
    reports.mkdir(exist_ok=True)
    errors = []
    for pin in sys.argv[1:] or PINS:
        if pin not in PINS:
            raise SystemExit("Choose a pin from PINS")
        # Do not reuse the output of an earlier run after a failed comparison.
        target = reports / (pin + ".json")
        if target.exists():
            raise SystemExit(f"Output already exists: {target}. Use a new working directory.")
        try:
            trial(pin, [], reports)
        except (ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
            print("incomplete", pin, repr(exc))
            errors.append(pin)
    if errors:
        raise SystemExit(f"Review incomplete cases: {errors}")
