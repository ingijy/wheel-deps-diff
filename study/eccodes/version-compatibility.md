# ecCodes Python binding / native library compatibility probe

## Question

Does pinning `eccodes==X` need to constrain the separately distributed
`eccodeslib` version, or are some version gaps functionally compatible?

This question is distinct from the missing-dependency problem documented in
[#150](https://github.com/ecmwf/eccodes-python/issues/150). Issue
[#157](https://github.com/ecmwf/eccodes-python/issues/157) reports that
installing `eccodes==2.44.0` selected `eccodeslib==2.45.1.9`. The report
establishes a version-selection surprise, but the discussion does not yet
establish an API/ABI failure caused by that pairing. The maintainer explicitly
asked for evidence that the versions need to be restricted.

## Experiment

The workflow installs exact public PyPI distributions in isolated Ubuntu
CPython 3.12 jobs, then records both distribution versions and the loaded
native API version. The probe exercises a real GRIB2 sample: create GRIB2 and BUFR4 handles, read their editions, set and read the GRIB2
centre, serialize both messages, reopen them, and verify the values survived
the round trips. The matrix also checks out the matching upstream source tag
and runs its `tests/test_eccodes.py` suite against the installed PyPI
 distributions (with the test runner launched outside the source checkout).

| Python bindings | Native library | Purpose |
|---|---|---|
| 2.44.0 | 2.44.1.8 | matched baseline |
| 2.44.0 | 2.45.1.9 | reproduces the version gap in #157 |
| 2.44.0 | 2.50.2.38 | larger forward gap |
| 2.50.1 | 2.50.2.38 | current matched baseline |
| 2.50.1 | 2.44.1.8 | reverse version gap |

The probe records failures as outcomes rather than converting them into
workflow failures. A pip installation failure is still a workflow failure.
Each matrix job writes its JSON result to the Actions step summary.

## Interpretation limits

- A successful GRIB2 round trip is evidence for this exercised API path only;
  it is not proof of full API/ABI compatibility.
- A failure must be classified: missing symbol, import failure, sample-data
  issue, native runtime error, or a specific behavior mismatch.
- Version inequality alone is not a defect. A compatibility range should be
  based on an explicit support policy or a reproducible break.
- This experiment does not cover Windows bundled DLL wheels, macOS, all
  exported symbols, BUFR workflows, or every ecCodes feature.
- The selected versions are diagnostic points, not a statistical sample of
  all possible version pairs.

## Status

The script and matrix are prepared in this PR. No compatibility result is
claimed until the hosted workflow has completed. Results should be appended
here with the run link and exact observed API version for each pair.


## First hosted result — 2026-12-16

[GitHub Actions run #4](https://github.com/ingijy/wheel-deps-diff/actions/runs/49855584225) completed all five matrix jobs on Ubuntu 24.04 / CPython 3.12. Each pair installed successfully, passed the GRIB2 and BUFR4 sample round trips, and passed the upstream `tests/test_eccodes.py` suite from the matching Python-binding release tag.

| Python bindings | Native library | Loaded API | Upstream tests | GRIB2 + BUFR4 |
|---|---|---|---:|---|
| 2.44.0 | 2.44.1.8 | 2.44.1 | 77 passed | passed |
| 2.44.0 | 2.45.1.9 | 2.45.1 | 77 passed | passed |
| 2.44.0 | 2.50.2.38 | 2.50.2 | 77 passed | passed |
| 2.50.1 | 2.50.2.38 | 2.50.2 | 78 passed | passed |
| 2.50.1 | 2.44.1.8 | 2.44.1 | 78 passed | passed |

The exact pairing reported in [#157](https://github.com/ecmwf/eccodes-python/issues/157), `eccodes==2.44.0` with `eccodeslib==2.45.1.9`, passed the tested upstream suite. A larger forward gap and a reverse gap also passed.

**Interpretation:** this experiment has not found evidence that strict equality between the two distribution versions is necessary for the tested Linux / CPython 3.12 paths. It does not prove universal compatibility: it does not test Windows bundled-DLL wheels, macOS, every public symbol, every GRIB/BUFR operation, or all Python versions. It also does not establish what compatibility range maintainers intend to support. The result supports asking for a documented compatibility policy and targeted minimum-version tests rather than adding an arbitrary exact pin.

A separate resolver-only job is being added to record which `eccodeslib` version an unqualified `pip install eccodes==2.44.0` selects at run time. The five explicit pairs above remain the frozen, reproducible comparison.


## Expanded hosted result — 2026-12-16

[GitHub Actions run #6](https://github.com/ingijy/wheel-deps-diff/actions/runs/49855867836) completed the expanded six-job workflow successfully.

The resolver-only job installed only `eccodes==2.44.0`; pip selected `eccodeslib==2.50.2.38`. That exact default-resolver combination passed the GRIB2 and BUFR4 round trips and the 77-test upstream suite for the 2.44.0 Python binding.

The five explicit matrix pairs also completed successfully, with their GRIB2/BUFR4 probes and matching upstream suites passing. The matched 2.44 and 2.50.1 baselines passed, as did both forward gaps and the reverse gap.

This directly reproduces the install-selection behavior described in #157 with the currently published resolver result, and it provides functional evidence beyond a version-string comparison. It still does not prove compatibility for every operation or platform. The experiment's conclusion remains deliberately narrow: **the tested version gaps did not cause failures in the upstream Python test suite or the two sample round trips on Linux / CPython 3.12.**
