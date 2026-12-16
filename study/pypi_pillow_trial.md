# Pillow 13.0.0 live PyPI metadata trial

## Why this project

[Pillow](https://github.com/python-pillow/Pillow) is a mature, widely used
third-party package with a large cross-platform wheel release. PyPI lists
83 files for version 13.0.0, including platform-specific wheels and a source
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

## Status

The script and CI step are prepared. The first hosted push run will provide
the live PyPI result. No result is claimed before that run completes.


## Runtime cross-check

The metadata-only trial is paired with a separate [runtime smoke test](pypi_pillow_runtime.py)
on Ubuntu 24.04, Windows 2022 and macOS 15 with CPython 3.12. It installs
the exact Pillow 13.0.0 release and creates, encodes, decodes and re-encodes
a tiny in-memory PNG, checking dimensions and a known pixel value.

This is a deliberately small runtime control. It verifies one common image
operation on three hosted operating systems; it does not exhaust Pillow's
codecs, native acceleration, image formats or CPU architectures. The
metadata result and runtime result are reported separately and should not
be conflated.
