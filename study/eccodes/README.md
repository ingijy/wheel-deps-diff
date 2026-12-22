# ecCodes 2.50.1 and universal locks

The [one-line Windows build change](windows.patch) restored a missing
Linux dependency in our rebuilt wheel pair. Windows still used its
bundled DLL. A second, independent failure exposed a limit of the check.
Even a correct dependency declaration can resolve to a runtime release
without a wheel for the intended host.

This is an independent experiment for [ecCodes Python issue 150](https://github.com/ecmwf/eccodes-python/issues/150).
[An earlier commenter](https://github.com/ecmwf/eccodes-python/issues/150#issuecomment-7566752209)
already proposed sharing the conditional dependency. This study adds native
builds, a failing regression test and installations from frozen locks.
It makes no change to upstream or to packages on PyPI. The study scripts
and report were prepared with OpenAI Codex.

## Quick check from an ecCodes checkout

In a clean [eccodes-python checkout](https://github.com/ecmwf/eccodes-python/tree/21b62fdf31568a75cbae875e47314868e91ab8c0),
run the [standalone Python snippet](headers.py) from the directory containing
`setup.py`. It uses the project's build tools and temporary directories.
No compiler, prebuilt DLL, uv or Wheel Deps Diff installation is required.
The [workflow](../../.github/workflows/eccodes.yml) runs this check before
installing the checker, using CPython 3.12, setuptools 84.2.1 and wheel 0.48.0.

```text
0 []
1 ['Requires-Dist: eccodeslib; platform_system != "Windows"']
```

Both calls use `--binary-wheel dist_info`. Only `DEPEND_ON_ECCODESLIB`
changes. This isolates the header. The native tests below check that the
resulting Windows wheel still loads its bundled DLL.

## Published 2.51.0 wheels

With Wheel Deps Diff v0.1.0, packaging 26.4 and uv 0.13.13 installed,
run the first command for metadata alone. The second also installs
public wheels in a disposable environment on a clean Linux or Windows
x64 host with CPython 3.12 and no system ecCodes library.

```sh
wheel-deps-diff --pypi eccodes==2.51.0
python -I -u study/eccodes/published.py
```

On 2026-12-22 the first comparison returned 1. The six Windows wheels
omitted `eccodeslib`. The generic wheel required it outside Windows.
The [probe](published.py) used a consumer requiring Python >=3.11 and
a PyPI cutoff of 2026-12-21 00:00 UTC. Both hosts independently locked
from the Windows cp311 metadata, with no edge to `eccodeslib`. Both
lock files had SHA-256
`1913349cf4821e112c67d7d9ee97d83dcb3e13fb5b40c1cf496c7dfbed962f0d`.
The installed metadata matched the corresponding PyPI sidecar on each host.

| Frozen install | Dependency check | Import |
|---|---|---|
| [Ubuntu, Python 3.12.16](https://github.com/ingijy/wheel-deps-diff/actions/runs/50943833398/job/157266288212) | Missing `eccodeslib` | Cannot find the ecCodes library |
| [Windows, Python 3.12.10](https://github.com/ingijy/wheel-deps-diff/actions/runs/50943833398/job/157266287802) | Passed | API 2.51.0 |

After the Linux failure, adding `eccodeslib==2.50.2.38` to the temporary
environment also installed `eckitlib==2.5.1.38`. The dependency check
and import then passed, reporting API 2.50.2. A green probe includes
this recovery check. It does not establish a working original Linux
lock or full compatibility. macOS was a marker scenario only.

## 2.51.0 source check on 2026-12-18

The [release proposal](https://github.com/ecmwf/eccodes-python/pull/187)
at [4bf6491](https://github.com/ecmwf/eccodes-python/tree/4bf64911214e2664903c7b9aa96dcb47173c4a7e)
still enables the dependency in the [generic job](https://github.com/ecmwf/eccodes-python/blob/4bf64911214e2664903c7b9aa96dcb47173c4a7e/.github/workflows/cd.yml)
and leaves the flag unset in the [Windows command](https://github.com/ecmwf/eccodes-python/blob/4bf64911214e2664903c7b9aa96dcb47173c4a7e/scripts/wheel-windows.sh#L16).
With the tools from the [metadata experiment](#earlier-metadata-only-experiment)
installed, use a fresh checkout in a separate directory.

```sh
git clone https://github.com/ecmwf/eccodes-python.git ../eccodes-251
git -C ../eccodes-251 checkout --detach 4bf64911214e2664903c7b9aa96dcb47173c4a7e
python -I study/eccodes/check.py ../eccodes-251 --binding-version 2.51.0
```

The generated pair returned `different` before the one-line change and
`match` after it. The corrected Windows metadata activates `eccodeslib`
on Linux and macOS only among the three profiles checked. This tests the
build settings with `dist_info`. Published 2.51.0 wheels, native builds
and installs require separate verification. The optional `--lock` run
remains restricted to the 2.50.1 historical cutoff.

## What ran on 2026-12-14

[Build logs](https://github.com/ingijy/wheel-deps-diff/actions/runs/49300637742)
· [Controlled installs](https://github.com/ingijy/wheel-deps-diff/actions/runs/49302877355)
· [Selected output and SHA-256 values](evidence.txt)

uv 0.13.13 generated each lock once on Ubuntu. Both hosts used the
same file, verified by SHA-256. This table uses a common PyPI cutoff of
2026-12-12 00:00 UTC. The locally rebuilt ecCodes wheels have no upload
date and are exempt. The consumer requests only `eccodes==2.50.1`.
There are no dependency metadata overrides.

| Input to uv | Metadata selected | Linux x86-64, CPython 3.12.16 | Windows x64, CPython 3.12.10 |
|---|---|---|---|
| PyPI release | CPython 3.11 Windows | Missing eccodeslib, import fails | Bundled DLL, API 2.50.1 |
| Generic + original Windows build | CPython 3.12 Windows | Missing eccodeslib, import fails | Bundled DLL, API 2.50.1 |
| Same generic + patched Windows build | CPython 3.12 Windows | eccodeslib 2.50.0.34, API 2.50.0 | Bundled DLL, API 2.50.1 |

- On Linux the first two syncs completed. Both failed `uv pip check`
  and raised `RuntimeError: Cannot find the ecCodes library`. The patch
  changed the direct lock edge from absent to `sys_platform != 'win32'`.
  The process loaded `eccodeslib/lib64/libeccodes.so` inside the new environment.
- All three Windows environments lacked a separate `eccodeslib` install.
  The two rebuilt wheels had identical hashes for each of six bundled DLLs.
  The recompiled Python extension, METADATA and RECORD differed. Each
  successful import decoded a 179-byte GRIB2 message made from a sample.
- Wheel Deps Diff v0.1.0 returned 1 before the patch and 0 after. The
  [standalone test](wheel_marker.py) failed on the original Windows wheel
  and passed after the change. Upstream pytest on the corrected pair had
  [183 passes on Linux](https://github.com/ingijy/wheel-deps-diff/actions/runs/49302877355/job/151699808003)
  and [104 passes, 7 skips on Windows](https://github.com/ingijy/wheel-deps-diff/actions/runs/49302877355/job/151699809226).
  The suites reported 118 and 53 warnings respectively, including NumPy
  deprecations. Neither the full tox matrix nor a macOS install was run.

## A second failure with matching declarations

The [first Linux run](https://github.com/ingijy/wheel-deps-diff/actions/runs/49302375963/job/151697966466)
did **not** limit PyPI upload dates for the rebuilt pairs. Its patched
lock included `eccodeslib 2.50.2.36` and `eckitlib 2.5.1.36`. Each had
ten macOS wheels and no source distribution in that lock. The patched
Linux sync therefore stopped before import. The [inventory](evidence.txt)
describes that snapshot only. A later index can contain more files.

We then [ran the patched pair without a date cutoff](https://github.com/ingijy/wheel-deps-diff/actions/runs/49303585229)
and added an [explicit Linux requirement](https://docs.astral.sh/uv/concepts/projects/config/#required-environments)
to the **consumer**.

```toml
[tool.uv]
required-environments = [
  "sys_platform == 'linux' and platform_machine == 'x86_64' and python_version == '3.12'",
]
```

uv chose `eccodeslib 2.50.2.35` for Linux and kept 2.50.2.36 under a
different marker for other non-Windows hosts. The [first test](https://github.com/ingijy/wheel-deps-diff/actions/runs/49303301005/job/151701057825)
incorrectly required exactly one record. The revised test checks how many
requirements apply **on each host**. The lock digest stayed the same.
[Linux](https://github.com/ingijy/wheel-deps-diff/actions/runs/49303585229/job/151702410429)
loaded API 2.50.2 and [Windows](https://github.com/ingijy/wheel-deps-diff/actions/runs/49303585229/job/151702410472)
loaded API 2.50.1. Both passed the dependency check and GRIB2 round trip.
The full pytest counts above apply to the fixed-cutoff pair.

The Windows change addresses the missing declaration. The consumer
setting tests a separate concern, runtime wheel availability. A green
comparison alone cannot establish that a particular platform can install.

## What changes in the build

Both build jobs check out [ecmwf/eccodes-python at 21b62fd](https://github.com/ecmwf/eccodes-python/tree/21b62fdf31568a75cbae875e47314868e91ab8c0).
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

## Reproduce the native comparison

Use the [build workflow](../../.github/workflows/eccodes-build.yml) on
a disposable runner. Its upstream scripts clear build directories, install
native tools and fetch source code. The workflow skips the environment
dump in `scripts/common.sh` and uses 64-bit CPython 3.12 throughout. It builds
the generic wheel on Ubuntu from a separate checkout. On Windows it compiles
the native libraries once, runs `scripts/wheel-windows.sh`, applies
[the patch](windows.patch), clears generated package metadata and runs the
script again. Each invocation rebuilds the extension. Only the packaging
command differs between the two Windows cases.

After a successful build on main, the
[install workflow](../../.github/workflows/eccodes-install.yml) runs on fresh
machines without the compiler checkout. To repeat just the installation
within the artifact retention window, run that workflow manually. It uses
the latest successful main build. The same applies to pushes changing
only the install workflow or its scripts. Rerun the build if the
artifacts have expired. Wheel artifacts expire after one day.
Build logs and lock files are retained for 30 days. The workflows do not
publish to a package index.

1. [Create the locks](native_lock.py) on Ubuntu. For each rebuilt pair the
   script makes a local Simple index containing the wheels themselves and
   their SHA-256 links. Only `eccodes` uses this index. Dependencies come
   from PyPI. The before and after consumers use exactly the same generic wheel.
   Wheel Deps Diff v0.1.0 checks the actual archives. A separate consumer
   uses PyPI directly with the [release survey](../README.md#published-release-results)
   cutoff of 2026-12-12 00:00 UTC and [recorded digests](../pairs.json).
   The additional platform test uses the patched pair and a live index.
   No case supplies dependency overrides or a manually added runtime.
2. [Install each lock](native_install.py) on both platforms with
   `uv sync --frozen --no-cache --no-build` in separate environments. Check
   the lock hash, installed metadata, `uv pip check`, import and library
   location. The Windows process checks the loaded DLL through the OS.
   The Linux process checks the loaded shared object in `/proc/self/maps`.
   Successful imports must encode and decode a GRIB2 sample.
3. Only after those checks, install pytest and run the upstream tests on the
   corrected case. The [standalone regression test](wheel_marker.py) also
   runs against both installed Windows builds. In a Windows wheel test job
   with pytest and packaging installed, run the following from this repository.

```sh
python -I -m pytest -q study/eccodes/wheel_marker.py
```

The test checks the installed Windows wheel for a bundled DLL and a
single conditional dependency. It evaluates Linux, macOS and Windows
markers without requiring the checker, a Linux host or a resolver.
It does not test macOS installation.

## Quick PyPI control on Linux

Use an isolated Linux x86-64 host without system ecCodes, CPython 3.12 and
uv 0.13.13. The following uses the public release, independently of the
Windows rebuild. Run the last two checks individually to see both errors.

```sh
mkdir eccodes-control && cd eccodes-control
cat > pyproject.toml <<'TOML'
[project]
name = "consumer"
version = "1"
requires-python = ">=3.11"
dependencies = ["eccodes==2.50.1"]
TOML
uv lock --python 3.12 --no-config --no-build --no-cache -v \
  --default-index https://pypi.org/simple --exclude-newer 2026-12-12T00:00:00Z
uv sync --python 3.12 --frozen --no-cache --no-build
uv pip check --python .venv/bin/python
.venv/bin/python -I -c "import eccodes"
```

## Earlier metadata-only experiment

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
macOS and Windows profiles.
