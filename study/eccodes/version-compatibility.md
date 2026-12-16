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
