"""Run from the eccodes-python root with setuptools and wheel. No native build."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

for flag in ("0", "1"):
    with tempfile.TemporaryDirectory() as out:
        cmd = [sys.executable, "setup.py", "-q", "--binary-wheel", "dist_info", "--output-dir", out]
        subprocess.run(cmd, check=True, env=dict(os.environ, DEPEND_ON_ECCODESLIB=flag))
        [meta] = Path(out).glob("*.dist-info/METADATA")
        rows = meta.read_text(encoding="utf-8").splitlines()
        deps = [r for r in rows if r.startswith("Requires-Dist: eccodeslib")]
        print(flag, deps)
        expected = ['Requires-Dist: eccodeslib; platform_system != "Windows"'] if flag == "1" else []
        if deps != expected:
            raise SystemExit(f"Unexpected eccodeslib header for flag={flag}")
