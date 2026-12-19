# p4p 4.3.1 on CPython 3.9, Linux x86-64

A frozen uv install selected NumPy 2.0.2 for a wheel requiring NumPy below 2. Import failed. Rebuilding the published source on manylinux2014 x86-64 with NumPy 2.0.1 made the Linux and macOS cp39 declarations agree. The rebuilt wheel passed 34 type and value tests on each of NumPy 1.21.6, 1.26.4 and 2.0.2. A separate offline build ran the packaged suite on NumPy 2.0.1 with 162 passes, one skip and no failures.

[Consumer reproduction](https://github.com/ingijy/wheel-deps-diff/actions/runs/50507636196/job/155844626625) · [Rebuild and three runtimes](https://github.com/ingijy/wheel-deps-diff/actions/runs/50507916823/job/155845498221) · [Two full wheels and packaged suite](https://github.com/ingijy/wheel-deps-diff/actions/runs/50508224370/job/155846463664) · [Source distribution](https://pypi.org/project/p4p/4.3.1/#files)

## One line to try while shipping cp39

The [Linux cp39 row](https://github.com/epics-base/p4p/blob/325bde4d39dbdb20799861643c27075ed915d48c/.github/workflows/build.yml#L28-L30) kept the old NumPy pin when the [build moved from manylinux2010 to manylinux2014](https://github.com/epics-base/p4p/commit/1c8a635fe8369c850361b1a32a400b8998d5e5ac). The [macOS cp39 row](https://github.com/epics-base/p4p/blob/325bde4d39dbdb20799861643c27075ed915d48c/.github/workflows/build.yml#L204-L208) uses 2.0.1. The [packaging code](https://github.com/epics-base/p4p/blob/325bde4d39dbdb20799861643c27075ed915d48c/setup.py#L105-L110) derives runtime constraints from the build version of NumPy.

```diff
         - ml: manylinux2014_x86_64
           py: cp39-cp39
-          numpy: numpy==1.21.6 # Highest supported on this piparch
+          numpy: numpy==2.0.1
```

### Optional check on two local files

In a directory containing the two CPython 3.9 wheels from the same release, run the following with uv and Python 3.10+ on the **checking** machine. Use a separate shell without publishing credentials. The tool fetches its own pinned release and packaging dependency. It reads the wheels locally without installing or uploading either one.

```sh
uvx --isolated --no-build --with packaging==26.4 \
  --from 'https://github.com/ingijy/wheel-deps-diff/releases/download/v0.1.0/wheel_deps_diff-0.1.0-py3-none-any.whl#sha256=302f5ce774467247d6646df46c713f58367ff382822fc645f2481ed99ee6a68e' \
  wheel-deps-diff p4p-*-cp39-cp39-macosx_11_0_universal2.whl \
  p4p-*-cp39-cp39-manylinux2014_x86_64.whl --target linux-x64@3.9.25
```

The two published wheels gave exit 1. Replacing only the Linux wheel with the local build gave exit 0. Exit 2 means the check did not complete. Keep this advisory and scoped to the two files. The three cp38 wheels have other bounds. A whole-release comparison would still flag differences. There is no need to change a release job or give this tool credentials.

## Reproduce the user-visible failure

In an empty working directory on Linux x86-64 with uv 0.14.0 and CPython 3.9.25, run each command, including the import after the expected check failure.

```sh
cat > pyproject.toml <<'TOML'
[project]
name = "consumer"
version = "1"
requires-python = ">=3.9,<3.10"
dependencies = ["p4p==4.3.1"]
TOML
uv lock -v --python 3.9 --no-build --exclude-newer 2026-12-19T00:00:00Z
uv sync --python 3.9 --frozen --no-build --no-install-project
uv pip check --python .venv/bin/python
.venv/bin/python -I -c 'from p4p import Type, Value'
```

The resolver read the cp39 macOS universal2 metadata (`numpy>=1.15`, `numpy<3`). The installed Linux wheel metadata requires `numpy>=1.21.6` and `numpy<2`. The lock stayed unchanged during sync.

```text
The package `p4p` requires `numpy<2`, but `2.0.2` is installed
ValueError: numpy.dtype size changed, may indicate binary incompatibility. Expected 96 from C header, got 88 from PyObject
```

| CPython | Resolution | Installed NumPy | Dependency check and Type/Value round trip |
| --- | --- | --- | --- |
| 3.9.25 | Native uv pip install | 1.26.4 | Pass |
| 3.9.25 | Frozen, >=3.9 and <3.10 | 2.0.2 | Fail |
| 3.9.25 | Frozen, >=3.9 | 2.0.2 | Fail |
| 3.9.25 | Frozen, >=3.9 with conditional cap | 1.26.4 | Pass |
| 3.12.16 | Native and frozen, >=3.9 | 2.5.5 | Pass |
| 3.12.16 | Frozen, >=3.9 with conditional cap | 1.26.4 | Pass |

The conditional consumer requirement was `numpy<2; python_version == '3.9' and sys_platform == 'linux' and platform_machine == 'x86_64'`. Even though the condition targets 3.9, this resolution also chose 1.26.4 on 3.12. Check the resulting lock before using it. The broad lock used cp310 macOS metadata. Both macOS sidecars had the same digest.

## Checks and limits

- [Consumer probe](consumer_probe.py) installs public binary wheels in clean environments. The direct and frozen cp39 environments contained the same versions of all seven other distributions. The installed Linux p4p METADATA matched its PyPI SHA-256, `0d6241e43e705d651b1e6d3d22e8d1614cb834c0d80357221b4353cba32c6e93`.
- [Rebuild](p4p_build.sh) used the unmodified 4.3.1 sdist with SHA-256 `d498e9f5d63de8f0270d66fe9481bc067497dfd8f77b46b1336e3a2f19cba76f`. The source was built once in a disposable manylinux2014 x86-64 container using CPython 3.9.25, Cython 3.3.2 and NumPy 2.0.1. Each fresh runtime passed pip check, a value round trip and the two test modules. The three runs exercised the same 34 tests.
- [Metadata comparison](p4p_pair.py) verified the two published sidecars by digest, then substituted the local Linux wheel. Its METADATA digest matched the macOS sidecar exactly, `516f9c2fc773c18f8c54ccba4090d574a14ef9bd9ac0800fba6fa99947dbf62f`.
- [Rehearsal with both complete wheels](p4p_rehearse.sh) verified the SHA-256 of each published artifact. It used an isolated build of the same source in a container with external networking disabled, then ran `python -m nose2 p4p` with NumPy 2.0.1 and cothread 2.20.1. The suite reported `Ran 163 tests` and `OK (skipped=1)`. The log includes EPICS messages about no search destinations. This run did not check connectivity to external devices. On a disposable Linux x86-64 Docker host with uv 0.14.0, run `bash study/p4p_rehearse.sh` from the repository root. Downloads occur before the offline step. The script prints its temporary working directory and leaves the files there for inspection.
- The experiments exercise Linux x86-64. macOS served as the metadata reference only. No result for another architecture, all NumPy versions, a PyPI release of the rebuilt wheel or a production EPICS deployment is implied. No build artifacts were published.

[Follow-up sample and methods](followup.md) · Project-side reproduction with OpenAI Codex assistance. Independent adoption remains unverified.
