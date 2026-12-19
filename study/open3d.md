# Open3D 0.20.0 and the missing ML extra

On Linux x86-64, adding `[ml]` to `open3d==0.20.0` added **zero packages** to the
frozen tree from `uv lock` and **19** to a host-specific `uv pip compile`.
The base package names agreed. Both commands used uv 0.14.0, CPython 3.11.18
and the same PyPI cutoff on 2026-12-19.

[Resolver log](https://github.com/ingijy/wheel-deps-diff/actions/runs/50497549929/job/155813453576#step:7:1) · [Marker experiment](https://github.com/ingijy/wheel-deps-diff/actions/runs/50497836538/job/155814318291#step:7:1) · [Source of the original report](https://github.com/isl-org/Open3D/issues/7333)

## Check the difference without installing Open3D

Compare the published CPython 3.11 [macOS metadata](https://files.pythonhosted.org/packages/b8/84/e1d93354352c59a3d6699110ce98a6a571489404695677fef04d8ad22b6c/open3d-0.20.0-cp311-cp311-macosx_11_0_arm64.whl.metadata) and
[Linux metadata](https://files.pythonhosted.org/packages/1a/74/5364df64573016c45eb648a432253c2e50fed2c6c64be87dc928a46fc2e0/open3d-0.20.0-cp311-cp311-manylinux_2_35_x86_64.whl.metadata). Search for `Provides-Extra: ml` and
`Requires-Dist: addict`. Only the Linux file of this pair declares them.
The resolver log shows the macOS file selected for the universal lock and
the Linux file for the native compile.

The original 0.19.0 report concerned a Linux/Windows split.
[Open3D changed its ML packaging](https://github.com/isl-org/Open3D/pull/7540).
In 0.20.0 the Linux x86-64 and Windows x64 wheels now agree. Looking only
at that pair would miss the lock problem.

| CPython 3.10–3.14 wheels on PyPI | Files | Declares `ml` | Requires `ipywidgets` |
|---|---:|:---:|:---:|
| Linux x86-64 | 5 | Yes | Yes |
| Windows x64 | 5 | Yes | Yes |
| macOS ARM64 | 5 | No | Yes |
| Linux AArch64 | 5 | No | No |

To check all 20 files with the released tool, run the following in a shell
with uvx. It reads public metadata, verifies one payload per distinct PyPI
digest and leaves the project environment alone.

```sh
uvx --isolated --no-build --with packaging==26.4 --from 'https://github.com/ingijy/wheel-deps-diff/releases/download/v0.1.0/wheel_deps_diff-0.1.0-py3-none-any.whl#sha256=302f5ce774467247d6646df46c713f58367ff382822fc645f2481ed99ee6a68e' wheel-deps-diff --pypi open3d==0.20.0 --extra ml --json
```

Expected exit **1** with three groups of 10, 5 and 5. Exit 2 means the
comparison did not finish. For a new local build, replace
`--pypi open3d==0.20.0` with the directory containing the collected wheels
of one version. A declaration difference calls for inspection. A release
need not be blocked on it.

## Reproduce the lock

In a fresh Linux x86-64 environment with CPython 3.11 and uv 0.14.0,
run `python study/open3d_lock.py`. The [script](open3d_lock.py) resolves
`open3d==0.20.0` and `open3d[ml]==0.20.0` separately with
`requires-python = ">=3.11,<3.12"`, disabled builds, no cache and a
`2026-12-19T00:00:00Z` cutoff. It reads the frozen Linux tree and the
host-specific compile result. Neither resolution installs Open3D.

| Requirement | In native resolution only | In frozen tree only |
|---|---:|---:|
| Base | 0 | 0 |
| Base with `ml` | 19 | 0 |

The lock warns that `ml` is unavailable and records no Open3D optional
dependencies. The following 19 additional package names include transitive
dependencies. The eight new direct names are `addict`, `matplotlib`,
`pandas`, `pillow`, `pyquaternion`, `pyyaml`, `scikit-learn` and `tqdm`.
The extra also tightens the existing NumPy requirement.

```text
addict cloudpickle contourpy cycler fonttools
joblib kiwisolver matplotlib pandas pillow
pyparsing pyquaternion python-dateutil pyyaml scikit-learn
scipy threadpoolctl tqdm tzdata
```

## Test a possible packaging change

[Open3D's setup script](https://github.com/isl-org/Open3D/blob/b6c5e196384ad71e75b6e6f9c5da22d046221f1d/python/setup.py#L97-L105)
only declares the extra when the build bundles Open3D-ML.
The [experiment](open3d_markers.py) gives the resolver a shared set of
declarations for this release. It applies the ML dependencies only when
`ml` is requested on Linux x86-64 or Windows x64. It also limits the
Jupyter requirements to their three observed platforms.

- All 20 wheel targets, each evaluated with and without `ml`, kept their
  original active direct requirements, including specifiers. Copying the
  Linux x86-64 declarations everywhere without platform guards changed 15
  of the 40 cases.
- Supplying the model to uv through temporary dependency metadata restored
  the same Linux package names as native resolution, both for base and ML.
  This changes the availability of the extra in metadata on the other
  platforms. It does not add ML code to their wheels.

To repeat from this branch with CPython 3.11, uv 0.14.0 and packaging 26.4,
use a fresh directory for the generated JSON.

```sh
repo="$PWD"
work=$(mktemp -d)
cd "$work" || exit 1
python "$repo/study/release_checks.py" 'open3d==0.20.0'
python "$repo/study/open3d_lock.py" --model
```

This tests one published matrix. A general fix must account for custom builds
and future platform support. The lock comparison checks package names only.
No wheels were rebuilt, no inference ran, and no runtime failure is claimed.

This study used OpenAI Codex in the wheel-deps-diff repository. Independent
Open3D use of the tool has not been established.
