# A scoped Windows build change for ecCodes

**Proposal only.** This is a packaging experiment against
[ecmwf/eccodes-python at 21b62fd](https://github.com/ecmwf/eccodes-python/tree/21b62fdf31568a75cbae875e47314868e91ab8c0).
See [issue 150](https://github.com/ecmwf/eccodes-python/issues/150),
[issue 162](https://github.com/ecmwf/eccodes-python/issues/162) and the
[published wheel comparison](../README.md#published-release-results).

The [generic release job](https://github.com/ecmwf/eccodes-python/blob/21b62fdf31568a75cbae875e47314868e91ab8c0/.github/workflows/cd.yml)
sets `DEPEND_ON_ECCODESLIB=1`. The
[Windows build](https://github.com/ecmwf/eccodes-python/blob/21b62fdf31568a75cbae875e47314868e91ab8c0/scripts/wheel-windows.sh)
passes `--binary-wheel` instead. In
[setup.py](https://github.com/ecmwf/eccodes-python/blob/21b62fdf31568a75cbae875e47314868e91ab8c0/setup.py),
these switches control different things. The command-line flag bundles
the native library. The environment variable adds a dependency with
a non-Windows marker.

The [one-line patch](windows.patch) sets the variable only for the
Windows wheel command. This preserves DLL bundling and leaves the source
build default alone. The existing marker still excludes Windows from
installing `eccodeslib`. The distinction matters when a universal resolver
reads the Windows metadata to generate a lock for other platforms.

## Reproduce

Use a fresh CPython 3.12 environment and the two checkouts below.
The test runs the pinned upstream setup script to generate metadata.
It verifies the script digest before running it. It applies the patch
only to a temporary copy of the wheel script.

```sh
git clone https://github.com/ingijy/wheel-deps-diff.git
cd wheel-deps-diff
git clone https://github.com/ecmwf/eccodes-python.git ../eccodes-python
git -C ../eccodes-python checkout --detach 21b62fdf31568a75cbae875e47314868e91ab8c0
python -m pip install packaging==26.4 setuptools==84.2.1 wheel==0.48.0 uv==0.13.13
python -m pip install https://github.com/ingijy/wheel-deps-diff/releases/download/v0.1.0/wheel_deps_diff-0.1.0-py3-none-any.whl
python -I study/eccodes/check.py ../eccodes-python --lock
```

Omit `--lock` for offline testing after setup. The test runs `dist_info`
on the generic and Windows build settings, labels the resulting metadata
with representative wheel filenames and checks them with the installed
release. It checks the Windows command before and after applying the
patch, then reproduces the two settings without running the shell script.

The Windows packaging branch enumerates the `eccodes/` directory looking
for DLLs. The temporary fixture supplies that directory empty. The first
Windows attempt omitted the directory and failed before generating the
headers. This exercise checks dependency selection only.

With `--lock`, it supplies the generated Windows requirements to uv via
`[[tool.uv.dependency-metadata]]` for a controlled comparison. The
[unmodified PyPI lock](../README.md#published-release-results) is a
separate test. The script checks the resulting lock marker on Linux,
macOS and Windows profiles. The proposed change still needs a native Windows wheel
build, a DLL import test and a lock against actual rebuilt artifacts.
Nothing here changes an existing release or an upstream repository.
