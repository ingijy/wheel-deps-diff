# Pillow 13.0.0 live PyPI metadata trial

## Why this project

[Pillow](https://github.com/python-pillow/Pillow) is a mature, widely used
third-party package with a large cross-platform wheel release. On 2026-12-16
the PyPI index listed 82 wheels for version 13.0.0. The trial excludes
source distributions. This makes it a useful external release for checking whether
Wheel Deps Diff can read a real release index and compare published metadata
without relying on our synthetic fixtures.

## Method

The trial runs `wheel-deps-diff --pypi pillow==13.0.0 --json` against four
marker profiles: Linux x86-64, Linux ARM64, Windows x64 and macOS ARM64.
The tool reads the PyPI Simple API, verifies metadata SHA-256 values and
compares the selected wheel metadata groups.

It does not download or install Pillow wheels. It therefore tests the
published metadata and the checker, not Pillow's native runtime behavior,
wheel installation, import success or end-user functionality.

The trial does not assume that all metadata must be identical. A difference
is recorded as an observation for review, not automatically labelled a
Pillow defect. A metadata match also does not prove every intended platform
has a usable wheel; wheel selection and installation must be checked
separately.

## Runtime cross-check

A [separate test](pypi_pillow_runtime.py) installed Pillow 13.0.0 and wrote
a 3 × 2 RGB image to an in-memory PNG. It decoded the image, checked the
dimensions and one pixel, then encoded it again. All three jobs in
[the completed run](https://github.com/ingijy/wheel-deps-diff/actions/runs/49862802481)
passed.

| Runner | Architecture | CPython | PNG round trip |
|---|---|---|---|
| [Ubuntu 24.04](https://github.com/ingijy/wheel-deps-diff/actions/runs/49862802481/job/153651863275) | x86_64 | 3.12.16 | Passed |
| [Windows 2022](https://github.com/ingijy/wheel-deps-diff/actions/runs/49862802481/job/153651863394) | AMD64 | 3.12.10 | Passed |
| [macOS 15](https://github.com/ingijy/wheel-deps-diff/actions/runs/49862802481/job/153651862909) | arm64 | 3.12.10 | Passed |

The [earlier run](https://github.com/ingijy/wheel-deps-diff/actions/runs/49862317835)
left macOS without a result. The table uses the later run for all three
platforms. Each row covers a single installed build and a single PNG operation.
Other wheel builds, codecs and native acceleration remain untested here.

To repeat this check in an isolated CPython 3.12 environment, run
`python -m pip install Pillow==13.0.0` followed by
`python study/pypi_pillow_runtime.py`. Check the reported version and platform.

## Hosted result — 2026-12-16

[GitHub Actions run #46](https://github.com/ingijy/wheel-deps-diff/actions/runs/49861389441)
completed the live trial successfully:

- PyPI returned 82 wheel entries for Pillow 13.0.0.
- All 82 entries were grouped under one normalized dependency-metadata group.
- The index contained two distinct metadata SHA-256 digests across those entries.
- The tool reported `match`; no active dependency differences appeared in the Linux x86-64, Linux ARM64, Windows x64 or macOS ARM64 marker scenarios.

This is an external real-release metadata-path check, not evidence that all 82 wheels install or run correctly on those four targets. The result is specific to the PyPI metadata observed on 2026-12-16; the trial should be rerun if the release index or checker behavior changes.


The trial also reports the number of wheel files associated with each exact
metadata digest and a few filenames per digest. This distinguishes byte-level
metadata variation from the checker's normalized dependency groups: multiple
exact digests can still collapse into one dependency-equivalent group. The
digest counts are diagnostic evidence, not proof that the raw metadata files
are byte-identical within each semantic group.
