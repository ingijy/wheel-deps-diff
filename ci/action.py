"""Keep the checker and its dependency separate from the consuming project."""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run():
    workspace = Path(os.environ["GITHUB_WORKSPACE"]).resolve()
    directory = (workspace / os.environ["WHEEL_DIRECTORY"]).resolve()
    if not directory.is_relative_to(workspace) or not directory.is_dir():
        print("Expected a directory under the workspace.")
        return 2
    with tempfile.TemporaryDirectory() as temp:
        subprocess.run([
            sys.executable, "-I", "-m", "pip", "--isolated", "install",
            "--disable-pip-version-check", "--only-binary=:all:", "--no-deps",
            "--require-hashes", "-r", str(ROOT / "ci/requirements.txt"), "--target", temp,
        ], check=True, cwd=ROOT)
        sys.path[:0] = [str(ROOT), temp]
        from wheel_deps_diff.cli import describe, main

        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = main(["--json", "--", str(directory)])
        data = json.loads(output.getvalue())
        if code == 2:
            print("Cannot compare wheels:", data["error"])
        else:
            print(describe(data))
        return code


if __name__ == "__main__":
    result = 2
    try:
        result = run()
    finally:
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as fh:
            print("status=" + ("match", "different", "error")[result], file=fh)
    sys.exit(result)
