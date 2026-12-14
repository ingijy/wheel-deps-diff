# Check a Windows wheel before the first upload

A release maintainer can run this check in a temporary workspace, without
PyPI publishing credentials or changes to a project's workflow. The
comparison reads package metadata. It does not import ecCodes.

## Try a published release

With [uv](https://docs.astral.sh/uv/) and Python 3.10 or newer, run this
from outside your project. `uvx` runs the pinned checker in an isolated
tool environment. This command downloads the checker and its dependency,
then queries PyPI for a **public** release.

```sh
uvx --from "https://github.com/ingijy/wheel-deps-diff/releases/download/v0.1.0/wheel_deps_diff-0.1.0-py3-none-any.whl#sha256=302f5ce774467247d6646df46c713f58367ff382822fc645f2481ed99ee6a68e" wheel-deps-diff --pypi eccodes==2.50.1
```

**Expected exit 1.** The six Windows wheels form one group, the generic
wheel another. Under Linux and macOS markers, only the generic wheel
declares `eccodeslib`. Under Windows markers, neither requires it.
[Recorded output](https://github.com/ingijy/wheel-deps-diff/actions/runs/49346188143/job/151854555491)
includes the seven PyPI files grouped by dependency declarations.

## Check your own build

Use a fresh Linux checkout of the **same revision** as your Windows build.
The [ecCodes release workflow](https://github.com/ecmwf/eccodes-python/blob/21b62fdf31568a75cbae875e47314868e91ab8c0/.github/workflows/cd.yml)
runs the Windows workflow first. The Windows workflow can already
[upload wheels](https://github.com/ecmwf/eccodes-python/blob/21b62fdf31568a75cbae875e47314868e91ab8c0/.github/workflows/build-wheel-windows.yml#L203-L232)
by the time the generic build starts. For an early comparison, build a
temporary generic wheel with the same release flag. Keep it out of the
upload directory.

In a disposable virtual environment with Python 3.12 and Bash, copy the
Windows wheel(s) into a separate flat directory called `windows` in the
checkout. Then run these commands from the checkout root.

```bash
python -m pip install setuptools==84.2.1 wheel==0.48.0 packaging==26.4 \
  "https://github.com/ingijy/wheel-deps-diff/releases/download/v0.1.0/wheel_deps_diff-0.1.0-py3-none-any.whl#sha256=302f5ce774467247d6646df46c713f58367ff382822fc645f2481ed99ee6a68e"
reference=$(mktemp -d)
DEPEND_ON_ECCODESLIB=1 python setup.py -q bdist_wheel --dist-dir "$reference"
wheel-deps-diff "$reference" windows/
```

After installation the comparison is offline. Each directory must contain
at least one wheel. To check a different project, substitute its own build
command or use two existing directories. Use separate runs for different
versions, or for the original and corrected builds with identical filenames.

| Result | Release decision |
|---|---|
| 1 · different | Check the target and the marker. Reproduce a potential missing dependency with a fresh lock before changing the package. |
| 0 · match | The compared declarations agree. Check the expected file list and test installation on each supported host. |
| 2 · error | The comparison is incomplete. Check the paths, project, version and duplicate filenames. |

Start with an advisory run. If a workflow already collects the wheels,
the [Action](../../README.md#add-to-release-ci) accepts one flat directory.
Avoid adding an upload token to the comparison job.

## What changed in the experiment

The [native builds](https://github.com/ingijy/wheel-deps-diff/actions/runs/49300637742)
used the same six bundled DLLs for both CPython 3.12 Windows wheels.
[The advisory run](https://github.com/ingijy/wheel-deps-diff/actions/runs/49346188143/job/151854555491)
compared each against a freshly built generic reference. The original
pair returned `different`, the corrected pair `match`. A separate
[Windows regression test](https://github.com/ingijy/wheel-deps-diff/actions/runs/49346188143/job/151854555538)
failed on the original wheel and passed on the corrected wheel.
The [upstream patch](https://github.com/ecmwf/eccodes-python/pull/186)
uses the existing packaging flag and a pytest regression test. It has
no dependency on the checker.

### Wetterdienst and BUFR

We tested the failure mode in [Wetterdienst #4695](https://github.com/earthobservations/wetterdienst/issues/4695)
in two new Linux environments using the same generic build. Both
environments requested `wetterdienst[bufr]==0.205.0` and `eccodes==2.50.1`.
Neither requested `eccodeslib` directly. uv 0.13.13 selected the Windows
metadata twice. Resolution used the same 2026-12-12 00:00 UTC PyPI cutoff
for the remaining packages.

| Reading the two local DWD road reports | Original Windows metadata | Corrected Windows metadata |
|---|---|---|
| `uv pip check` after frozen sync | Missing eccodeslib | Passed |
| `bufr_is_available()` | False | True |
| Non-null readings by file | Reader unavailable | 104 at 8 stations and 161 at 18 stations |

[Consumer log](https://github.com/ingijy/wheel-deps-diff/actions/runs/49346188143/job/151854554971)
· [Original fixtures](https://github.com/earthobservations/wetterdienst/tree/446494370af9b3b37e16eb39d32064d45a50b5b0/tests/provider/dwd/road/files)
· [Native build instructions](README.md)

To repeat this measurement, prepare `wheels/` as in the
[build workflow](../../.github/workflows/eccodes-build.yml) in a fresh
checkout of this repository. Extract the Linux and Windows wheel artifacts
into the same `wheels/` folder. It should contain the generic wheel at the
top level and one Windows wheel each in `before/` and `after/`. Use a
Python 3.12 virtual environment on Linux x86-64, install the pinned checker
with pip as above and install `uv==0.13.13`. Run from this repository's root.

```bash
git clone --depth 1 --branch v0.205.0 https://github.com/earthobservations/wetterdienst.git downstream
python study/eccodes/weather.py downstream/tests/provider/dwd/road/files
```

The [fixture reader](weather.py) is specific to Wetterdienst 0.205.0.
No live weather service is queried. Scientific accuracy of the readings
was outside this test. The [runtime availability caveat](README.md#a-second-failure-with-matching-declarations)
still applies.

### atlite and GRIB

The same metadata difference can be hidden by a direct dependency. In
[atlite #506](https://github.com/PyPSA/atlite/issues/506), a development
install succeeded but xarray could not open GRIB files. We checked the
[parent and merge of #507](https://github.com/PyPSA/atlite/pull/507) in
fresh Linux environments with Python 3.13, uv 0.13.13, the same PyPI
cutoff and the published ecCodes 2.50.1. Both installed cfgrib. Only the
merge pulled in `eccodeslib` and could read the local ERA5 file.

On [a later revision](https://github.com/PyPSA/atlite/blob/def60c45627642836add7736c2592efb211c4e67/pyproject.toml),
removing just the direct runtime requirement reproduced the missing
backend. With the line intact, the read passed with and without a cutoff.
[Workflow](https://github.com/ingijy/wheel-deps-diff/blob/80daf773c962c2d1886eea948be0c56721175c65/.github/workflows/atlite-506.yml)
· [Five runs in fresh worktrees](https://github.com/ingijy/wheel-deps-diff/actions/runs/49347038890/job/151857651040)

The [original report](https://github.com/PyPSA/atlite/issues/506#issuecomment-4391846879)
also described an apparent difference between Python 3.13 and 3.14.
We held **Python 3.14.4** fixed on Ubuntu 24.04 with uv 0.11.9 and a
2026-05-06 14:27:16 UTC cutoff. The minimal consumer requested only
`cfgrib`. Every row resolved cfgrib 0.9.15.1 and ecCodes 2.47.0.

| Consumer `requires-python` | ecCodes metadata selected by uv | Linux import |
|---|---|---|
| `>=3.10` | CPython 3.10 Windows | Failed |
| `>=3.13` | CPython 3.13 Windows | Failed |
| `>=3.14` | Generic | Passed with eccodeslib 2.46.2.19 |

The [May checkout](https://github.com/PyPSA/atlite/blob/16a233162be53a20d756bf9f8bbf676a0a9af659/pyproject.toml#L29)
declared `>=3.10`. Its locks omitted the dependency on both 3.13.13 and
3.14.4. Those two checkout cases tested locking only. The five minimal
consumers also ran a frozen install, an import and `uv pip check`.
This comparison explains how one developer can get a passing import
while another still needs a workaround.

[Historical controls](https://github.com/ingijy/wheel-deps-diff/actions/runs/49348883599/job/151864305068)
· [Reported results](https://github.com/PyPSA/atlite/issues/506#issuecomment-7708046095)
· [Offline demonstration](../README.md#why-two-maintainers-can-get-different-results)

## Share a result

These were our own experiments, prepared with OpenAI Codex.
No upstream use or endorsement is implied.

If you compare a release you maintain, [which finding affected your
decision?](https://github.com/ingijy/wheel-deps-diff/issues/new?template=trial.yml)
An exit code and a redacted explanation are enough. Keep private files
and logs local.
