# Does reading a different wheel matter?

## Offline controlled experiment

Use CPython 3.12 on Linux x86-64 with glibc 2.17 or newer.
From the repository root, install the two test tools in a disposable
environment, then run the experiment.

```sh
python -m pip install packaging==26.4 uv==0.13.13
python study/reproduce_uv.py
```

The [script](reproduce_uv.py) builds three tiny wheels in each fresh
temporary directory. It calls the checker on the two demo wheels, runs
`uv lock`, verifies the lock contents, runs `uv sync --frozen`, compares the
installed METADATA with the Linux payload byte for byte, and runs
`uv pip check`. Each uv invocation uses offline mode and no cache.
The only dependency input changed between runs is one Requires-Dist line
on the Windows wheel. Both runs select its metadata to resolve the lock.

Observed on Linux x86-64 with CPython 3.12.16 and uv 0.13.13:

| Case | Checker exit | Locked packages | `uv pip check` exit |
|---|---:|---|---:|
| Before | 1 | consumer, demo | 1 (runtime-demo missing) |
| After | 0 | consumer, demo, runtime-demo | 0 |

Resolver choices are version-sensitive. If the pinned run changes, the
script exits with an error. A different resolver can select the Linux
wheel and avoid the symptom even with different declarations.

## Published release results

[Observed in this CI job](https://github.com/ingijy/wheel-deps-diff/actions/runs/49295476294/job/151673600247)
on 2026-12-14. A **direct edge** means the named package appears in the
dependency list of the parent package in `uv.lock`.

| PyPI release | Wheel entries declaring the dependency | Metadata source selected by uv | Direct edge |
|---|---:|---|---|
| eccodes 2.50.1 | 1/7 for `eccodeslib` (non-Windows marker) | cp311 Windows x64 | absent |
| sherpa-onnx 1.13.8 | 58/65 for `sherpa-onnx-core` | cp311 Linux ARMv7 | absent |
| sherpa-onnx 2.0.4 | 73/73 for `sherpa-onnx-core` | cp311 macOS universal2 | present |

Run `python study/census.py` with the versions above and public internet
access. The checker reads the PyPI Simple JSON index for one project at
a time and verifies a sidecar for each distinct SHA-256. The 145 entries
advertised **3 + 10 + 8 distinct metadata digests** across these releases.
The index identifies which wheels share each payload. Six full wheels
were cross-checked below. An index that reports an incorrect shared hash
could misrepresent the other wheels.

The [script](census.py) hashes a sorted, compact JSON object mapping wheel
filenames to metadata digests, checks the recorded group sizes, and
generates a fresh lock for each release in an empty directory. Each
project declares one exact pin and Python >=3.11. The resolver uses
`--no-build --no-config --no-cache`, PyPI and a 2026-12-12 UTC cutoff.
The cutoff limits **resolution** only. The release inventory is live and
can change, in which case the stored fingerprints should be reviewed.
The locks establish the direct edges above for this resolver configuration.
The survey itself stops at resolution. The two
sherpa-onnx versions also differ in other ways. Use the controlled case
above to isolate the effect of changing a single declaration.

The separate [native ecCodes experiment](eccodes/README.md) goes through
installation and a GRIB2 round trip. It compares the public release
with two real rebuilds, tests a one-line change and shows an additional
failure when the selected runtime version lacks a Linux wheel.

## Published pairs

Run `python study/pypi_pairs.py` with public internet access. This separate
[study script](pypi_pairs.py) downloads six wheels from PyPI in temporary
directories, compares their SHA-256 values to PyPI's release JSON, and
compares each embedded METADATA with the corresponding index sidecar.
Both digests are checked against [the recorded pairs](pairs.json).
It checks the relevant headers with the standard library independently
of the CLI and matches the CLI's metadata hashes. The sampled wheels are
never installed by this script. This step measures declaration differences only.

The pairs were selected from public reports, with a later version as a
control. They are unsuitable for estimating prevalence.

- [ecCodes issue 150](https://github.com/ecmwf/eccodes-python/issues/150)
  and [issue 162](https://github.com/ecmwf/eccodes-python/issues/162).
  Check the CPython 3.12 Windows and generic wheels of
  [2.50.1](https://pypi.org/project/eccodes/2.50.1/) for `eccodeslib`.
- [sherpa-onnx issue 4067](https://github.com/k2-fsa/sherpa-onnx/issues/4067)
  and [upstream fix 4071](https://github.com/k2-fsa/sherpa-onnx/pull/4071).
  Compare CPython 3.11 ARMv7 and 3.12 AArch64 on Linux for
  [1.13.8](https://pypi.org/project/sherpa-onnx/1.13.8/) and
  [2.0.4](https://pypi.org/project/sherpa-onnx/2.0.4/).
  Inspect the `sherpa-onnx-core` requirement.

See [workflow runs](https://github.com/ingijy/wheel-deps-diff/actions/workflows/check.yml)
for logs. These cases originate with upstream reporters and maintainers.
Testing their public files does not imply their adoption or endorsement.
