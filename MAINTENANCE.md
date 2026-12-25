# Maintenance log

[30 天试用与维护计划](docs/maintenance-plan.md) · [Share a trial result](https://github.com/ingijy/wheel-deps-diff/issues/new?template=trial.yml) · [CI](https://github.com/ingijy/wheel-deps-diff/actions/workflows/check.yml) · [Contributing](CONTRIBUTING.md)

Our first question is whether a release maintainer finds a difference
worth investigating and keeps the check for the next build. Start with
a local comparison. A report that the output was confusing, redundant
or too expensive to use is useful too.

## Public evidence

Reviewed on 2026-12-25. Counts reflect verified public evidence only.
Private use is unknown. Count a team once per stage, even if it runs
several repositories. Track distinct feedback reports separately.

### External release metadata trial — 2026-12-16

The live PyPI check against [Pillow 13.0.0](study/pypi_pillow_trial.md)
completed in [push run #46](https://github.com/ingijy/wheel-deps-diff/actions/runs/49861389441):
82 wheel entries, one normalized dependency group, two distinct metadata
digests, and no active differences across Linux x86-64, Linux ARM64,
Windows x64 or macOS ARM64 marker scenarios. This verifies the public
metadata comparison path against a third-party release. It does **not**
count as an independent maintainer trial, adoption, or runtime installation
test. The verified independent trial count remains unchanged.

| Measure | Verified | What qualifies |
|---|---:|---|
| Independent trials | 0 | A maintainer runs the checker on their own real release and shares a verifiable result. |
| Actionable reports | 0 | A specific decision, obstacle, reproducible problem or reason to decline. |
| Integrations | 0 | A third party merges a check and runs it in a real build. |
| Repeat use | 0 | A later build or release retains the check. Retries of one job do not count. |

The first 30 days aim for two trial teams, two actionable reports and
one integration. We will look for repeat use by day 60. Our own runs,
downloads, stars and acceptance of a standalone upstream fix do not
establish adoption. An upstream contribution gets its own entry.

## Routine

- Twice a week, review issues, pull requests, failed checks and relevant
  upstream developments. Prioritize missed dependencies, false release
  blocks and broken installs. Keep pilot checks advisory.
- At the first review of each month, rerun the published examples, the
  offline uv case and the supported CI matrix. Separate changed indexes
  and missing wheels from checker regressions. Keep historical evidence
  intact when observations change.
- Record a decision, verified change or milestone below. Quiet checks
  need no commit. Link a minimal reproduction, a test run, the affected
  version and the next verification. Note AI assistance and distinguish
  a maintainer's reproduction from a reporter's confirmation. Exclude
  private information and unpublished feedback.

## Decisions and results

### 2026-12-25 · Preserve failed Pillow comparisons in CI logs

The [Pillow 13.0.0 study](study/pypi_pillow_trial.md) on
[0becd45](https://github.com/ingijy/wheel-deps-diff/commit/0becd4506ad0502a77c28e50d863fcc12a8112b2)
discarded the CLI's JSON error on exit 2. Three [offline cases](tests/test_pillow_trial.py)
lost the reason for a simulated timeout, invalid index or empty wheel list.
The study now forwards the diagnostic to stderr and keeps exit 2. All 34
tests passed locally on Linux with CPython 3.12.16 and packaging 26.4.
The released v0.1.0 CLI is unchanged.

This was a project-side reproduction with OpenAI Codex. No live outage
or third-party report was observed. The earlier [macOS cancellation](https://github.com/ingijy/wheel-deps-diff/actions/runs/50943833506/job/157266288899)
had no test steps and the [following run](https://github.com/ingijy/wheel-deps-diff/actions/runs/50944123890)
passed all six jobs. At the first review after December 28, check trial
evidence and first-use barriers against the day 14 targets.

### 2026-12-22 · Frozen installs of ecCodes 2.51.0

The [release](https://github.com/ecmwf/eccodes-python/pull/187) shipped
without [PR #186](https://github.com/ecmwf/eccodes-python/pull/186).
With [v0.1.0](https://github.com/ingijy/wheel-deps-diff/releases/tag/v0.1.0),
the [seven published wheels](https://pypi.org/project/eccodes/2.51.0/#files)
gave exit 1. Only the generic wheel declares the conditional runtime.
The [frozen install check](study/eccodes/README.md#published-2510-wheels)
reproduced [#150](https://github.com/ecmwf/eccodes-python/issues/150)
on Linux. Windows imported successfully. Adding the runtime on Linux
restored import but loaded API 2.50.2 with bindings 2.51.0. Keep the
check advisory and test the loaded version separately.

The [Open3D report](https://github.com/isl-org/Open3D/issues/7333#issuecomment-7868879188)
and [p4p report](https://github.com/epics-base/p4p/issues/235) were
project-side work. The [Open3D runner failure](https://github.com/ingijy/wheel-deps-diff/actions/runs/50499368722)
was a missing system library (`libEGL.so.1`). The [subsequent run](https://github.com/ingijy/wheel-deps-diff/actions/runs/50499631746)
completed. No independent trial, feedback, integration or repeat use
was verified. OpenAI Codex assisted with the experiment and review.
Recheck #150, #186 and trial reports on 2026-12-25.

### 2026-12-19 · Explain the Pillow metadata split

The [live header check](https://github.com/ingijy/wheel-deps-diff/actions/runs/50494421316/job/155803943968)
found no differing header values. A [second run](https://github.com/ingijy/wheel-deps-diff/actions/runs/50494809895/job/155805137397)
verified both raw metadata digests, then compared the complete files.
The 9,300-byte and 9,118-byte representatives agree byte for byte after
converting 182 CRLF pairs to LF. [Details and controls](study/pypi_pillow_trial.md#why-two-metadata-digests-agree-on-dependencies)
include a body-only change that the header comparison misses.

Keep raw digest verification and dependency grouping separate. The live
sample warrants no upstream report. These project-side runs with OpenAI
Codex leave the independent trial count unchanged.

### 2026-12-18 · Pillow sidecar lookup in PR #15

The [Pillow 13.0.0 run](https://github.com/ingijy/wheel-deps-diff/actions/runs/49862663434/job/153651374174)
groups 82 sidecars into two digests (23 and 59 files). The proposed
[header comparison](https://github.com/ingijy/wheel-deps-diff/pull/15)
looked up a sidecar name in a wheel index and raised `KeyError`. The
[offline test](tests/test_pillow_trial.py) reproduces this with real CLI
output from synthetic index data. After removing the suffix for lookup,
three wheels need only two sidecar reads, the expected header difference
appears, and a changed payload still fails verification.

OpenAI Codex assisted with the fix and test. The public sample and
synthetic case establish no independent adoption. Verify the actual
header differences in a live run before attributing the digest split.

### 2026-12-18 · Check the proposed ecCodes 2.51.0 release

[Issue #150](https://github.com/ecmwf/eccodes-python/issues/150) and
[PR #186](https://github.com/ecmwf/eccodes-python/pull/186) remained open.
The [2.51.0 proposal](https://github.com/ecmwf/eccodes-python/pull/187)
still produced different dependency declarations in a
[source-only reproduction](study/eccodes/README.md#2510-source-check-on-2026-12-18).
The study script previously looked only for the 2.50.1 metadata directory.
It now accepts the pinned candidate explicitly and rejects a version
mismatch or a 2.51.0 request for the historical lock.

Both source revisions gave exit 1 before the Windows change and 0 after
on Linux x64 with CPython 3.12.16 and packaging 26.4. These are generated
metadata comparisons. Recheck the actual wheel inventory and frozen
installs when 2.51.0 is published.

The [Pillow 13.0.0 PNG check](https://github.com/ingijy/wheel-deps-diff/actions/runs/49862802481)
passed on Ubuntu, Windows and macOS after an earlier macOS cancellation.
This covers one sample operation on each runner. All checks here are
project-side work reviewed with OpenAI Codex. No independent trial was
confirmed.

### 2026-12-15 · Check whether the sampled Python versions are supported

In a [synthetic pair](tests/test_cli.py), both wheels require Python
3.13+ and only one declares a runtime conditional on Python 3.13+.
v0.1.0 returned 1 but printed “no difference” for all three 3.12 targets.
With `--target linux-x64@3.13.0` the runtime difference appeared.
The development CLI now flags targets excluded by every group, including
when declarations match. It still shows hypothetical differences and
does not change which targets are evaluated.

Both new tests failed on [the previous revision](https://github.com/ingijy/wheel-deps-diff/commit/d7558d89e70c6ea955fcfe8b1850e8a96c3f8897)
before the display fix. All 24 passed locally afterward. On Linux x64,
CPython 3.12.16 and packaging 26.4, a rebuild from the
[v0.1.0 tag](https://github.com/ingijy/wheel-deps-diff/releases/tag/v0.1.0)
matched the release wheel's SHA-256. Separate installs of that wheel and
the development build gave identical exit codes and byte-identical JSON
for the four earlier inputs and both runs of the new pair.

The eight offline cases with uv 0.13.15 reproduced the
[uv 0.13.13 results](https://github.com/ingijy/wheel-deps-diff/actions/runs/49350323459/job/151869530446).
The [published sample check](https://github.com/ingijy/wheel-deps-diff/actions/runs/49350323459/job/151869529841)
still covered 145 wheels across three releases. The earlier cancelled
macOS job was followed by a [passing arm64 run](https://github.com/ingijy/wheel-deps-diff/actions/runs/49350162238/job/151868934778).
The [Intel run](https://github.com/ingijy/wheel-deps-diff/actions/runs/49350652046/job/151870698113)
also verified a GRIB2 round trip with the corrected lock.

These are project-side checks assisted by OpenAI Codex. At the next
trial, check whether the reviewer identifies a supported target before
interpreting the sampled dependencies. Recheck [ecCodes #186](https://github.com/ecmwf/eccodes-python/pull/186)
and [#150](https://github.com/ecmwf/eccodes-python/issues/150) on 2026-12-18.

### 2026-12-15 · Two consumers of the same release

[ecCodes PR #186](https://github.com/ecmwf/eccodes-python/pull/186)
proposes the packaging change and an installed-wheel regression test.
Its release review notes link to the optional comparison. The PR
records the existing tox dependency conflict and the checks run separately.

In [atlite #506](https://github.com/PyPSA/atlite/issues/506#issuecomment-7708046095)
we reported why two fresh projects using the same Python 3.14.4 could
disagree. We also verified that the existing atlite dependency restored
the reader. This did not require another downstream patch.

The [offline experiment](study/README.md#why-two-maintainers-can-get-different-results)
now checks the consumer's Python range and the source of its wheels.
Both [uv versions](https://github.com/ingijy/wheel-deps-diff/actions/runs/49349869740/job/151867857458)
showed three missing runtimes across four cases before the fix and zero
after. Ask for both inputs when a report is hard to reproduce. These
checks and contributions used OpenAI Codex. Neither submission counts
as an independent trial.

### 2026-12-15 · Check before the Windows upload

The Windows release job can upload before the generic wheel exists. The
[trial guide](study/eccodes/preflight.md) uses a disposable generic build
from the same revision. In a [read-only workflow](https://github.com/ingijy/wheel-deps-diff/actions/runs/49346188143),
the checker distinguished the original and corrected pairs. The new
upstream regression test failed on the old Windows wheel and passed on
the corrected one. With the corrected lock, Wetterdienst read both DWD
reports. A [separate atlite control](https://github.com/ingijy/wheel-deps-diff/actions/runs/49347038890)
showed how a direct runtime dependency can hide the mismatch.

Keep the comparison optional. A release maintainer can try it without
modifying CI or uploading a wheel. We ran these trials on GitHub-hosted runners
with assistance from OpenAI Codex. Independent trial counts
are unchanged.

### 2026-12-14 · First trial checks and ecCodes follow-up

We shared the [native results and one-line build change in ecCodes #150](https://github.com/ecmwf/eccodes-python/issues/150#issuecomment-7702201613),
crediting [the existing proposal](https://github.com/ecmwf/eccodes-python/issues/150#issuecomment-7566752209).
The [copyable check](study/eccodes/headers.py) ran on [Ubuntu and Windows](https://github.com/ingijy/wheel-deps-diff/actions/runs/49307249388)
before installing this tool. It tests only the dependency header. The
[native installs](https://github.com/ingijy/wheel-deps-diff/actions/runs/49302877355)
check what actually loads. Review replies and upstream packaging on
2026-12-18. The comment counts as an upstream contribution only.

On `main`, exit 1 now explains when the sampled environments show no
active difference. [Reordered conditions](examples/marker-order) exercise
that message. A missing Linux dependency and a difference visible only
on Python 3.14 guard against overlooking a real problem. In separate
Linux environments with packaging 26.4, the published v0.1.0 wheel and
a fresh build returned identical JSON and exit codes for four inputs.

| Input | Exit | What to look for |
|---|---:|---|
| [Before](examples/before) | 1 | Linux loses the runtime. |
| [After](examples/after) | 0 | Both builds declare it. |
| [Marker order](examples/marker-order) | 1 | Only the order of the two conditions changes. |
| One file from the corrected pair | 2 | Comparison incomplete. |

The [CI trial](.github/workflows/check.yml) exercises all three Action
outcomes with `continue-on-error`. The next independent trial should
check whether the reviewer can decide when to test another target.
OpenAI Codex prepared the tests, changes and upstream comment.

### 2026-12-14 · Initial review

**Decision.** Leave trial runs non-blocking. One marker written in two
equivalent orders produced exit 1 with no active difference on the three
default profiles. The [plan](docs/maintenance-plan.md) records the input
and the next regression test. A clean comparison also needs an install
test because an intended runtime wheel might be unavailable.

**Checks.** [v0.1.0](https://github.com/ingijy/wheel-deps-diff/releases/tag/v0.1.0)
on Linux with CPython 3.12.16 and packaging 26.4 returned 1 for the
before example, 0 for the corrected pair and 2 for a single file. The
20 unit tests and the [offline uv reproduction](study/reproduce_uv.py)
passed. [All five baseline CI jobs](https://github.com/ingijy/wheel-deps-diff/actions/runs/49304132620)
passed on the pre-plan revision.

**Upstream evidence.** The [ecCodes study](study/eccodes/README.md)
reproduced a missing dependency on Linux. A one-line change to Windows
packaging fixed the declaration in our rebuilt pair. With a common PyPI
cutoff the corrected pair passed 183 upstream tests on Linux and 104 on
Windows, with seven Windows skips. A separate [live-index check](https://github.com/ingijy/wheel-deps-diff/actions/runs/49303585229)
required Linux x86-64 explicitly after a runtime release lacked a Linux
wheel in the initial lock. No upstream submission or endorsement is
implied. These experiments and this record were prepared with OpenAI Codex.

**Next.** Keep a reproducible marker-order case, recheck
[ecCodes #150](https://github.com/ecmwf/eccodes-python/issues/150) for
new evidence and verify whether the trial form yields a decision that
can inform an improvement. The first checkpoint is 2026-12-28.
