"""Command-line interface for wheel-deps-diff."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .artifacts import InputError, read_release
from .compare import PROFILES, compare
from .index import from_pypi


def describe(report: dict) -> str:
    n = report["wheel_count"]
    groups = report["groups"]
    lines = [
        f'{report["project"]} {report["version"]} | {n} wheels | '
        f'{len(groups)} metadata group(s) | {report["status"].upper()}'
    ]
    if "source" in report:
        info = report["source"]
        lines.append(f'PyPI | {info["verified_metadata_payloads"]} distinct metadata digests '
                     f'verified | {len(info["yanked_wheels"])} yanked wheel(s) included')
    scenarios = report["scenarios"]
    excluded = {
        s["target"] for s in scenarios if not any(row["python_allowed"] for row in s["groups"])
    }
    if len(groups) == 1:
        if excluded:
            lines.append("Targets excluded by Requires-Python: " + ", ".join(sorted(excluded)))
            lines.append("Use --target with a supported Python version.")
        return "\n".join(lines)
    lines.append("Only requirements outside the intersection are shown.")
    for g in groups:
        names = [f["name"] for f in g["files"]]
        more = f" (+{len(names) - 3} more)" if len(names) > 3 else ""
        lines.append(f'  G{g["id"]}  ' + ", ".join(names[:3]) + more)
        lines.append(f'      Python {g["requires_python"] or "*"}   '
                     f'Extras {", ".join(g["provides_extra"]) or "-"}')
        lines.extend("      " + dep for dep in g["distinct_requirements"])
    lines.append("Active differences under the same markers "
                 f'(extras: {", ".join(report["extras"]) or "none"}):')
    for scenario in scenarios:
        target = scenario["target"]
        if not scenario["differs"]:
            label = "excluded by Requires-Python" if target in excluded else "no difference"
            lines.append(f"  {target}  {label}")
            continue
        lines.append(f"  {target}")
        for row in scenario["groups"]:
            value = ", ".join(row["distinct_active"]) or "-"
            if not row["python_allowed"]:
                value += " [Python excluded]"
            if row["undeclared_extras"]:
                value += " [undeclared extras: " + ", ".join(row["undeclared_extras"]) + "]"
            lines.append(f'    G{row["group"]}  {value}')
    if len(excluded) == len(scenarios):
        lines.append("Exit 1 reports different declarations. "
                     "Use --target with a supported Python version.")
    elif not any(s["differs"] for s in scenarios):
        lines.append("Exit 1 reports different declarations. "
                     "The selected targets show no active difference.")
        lines.append("Review the conditions and try --target or --extra for your build.")
    lines.append("These are marker scenarios. Check wheel selection separately.")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="wheel-deps-diff",
        description="Compare two or more wheels of the same Python release.",
        allow_abbrev=False,
    )
    parser.add_argument("paths", nargs="*", type=Path,
                        help="wheel, .whl.metadata sidecar or directory (flat)")
    parser.add_argument("--pypi", metavar="NAME==VERSION",
                        help="query one public PyPI release instead of local files")
    parser.add_argument("--json", action="store_true", help="emit JSON including metadata hashes")
    parser.add_argument("--target", action="append", default=[], metavar="PROFILE@3.X.Y",
                        help="repeat to replace default CPython samples: " + ", ".join(PROFILES))
    parser.add_argument("--extra", action="append", default=[], help="include an extra (repeatable)")
    args = parser.parse_args(argv)
    try:
        if args.pypi is not None:
            if args.paths:
                raise InputError("choose local files or --pypi")
            artifacts, source = from_pypi(args.pypi)
            report = compare(artifacts, args.target, args.extra)
            report["source"] = source
        else:
            report = compare(read_release(args.paths), args.target, args.extra)
    except (InputError, OSError, RecursionError, OverflowError) as exc:
        message = str(exc) if isinstance(exc, InputError) else type(exc).__name__
        if args.json:
            print(json.dumps({"schema": 1, "status": "error", "error": message}))
        else:
            print("wheel-deps-diff: " + message, file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, sort_keys=True) if args.json else describe(report))
    return int(report["status"] == "different")
