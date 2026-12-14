#!/usr/bin/env bash
# Invoke from a clean checkout with CPython 3.12 and the documented build tools.
set -euo pipefail
test ! -d dist || { echo "Use a clean checkout without dist/"; exit 1; }
export SOURCE_DATE_EPOCH=1797206400
python -m pip wheel . --no-build-isolation --no-index --no-deps -w dist
(
  cd dist
  sha256sum *.whl > SHA256SUMS
  cat SHA256SUMS
)
