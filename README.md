# wheel-deps-diff

[![Check](https://github.com/ingijy/wheel-deps-diff/actions/workflows/check.yml/badge.svg)](https://github.com/ingijy/wheel-deps-diff/actions/workflows/check.yml)
[中文说明](docs/zh.md) · [Reproduce the lock failure](study/README.md) · [Contributing](CONTRIBUTING.md) · [Maintenance log](MAINTENANCE.md)

**Would a universal lock miss a dependency if it read a different wheel?**
Compare the wheels from one Python release before uploading them. Works
offline on local files. Requires Python 3.10+ and `packaging>=26.4`.

A Windows wheel omits a Linux-only runtime. A Linux wheel declares it.
Both can install correctly in isolation. A universal resolver can read
the first wheel to lock dependencies, then install the second wheel
without its runtime. [uv documents this assumption](https://docs.astral.sh/uv/reference/internals/resolver/#metadata-consistency).

| Same two wheel targets, same package version | Lock includes runtime on Linux | `uv pip check` | Checker |
|---|---|---|---|
| [One wheel declares the runtime](examples/before) | No | Fails | Exit 1 |
| [Both declare it with the Linux marker](examples/after) | Yes | Passes | Exit 0 |

This example uses generated packages, a consumer supporting Python
`>=3.11` and uv 0.13.13 on Linux x86-64. If a clean install passes for
you, [try the same wheels with a different consumer Python range](study/README.md#why-two-maintainers-can-get-different-results).
In a [three-release study](study/README.md#published-release-results),
6 of 7 ecCodes 2.50.1 wheels omitted the conditional dependency on
`eccodeslib`. A fresh uv lock picked one of the six. We reproduced the
Linux import failure and [tested a one-line change with real Windows and
Linux installs](study/eccodes/README.md). The study also covers a
sherpa-onnx release before and after an upstream fix.

## Try it

[Try the one-command ecCodes check](study/eccodes/preflight.md) with
`uvx`, or [compare your Windows build before upload](study/eccodes/preflight.md#check-your-own-build).
The guide follows a mismatch through a fresh lock to two weather data readers.

Install the [GitHub release](https://github.com/ingijy/wheel-deps-diff/releases/tag/v0.1.0) in a virtual environment.

```sh
python -m pip install https://github.com/ingijy/wheel-deps-diff/releases/download/v0.1.0/wheel_deps_diff-0.1.0-py3-none-any.whl
wheel-deps-diff dist/
```

Trying this on a release you maintain? Start with a local comparison
before making it a required check. [Share a trial result](https://github.com/ingijy/wheel-deps-diff/issues/new?template=trial.yml).
Which line changed your release decision, confused you or made you
decide against using it? Keep private names, logs and wheels local.

To try the included examples from a source checkout, run each command separately.

```sh
python -m pip install .
wheel-deps-diff examples/before  # expected exit 1
wheel-deps-diff examples/after   # expected exit 0
```

The first report groups the Windows and Linux builds separately.
It evaluates both declarations on the **same** target at a time.

```text
  linux-x64@3.12.0
    G1  -
    G2  runtime-demo==1.0
  macos-arm64@3.12.0  no difference
  windows-x64@3.12.0  no difference
```

Here `-` means no active requirement outside the intersection. On Linux,
reading G1 in place of G2 loses the runtime. Declare
`runtime-demo==1.0; sys_platform == "linux"` in **both** builds.
The marker keeps Windows installs free of that dependency. Check whether
your particular platform difference can be expressed with markers before
changing a real package.

**Why exit 1 when every target says “no difference”?** Try
`wheel-deps-diff examples/marker-order`. The two wheels reverse the
order of two conditions joined by `and`. Both activate the same runtime
on Linux. Exit 1 records the difference in the declarations. In another
release a requirement for Python 3.14 could also look identical across
the default 3.12 samples. Try `--target linux-x64@3.14.1` or the relevant
`--extra` before deciding whether to block a release. The development
version adds a reminder in this situation. v0.1.0 has the same exit codes.

**Check the Python range first.** If every wheel requires Python 3.13+
and only one declares a runtime for 3.13+, v0.1.0 shows “no difference”
on all three default targets. Run `wheel-deps-diff dist/ --target linux-x64@3.13.0`
to see the missing runtime. The development version flags targets excluded
by every group's `Requires-Python`, even when declarations match.

## Check a public release

You can also inspect a public project without downloading its full wheels.

```sh
wheel-deps-diff --pypi eccodes==2.50.1
wheel-deps-diff --pypi sherpa-onnx==2.0.4 --json
```

Only `--pypi` sends the supplied **public** project name to PyPI. The
client reads the [Simple JSON index](https://packaging.python.org/en/latest/specifications/simple-repository-api/),
selects the pinned version including any yanked wheels and checks one
sidecar per distinct published metadata SHA-256. Files that advertise
the same digest share that verified payload. This trusts the index.
Missing digests, mismatched bytes or incomplete downloads fail the check.
Limits are 32 MiB for the project index and 2–128 wheels per release.
Use local mode for private builds.

## Add to release CI

Collect all wheel jobs for **one release** in an empty, flat directory.
With Python 3.10+ and pip on a Linux runner, insert this step between
artifact collection and upload.

```yaml
- uses: ingijy/wheel-deps-diff@v0.1.0
  id: wdd
  continue-on-error: true
  with:
    directory: dist
```

The action installs a hash-pinned copy of `packaging` in a temporary
directory. The trial above lets later steps run even if the comparison
fails. Inspect `steps.wdd.outputs.status` and `steps.wdd.outcome`.
Expect `match` with success, `different` with failure for a difference to
review, and `error` with failure for an incomplete check. Treat a missing
status as incomplete too. Remove `continue-on-error` to require agreement.
For custom markers or JSON, use the CLI.

```sh
wheel-deps-diff dist/
wheel-deps-diff dist/ --target linux-arm64@3.12.8 --target windows-x64@3.12.8 --json
```

| Exit | Meaning |
|---|---|
| 0 | All supplied wheels agree on the compared declarations. |
| 1 | At least two groups differ. Inspect the files and marker scenarios. |
| 2 | Comparison incomplete. Check input, version, extras and target syntax. |

A directory selects `.whl` and `.whl.metadata` files directly inside it.
You can also pass explicit files. Supply at least two different wheel
filenames. A wheel and its own sidecar count as a duplicate. Mixed releases
and unsupported direct URL requirements stop the check. The program reads
at most 4 MiB of metadata per file plus one byte for the limit check.
It never installs or imports the packages being compared.

Use `--json` for every filename, the SHA-256 of each METADATA payload,
common requirements, group differences and projections. JSON schema 1
uses local group numbers, ordered by decreasing group size then filename.
No group is assumed correct. Review output before sharing private names.

## What counts as a difference?

- Compare `Requires-Dist`, `Requires-Python` and `Provides-Extra` after
  parsing. Normalize distribution and extra names, de-duplicate requirements,
  ignore header order, and use `packaging` for marker and specifier rendering.
  Logically equivalent expressions can still be spelled differently.
- By default, sample CPython 3.12.0 on Linux x64, Windows x64 and macOS
  arm64. Repeated `--target PROFILE@3.X.Y` replaces the defaults. Profiles
  are `linux-x64`, `linux-arm64`, `windows-x64`, `macos-arm64`.
  [All marker values](wheel_deps_diff/compare.py) are fixed for repeatability.
- Repeated `--extra NAME` adds the union of base and individually selected
  extra dependencies. Missing extra declarations are flagged. A requested
  extra missing from every input is an error. Python exclusions are
  displayed alongside the hypothetical requirement differences.
- The exit code measures declaration agreement even when **none** of the
  chosen environments activates a difference. Marker samples do not
  model wheel compatibility, resolver selection, conflicting constraints,
  binary imports, source distributions or transitive dependencies.

A difference signals a potential universal-lock problem. Python packaging
[allows some metadata variation](https://packaging.python.org/en/latest/specifications/core-metadata/#dynamic-multiple-use).
Agreement cannot detect a dependency omitted from every build or a missing
wheel job. Use this alongside install tests on supported platforms.

The initial implementation, examples and tests were developed with OpenAI
Codex. The study separates synthetic runs from published artifact checks.
