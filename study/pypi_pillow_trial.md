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

If the checker exits 2, the study sends its JSON error to stderr alongside
any subprocess warnings. Check whether the request failed, the index was
invalid or too few wheels were available. The comparison is incomplete.
No header comparison runs in this case.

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

## Why two metadata digests agree on dependencies

**The two verified metadata files differ only in line endings.**
[Run 59](https://github.com/ingijy/wheel-deps-diff/actions/runs/50494421316/job/155803943968)
found identical parsed header values. That leaves the description and raw
formatting unchecked. On 2026-12-19,
[run 61](https://github.com/ingijy/wheel-deps-diff/actions/runs/50494809895/job/155805137397)
compared the complete files, one representative per distinct metadata digest.

| Wheel entries | Representative wheel suffix | Bytes | CRLF | LF without CR |
|---|---|---:|---:|---:|
| 23 | `cp311-cp311-win32.whl` | 9,300 | 182 | 0 |
| 59 | `cp311-cp311-macosx_10_10_x86_64.whl` | 9,118 | 0 | 182 |

Raw metadata SHA-256 values in table order

```text
140f39cb31ec9b46109828a6286f034a4848621263d6aab38d2f142083dd06c5
dba7fdfe24e302f46bae562f55d66cc367c0618abae9894a1ebec93dc8f0e511
```

Both files have zero bare CR bytes. Replacing each CRLF with LF removes
exactly 182 bytes from the first file. The resulting bytes match the second
file in full. As an independent check of the arithmetic, changing the 182
LF endings in an installed copy of Pillow 13.0.0 to CRLF reproduced the
first digest, starting from the second.

The [trial](pypi_pillow_trial.py) checks the raw SHA-256 **before** any
conversion. An unexpected download fails even when only line endings
changed. This diagnostic makes no change to the CLI's grouping or exit
codes. The 82 counts rely on the index mapping. The trial fetched two
representative sidecars and did not inspect every wheel archive. These
results give no reason to change Pillow's dependencies.

### Reproduce

From the repository root with Python 3.12 and `packaging==26.4`, run

```sh
python -m unittest discover -s tests -p test_pillow_trial.py
python study/pypi_pillow_trial.py
```

The [offline tests](../tests/test_pillow_trial.py) include identical headers
with a different body, missing final newline, trailing space, bare CR and
a changed download. The second command reads the live PyPI index. To find
each wheel URL it removes the final `.metadata` from the CLI's filename.
Compare `digest_file_counts`, `representative_line_endings` and
`equal_after_crlf_to_lf` with the table. A single digest gives `null`
for the comparison. A changed release inventory merits a fresh review.

OpenAI Codex assisted with this project-side study. These runs provide
no evidence of adoption by the Pillow maintainers.
