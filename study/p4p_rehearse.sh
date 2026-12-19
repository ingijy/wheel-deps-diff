#!/usr/bin/env bash
# Linux x86-64 host. Requires Docker, uv/uvx 0.14.0, curl and sha256sum.
# Build the PyPI sdist using a pre-downloaded wheelhouse. Tests run offline.
set -euo pipefail
image=quay.io/pypa/manylinux2014_x86_64@sha256:f3ba30ce0e39cd5ace96fe94e47cb9c4218e99eb1bb51610ae7a13554759d6cd
stage=$(mktemp -d)
cd "$stage"
echo "Working directory: $stage"
mkdir inputs outputs
base=https://files.pythonhosted.org/packages
mac=p4p-4.3.1-cp39-cp39-macosx_11_0_universal2.whl
linux=p4p-4.3.1-cp39-cp39-manylinux2014_x86_64.whl
curl -fsS --retry 2 "$base/72/b0/343756672b4291d7056ace62cb3efd1f1fe7d05503da43ea16137edec006/$mac" -o "$mac"
curl -fsS --retry 2 "$base/75/9d/25655675f2b160b8e434cc58af8ed89d25f8995a1019ddc6464dd409003c/$linux" -o "$linux"
curl -fsS --retry 2 "$base/41/c7/77af80c59866ba64fc4bc66fd746f79ce7eef87cd8e981e6103cbdfeb787/p4p-4.3.1.tar.gz" -o inputs/p4p-4.3.1.tar.gz
sha256sum -c - <<EOF
3a91407667d2803dedf40bd4979608de9777491cc2587d9b520004e46d6a9124  $mac
29c722722a49bde6964fdc592b50b99ddad3e7c4ee76a308f21ac078a3a41ab0  $linux
d498e9f5d63de8f0270d66fe9481bc067497dfd8f77b46b1336e3a2f19cba76f  inputs/p4p-4.3.1.tar.gz
EOF
pair() {
  uvx --isolated --no-build --with packaging==26.4 \
    --from 'https://github.com/ingijy/wheel-deps-diff/releases/download/v0.1.0/wheel_deps_diff-0.1.0-py3-none-any.whl#sha256=302f5ce774467247d6646df46c713f58367ff382822fc645f2481ed99ee6a68e' \
    wheel-deps-diff "$mac" "$1" --target linux-x64@3.9.25
}
rc=0
pair "$linux" || rc=$?
echo "Published cp39 pair exit $rc"
test "$rc" = 1
docker run --rm -v "$stage/inputs:/inputs" "$image" \
  /opt/python/cp39-cp39/bin/python -m pip download --only-binary=:all: -q -d /inputs \
  numpy==2.0.1 Cython==3.3.2 setuptools==79.0.1 wheel==0.48.0 \
  setuptools_dso==2.12.4 epicscorelibs==7.0.11.99.0.0 pvxslibs==1.5.4 \
  nose2 ply cothread setuptools_scm
docker run --rm --network none -i -v "$stage/inputs:/inputs:ro" \
  -v "$stage/outputs:/outputs" "$image" bash -seu <<'BUILD'
cd "$(mktemp -d)"
/opt/python/cp39-cp39/bin/python -m venv test
export SETUPTOOLS_DSO_PLAT_NAME=manylinux2014_x86_64
export PIP_DISABLE_PIP_VERSION_CHECK=1
export OPENBLAS_NUM_THREADS=1
test/bin/python -m pip wheel --no-index -f /inputs --no-deps -w /outputs /inputs/p4p-4.3.1.tar.gz
test/bin/python -m pip install --no-index -f /inputs -f /outputs nose2 cothread /outputs/p4p*.whl
test/bin/python -m pip check
test/bin/python -m pip freeze --all
timeout 240 test/bin/python -m nose2 p4p
BUILD
pair "outputs/$linux"
echo "Rebuilt cp39 pair exit 0"
