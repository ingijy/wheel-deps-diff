"""Read one release from local wheel archives or index metadata sidecars."""

from __future__ import annotations

import hashlib
import re
import zlib
from dataclasses import dataclass
from email.parser import Parser
from email.policy import compat32
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name, parse_wheel_filename
from packaging.version import Version

MAX_METADATA = 4 * 1024 * 1024
SUFFIXES = (".whl", ".whl.metadata")


class InputError(ValueError):
    """An input cannot be compared reliably."""


@dataclass(frozen=True)
class Artifact:
    filename: str
    sha256: str
    name: str
    version: Version
    python: str
    extras: tuple[str, ...]
    dependencies: tuple[str, ...]


def _read(path: Path, wheel: str) -> bytes:
    if path.name.endswith(".metadata"):
        with path.open("rb") as stream:
            raw = stream.read(MAX_METADATA + 1)
    else:
        with ZipFile(path) as archive:
            members = [item for item in archive.infolist()
                       if re.fullmatch(r"[^/]+\.dist-info/METADATA", item.filename)]
            if len(members) != 1:
                raise InputError("expected exactly one top-level .dist-info/METADATA")
            dist_info = members[0].filename.split("/")[0]
            expected = "-".join(wheel.split("-")[:2]) + ".dist-info"
            if dist_info != expected:
                raise InputError(".dist-info directory does not match wheel filename")
            with archive.open(members[0]) as stream:
                raw = stream.read(MAX_METADATA + 1)
    if len(raw) > MAX_METADATA:
        raise InputError("METADATA exceeds 4 MiB")
    return raw


def _dependency(value: str) -> str:
    req = Requirement(value)
    if req.url is not None:
        raise InputError("direct URL dependencies are unsupported")
    req.name = canonicalize_name(req.name)
    req.extras = {canonicalize_name(extra) for extra in req.extras}
    return str(req)


def read_artifact(path: Path) -> Artifact:
    wheel = path.name.removesuffix(".metadata")
    try:
        name, version, _, _ = parse_wheel_filename(wheel)
        raw = _read(path, wheel)
        message = Parser(policy=compat32).parsestr(raw.decode("utf-8"), headersonly=True)
        if message.defects:
            raise InputError("malformed METADATA headers")

        def values(key: str) -> list[str]:
            entries = [re.sub(r"\r?\n[ \t]+", " ", v).strip()
                       for v in message.get_all(key, [])]
            if any(not v or not v.isprintable() for v in entries):
                raise InputError(f"empty or invalid {key} header")
            return entries

        def single(key: str, optional: bool = False) -> str:
            fields = values(key)
            if not fields and optional:
                return ""
            if len(fields) != 1:
                raise InputError(f"expected one {key} header")
            return fields[0]

        if not re.fullmatch(r"[12]\.\d+", single("Metadata-Version")):
            raise InputError("unsupported Metadata-Version")
        if canonicalize_name(single("Name"), validate=True) != name:
            raise InputError("Name disagrees with wheel filename")
        if Version(single("Version")) != version:
            raise InputError("Version disagrees with wheel filename")
        python = str(SpecifierSet(single("Requires-Python", optional=True)))
        extras = {canonicalize_name(v, validate=True) for v in values("Provides-Extra")}
        deps = {_dependency(v) for v in values("Requires-Dist")}
        return Artifact(path.name, hashlib.sha256(raw).hexdigest(), name, version,
                        python, tuple(sorted(extras)), tuple(sorted(deps)))
    except InputError as exc:
        raise InputError(f"{ascii(path.name)}: {exc}") from None
    except (BadZipFile, EOFError, OSError, RuntimeError, ValueError, zlib.error) as exc:
        # Some parser exceptions include the full field, possibly a private URL.
        raise InputError(f"{ascii(path.name)}: invalid wheel or metadata "
                         f"({type(exc).__name__})") from None


def read_release(paths: list[Path]) -> list[Artifact]:
    files: list[Path] = []
    for path in paths:
        if path.is_dir():
            entries = [p for p in path.iterdir() if p.name.endswith(SUFFIXES)]
            if not entries:
                raise InputError(f"no wheel files in {ascii(path.name)}")
            files.extend(entries)
        elif path.name.endswith(SUFFIXES):
            files.append(path)
        else:
            raise InputError("expected .whl, .whl.metadata or a directory")
    if len(files) < 2:
        raise InputError("need at least two distinct wheels of one release")
    seen = set()
    artifacts = []
    for path in sorted(files, key=lambda p: p.name):
        if not path.is_file() or path.is_symlink():
            raise InputError("expected regular files")
        wheel = path.name.removesuffix(".metadata")
        if wheel in seen:
            raise InputError(f"duplicate wheel: {ascii(wheel)}")
        seen.add(wheel)
        item = read_artifact(path)
        if artifacts and (item.name, item.version) != (artifacts[0].name, artifacts[0].version):
            raise InputError("mixed projects or versions, check one release at a time")
        artifacts.append(item)
    return artifacts
