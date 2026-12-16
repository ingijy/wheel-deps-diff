# Does reading a different wheel matter?

## Offline controlled experiment

Use CPython 3.12 on Linux x86-64 with glibc 2.17 or newer.
From the repository root, install the two test tools in a disposable
environment, then run the experiment.

```sh
python -m pip install packaging==26.4 uv==0.13.13
python study/reproduce_uv.py
```

The [script](reproduce_uv.py) generates a Windows CPython 3.11 wheel, a
Linux CPython 3.12 wheel and a runtime package. The Linux wheel requires
the runtime on Linux. In the **before** pair, the Windows wheel omits
that declaration. The **after** pair adds the same conditional line.
The checker returns 1 before and 0 after.

### Why two maintainers can get different results

Keep the interpreter on CPython 3.12. For each pair, give four consumers
byte-identical wheels. Vary only the lowest Python version supported by
the consumer and how the wheels are made available. Each cell reports
`uv pip check` after a new lock and a frozen Linux install.
[Public run on CPython 3.12.16 with uv 0.13.13 and 0.13.15](https://github.com/ingijy/wheel-deps-diff/actions/runs/49349869740/job/151867857458).

| Source | Consumer `requires-python` | Before | After |
|---|---|---|---|
| Local Simple index | `>=3.11` | Missing runtime | Passed |
| Local Simple index | `>=3.12` | Passed | Passed |
| Flat `find-links` directory | `>=3.11` | Missing runtime | Passed |
| Flat `find-links` directory | `>=3.12` | Missing runtime | Passed |

The second row is easy to miss. A passing install there can coexist with
a broken lock for a consumer supporting one more Python minor version.
When reproducing a report, copy the consumer's Python range and index
format before changing interpreters. Widening or narrowing the supported
range is a diagnostic here. The package fix keeps both declarations in sync.

All eight cases use fresh directories, offline mode and no uv cache.
The script checks the direct dependency in the lock and the installed
Linux METADATA byte for byte. It also checks that the lock stayed unchanged
and each expected failure named the missing runtime. Resolver choices can
change with uv versions. A changed result fails the experiment.

See [atlite's case](eccodes/preflight.md#atlite-and-grib) for a real
example with Python 3.14.4 and the public PyPI index. That experiment
used a generic wheel and Windows wheels. This small offline model isolates
two inputs using synthetic data.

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

The separate [ecCodes binding/library version compatibility study](eccodes/version-compatibility.md) investigates [ecCodes Python issue #157](https://github.com/ecmwf/eccodes-python/issues/157). It tests whether a version mismatch is functionally incompatible; this is distinct from the per-wheel metadata omission studied in #150.

The separate [Pillow 13.0.0 trial](pypi_pillow_trial.md) exercises the live PyPI metadata path against a large third-party wheel release. It checks metadata sidecars only; it does not install Pillow or claim runtime compatibility.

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
