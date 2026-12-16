"""Group equal declarations, then compare their effects under identical markers."""

from __future__ import annotations

import re
from collections import defaultdict

from packaging.markers import UndefinedComparison, UndefinedEnvironmentName
from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name

from .artifacts import Artifact, InputError

# Explicit samples keep marker evaluation independent of the runner.
PROFILES = {
    "linux-x64": ("Linux", "linux", "x86_64", "6.1.0", "#1 SMP"),
    "linux-arm64": ("Linux", "linux", "aarch64", "6.1.0", "#1 SMP"),
    "windows-x64": ("Windows", "win32", "AMD64", "10", "10.0.19045"),
    "macos-arm64": ("Darwin", "darwin", "arm64", "23.0.0", "Darwin Kernel Version 23.0.0"),
}
DEFAULT_TARGETS = ("linux-x64@3.12.0", "windows-x64@3.12.0", "macos-arm64@3.12.0")


def environment(target: str) -> dict[str, str]:
    profile, _, version = target.partition("@")
    if profile not in PROFILES or not re.fullmatch(r"3\.[0-9]{1,2}\.[0-9]{1,3}", version):
        raise InputError("expected PROFILE@3.MINOR.PATCH, e.g. linux-arm64@3.12.8")
    system, platform, machine, release, build = PROFILES[profile]
    return {
        "implementation_name": "cpython",
        "implementation_version": version,
        "os_name": "nt" if platform == "win32" else "posix",
        "platform_machine": machine,
        "platform_release": release,
        "platform_system": system,
        "platform_version": build,
        "platform_python_implementation": "CPython",
        "python_full_version": version,
        "python_version": version.rsplit(".", 1)[0],
        "sys_platform": platform,
    }


def _reject_unsupported_extra_operators(marker: object) -> None:
    if marker is None:
        return

    # Tokenize the rendered marker while skipping quoted strings. A regex over
    # the whole expression can mistake text such as "extra != value" inside a
    # platform value for an actual comparison against the extra variable.
    expression = str(marker)
    tokens: list[tuple[str, str]] = []
    index = 0
    operators = ("===", "~=", "==", "!=", "<=", ">=", "<", ">")
    while index < len(expression):
        char = expression[index]
        if char in ("'", '"'):
            quote = char
            index += 1
            while index < len(expression):
                if expression[index] == "\\\\":
                    index += 2
                elif expression[index] == quote:
                    index += 1
                    break
                else:
                    index += 1
            continue
        if char.isspace():
            index += 1
            continue
        if char.isalpha() or char == "_":
            match = re.match(r"[A-Za-z_][A-Za-z0-9_]*", expression[index:])
            assert match is not None
            word = match.group(0).lower()
            tokens.append(("word", word))
            index += len(match.group(0))
            continue
        operator = next((op for op in operators if expression.startswith(op, index)), None)
        if operator is not None:
            tokens.append(("operator", operator))
            index += len(operator)
            continue
        index += 1

    for position, (kind, value) in enumerate(tokens):
        if kind != "word" or value != "extra":
            continue
        adjacent: list[str] = []
        if position > 0:
            previous = tokens[position - 1]
            if previous[0] == "operator":
                adjacent.append(previous[1])
            elif position > 1 and tokens[position - 2:position] == [
                ("word", "not"), ("word", "in")
            ]:
                adjacent.append("not in")
            elif previous == ("word", "in"):
                adjacent.append("in")
        if position + 1 < len(tokens):
            following = tokens[position + 1]
            if following[0] == "operator":
                adjacent.append(following[1])
            elif following == ("word", "in"):
                adjacent.append("in")
            elif tokens[position + 1:position + 3] == [
                ("word", "not"), ("word", "in")
            ]:
                adjacent.append("not in")
        if any(operator != "==" for operator in adjacent):
            raise InputError(
                "unsupported extra marker operator; only the == operator is supported for extra"
            )


def active(item: Artifact, env: dict[str, str], extras: list[str]) -> set[str]:
    result = set()
    for declaration in item.dependencies:
        req = Requirement(declaration)
        try:
            if req.marker is None:
                applies = True
            else:
                _reject_unsupported_extra_operators(req.marker)
                # Base metadata may use the legacy extra == "" spelling.
                # Selected extras are evaluated as a set, not as unrelated
                # scalar contexts, so conjunctions across requested extras work.
                base_applies = req.marker.evaluate({**env, "extra": ""})
                extras_apply = bool(extras) and req.marker.evaluate(
                    {**env, "extra": frozenset(extras)}
                )
                applies = base_applies or extras_apply
        except (UndefinedComparison, UndefinedEnvironmentName, KeyError, ValueError) as exc:
            raise InputError(f"cannot evaluate a marker ({type(exc).__name__})") from None
        if applies:
            req.marker = None
            result.add(str(req))
    return result


def compare(artifacts: list[Artifact], targets: list[str], extras: list[str]) -> dict:
    try:
        extras = sorted({canonicalize_name(extra, validate=True) for extra in extras})
    except ValueError:
        raise InputError("invalid extra name") from None
    provided = set().union(*(a.extras for a in artifacts))
    if set(extras) - provided:
        raise InputError("a requested extra is absent from all wheels")

    buckets = defaultdict(list)
    for a in artifacts:
        buckets[(a.python, a.extras, a.dependencies)].append(a)
    groups = sorted(buckets.values(), key=lambda g: (-len(g), g[0].filename))
    samples = [group[0] for group in groups]
    common = set.intersection(*(set(a.dependencies) for a in samples))
    details = []
    for number, group in enumerate(groups, 1):
        a = group[0]
        details.append({
            "id": number,
            "files": [{"name": f.filename, "metadata_sha256": f.sha256} for f in group],
            "requires_python": a.python,
            "provides_extra": list(a.extras),
            "distinct_requirements": sorted(set(a.dependencies) - common),
        })

    scenarios = []
    for target in sorted(set(targets or DEFAULT_TARGETS)):
        env = environment(target)
        enabled = [active(a, env, extras) for a in samples]
        shared = set.intersection(*enabled)
        allowed = [SpecifierSet(a.python).contains(env["python_full_version"]) for a in samples]
        rows = [
            {"group": i, "python_allowed": ok, "distinct_active": sorted(reqs - shared),
             "undeclared_extras": sorted(set(extras) - set(a.extras))}
            for i, (a, reqs, ok) in enumerate(zip(samples, enabled, allowed), 1)
        ]
        differs = any(row["distinct_active"] or row["undeclared_extras"] for row in rows)
        scenarios.append({"target": target, "differs": differs or len(set(allowed)) > 1,
                          "groups": rows})
    return {
        "schema": 1, "project": samples[0].name, "version": str(samples[0].version),
        "status": "different" if len(groups) > 1 else "match",
        "wheel_count": len(artifacts), "common_requirements": sorted(common),
        "groups": details, "extras": extras, "scenarios": scenarios,
    }
