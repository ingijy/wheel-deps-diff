"""Smoke-test the Pillow release whose PyPI metadata is checked separately."""
from __future__ import annotations

import io
import json
import platform
import sys
from importlib.metadata import version

from PIL import Image


def main() -> int:
    source = Image.new("RGB", (3, 2), (17, 83, 149))
    buffer = io.BytesIO()
    source.save(buffer, format="PNG")
    buffer.seek(0)
    with Image.open(buffer) as decoded:
        decoded.load()
        if decoded.size != (3, 2):
            raise AssertionError("decoded image dimensions changed")
        if decoded.getpixel((1, 1)) != (17, 83, 149):
            raise AssertionError("decoded pixel value changed")
        output = io.BytesIO()
        decoded.save(output, format="PNG")

    result = {
        "distribution": "Pillow",
        "version": version("Pillow"),
        "python": sys.version.split()[0],
        "system": platform.system(),
        "machine": platform.machine(),
        "round_trip": "passed",
        "bytes_written": len(output.getvalue()),
    }
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
