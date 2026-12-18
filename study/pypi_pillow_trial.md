# Pillow 13.0.0 live PyPI metadata trial

## Why this project

[Pillow](https://github.com/python-pillow/Pillow) is a mature, widely used
third-party package with a large cross-platform wheel release. The 2026-12-16 PyPI index returned
82 wheel entries for version 13.0.0, including platform-specific wheels and a source
distribution. This makes it a useful external release for checking whether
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


The expanded trial now fetches one representative PEP 658 sidecar for each
exact digest, verifies the sidecar bytes against the digest reported by the
checker, and compares the metadata headers. This is intended to identify
which header fields explain the raw digest split while avoiding a download
or installation of the wheel archives. The CLI reports names ending in
`.whl.metadata`. The release index lists `.whl` files, so the trial removes
the final `.metadata` only for the lookup. To verify the mapping and
digest check offline, run `python -m unittest discover -s tests -p test_pillow_trial.py`.
