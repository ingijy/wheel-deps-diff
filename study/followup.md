# Which release differences warrant an install test?

This follow-up checked **30 additional releases** on 2026-12-19. The [run](https://github.com/ingijy/wheel-deps-diff/actions/runs/50507206482/job/155843313943) covered 817 wheel entries on PyPI. There were 82 verified metadata payloads after digest deduplication within each release. The first 11 pins revisit [examples from the packaging discussion](https://discuss.python.org/t/enforcing-consistent-metadata-for-packages/50008/6). The others sample native projects with multiple platforms or interpreters. This is a targeted selection. No ecosystem rate can be inferred.

**One installation failure reproduced** in the two projects selected for clean installs. See the [p4p case](p4p.md) for the tested change and a two-file check. All experiments here were performed by the tool project with Codex assistance. They do not establish independent use or endorsement by any of the projects.

## Triage

| Release | Wheel groups | Decision |
| --- | --- | --- |
| p4p 4.3.1 | 21 / 1 / 1 / 1 / 1 | The two cp39 wheels disagree on the NumPy major-version ceiling. A frozen Linux x86-64 install broke at import. The same wheel passed with a native resolution. Investigate this pair in isolation. |
| uncompyle6 3.9.3 | 3 / 1 | The xdis bounds differ. Direct and frozen installs on CPython 3.12.16 both used the py3 wheel and xdis 6.1.8. Both passed `uv pip check`. No functional claim about the package. |
| spark-parser 1.9.0 | 3 / 1 / 1 | The py2 wheel omits click. The py310 wheel declares click without the dev extra. On the tested 3.12 dependency path, click was installed. No separate dev-extra or legacy-interpreter test. |
| apache-beam 2.78.0 | 16 / 4 | Only the four win32 wheels omit the pyarrow constraint. No affected 32-bit install demonstrated. |
| lmdb 3.0.0 | 36 / 1 | Only the PyPy wheel adds a cffi requirement guarded by a CPython marker. It is inactive on that wheel's own interpreter. No cross-interpreter lock test. |
| vtk 9.7.2 | 16 / 14 / 7 | Platform-specific extras differ. No differing Requires-Dist lines or broken extra established. |

The other 24 releases agreed on the compared fields. A match cannot establish runtime correctness or detect missing platforms. A scenario evaluates the metadata under selected markers. It does not choose a wheel for that platform.

## Evidence and replay

- [All pins, counts and inventory digests](followup-20261219.tsv). Each inventory is the SHA-256 of a compact, sorted JSON object mapping wheel filename to metadata SHA-256, as produced by [release_checks.py](release_checks.py).
- [128 members of the six split releases](followup-groups-20261219.tsv). Group numbers are local to each release.
- [Direct and frozen installs](https://github.com/ingijy/wheel-deps-diff/actions/runs/50507636196/job/155844626625). Check each `RESULT` line. A successful observation job can include a failed consumer check and import. Matching installed METADATA digests were required.
- [Scan code at run time](https://github.com/ingijy/wheel-deps-diff/tree/3da062eaf0e6555d5603710b601fb3435c6880b8/study) and [install probe at run time](https://github.com/ingijy/wheel-deps-diff/tree/3116e79d443da33da4deb968aca565d5a812d86c/study).

Run the first block from the repository root with Python 3.12 and uv 0.14.0. It retrieves public wheel metadata using the pinned v0.1.0 release and packaging 26.4. It does not install the target packages. Use a fresh directory each time. To narrow the scan, append one or more exact pins from the table to the Python command.

```sh
study="$PWD/study"
cd "$(mktemp -d)"
python -u "$study/wheel_followup.py"
```

Optional second stage, on a disposable Linux x86-64 host only. Run after the full scan or a scan of both p4p and uncompyle6. This downloads Python 3.9 if needed, installs public binary wheels in temporary environments and imports p4p. No service, device or remote EPICS process is needed.

```sh
uv python install 3.9
python -u "$study/consumer_probe.py"
```

Inspect any changed release inventory before interpreting a new result. The probe fixes the dependency cutoff to 2026-12-19 00:00 UTC. The metadata scan reads the public index as it is at execution time.
