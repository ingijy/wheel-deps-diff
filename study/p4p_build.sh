#!/usr/bin/env bash
# Run inside a disposable manylinux2014_x86_64 container with an empty /out mount.
set -euo pipefail
py=/opt/python/cp39-cp39/bin/python
if [[ ! -x $py ]]; then
  manylinux-interpreters ensure cp39-cp39
fi
"$py" -V
export SETUPTOOLS_DSO_PLAT_NAME=manylinux2014_x86_64
export OPENBLAS_NUM_THREADS=1
export PIP_DISABLE_PIP_VERSION_CHECK=1
cd "$(mktemp -d)"
"$py" -m venv build
build/bin/python -m pip install -q --only-binary=:all: --upgrade pip
build/bin/python -m pip install -q --only-binary=:all: \
  numpy==2.0.1 Cython setuptools wheel setuptools_dso==2.12.4 \
  epicscorelibs==7.0.11.99.0.0 pvxslibs==1.5.4
build/bin/python -m pip freeze --all
echo 'p4p==4.3.1 --hash=sha256:d498e9f5d63de8f0270d66fe9481bc067497dfd8f77b46b1336e3a2f19cba76f' > source.txt
build/bin/python -m pip wheel --no-cache-dir --no-build-isolation --no-deps \
  --no-binary=p4p --require-hashes -r source.txt -w /out
wheel=/out/p4p-4.3.1-cp39-cp39-manylinux2014_x86_64.whl
sha256sum "$wheel"
failed=0
for version in 2.0.2 1.26.4 1.21.6; do
  echo "Testing rebuilt p4p on NumPy $version"
  "$py" -m venv "test-$version"
  exe="test-$version/bin/python"
  if "$exe" -m pip install -q --only-binary=:all: "$wheel" "numpy==$version" &&
     "$exe" -m pip check &&
     "$exe" -I -c 'from p4p import Type,Value; import numpy; v=Value(Type([("n","i")]),{"n":42}); assert v.n==42; print(numpy.__version__,v.n)' &&
     "$exe" -I -m unittest p4p.test.test_type p4p.test.test_value; then
    echo "PASS rebuilt $version"
  else
    echo "FAIL rebuilt $version"
    failed=1
  fi
done
exit "$failed"
