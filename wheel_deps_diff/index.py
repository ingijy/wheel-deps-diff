"""Explicit, hash-checked public PyPI lookup. Local mode does not call this."""

from __future__ import annotations

import hashlib
import json
import re
import tempfile
from http.client import HTTPSConnection, HTTPException
from pathlib import Path
from urllib.parse import unquote, urlsplit

from packaging.utils import canonicalize_name
from packaging.version import InvalidVersion, Version

from .artifacts import MAX_METADATA, Artifact, InputError, read_release

MAX_INDEX = 32 * 1024**2
MAX_WHEELS = 128


def _fetch(host: str, path: str, limit: int) -> bytes:
    conn = HTTPSConnection(host, timeout=30)
    try:
        headers = {"User-Agent": "wheel-deps-diff/0.1 (metadata consistency check)"}
        if host == "pypi.org":
            headers["Accept"] = "application/vnd.pypi.simple.v1+json"
        conn.request("GET", path, headers=headers)
        response = conn.getresponse()
        if response.status != 200:
            raise InputError(f"{host} returned HTTP {response.status}")
        content = response.read(limit + 1)
        if len(content) > limit:
            raise InputError("index or metadata response exceeded its size limit")
        return content
    except (HTTPException, OSError) as exc:
        raise InputError(f"cannot read {host} ({type(exc).__name__})") from None
    finally:
        conn.close()


def _select(index: dict, project: str, version: Version) -> list[tuple]:
    selected = []
    seen = set()
    if canonicalize_name(index["name"]) != project:
        raise InputError("unexpected project in PyPI response")
    for item in index["files"]:
        filename = item["filename"]
        if not filename.endswith(".whl"):
            continue
        try:
            if Version(filename.split("-")[1]) != version:
                continue
        except (InvalidVersion, IndexError):
            continue  # Legacy filenames in unrelated releases.
        if not re.fullmatch(r"[a-zA-Z0-9_.!+-]+", filename):
            raise InputError("unsupported wheel filename in index")
        key = filename.casefold()
        if key in seen or canonicalize_name(filename.split("-")[0]) != project:
            raise InputError("ambiguous wheel identity in index")
        seen.add(key)
        parts = urlsplit(item["url"])
        if (parts.scheme != "https" or parts.netloc != "files.pythonhosted.org"
                or not parts.path.startswith("/packages/") or parts.query or parts.fragment
                or unquote(parts.path.rsplit("/", 1)[-1]) != filename):
            raise InputError("unexpected PyPI file URL")
        hashes = item.get("core-metadata", item.get("dist-info-metadata"))
        sha = hashes.get("sha256") if isinstance(hashes, dict) else None
        if not isinstance(sha, str) or not re.fullmatch(r"[a-f0-9]{64}", sha):
            raise InputError(f"missing metadata SHA-256 for {filename}")
        yanked = item.get("yanked", False) is not False
        selected.append((filename, parts.path + ".metadata", sha, yanked))
    if not 2 <= len(selected) <= MAX_WHEELS:
        raise InputError(f"expected 2 to {MAX_WHEELS} wheels, found {len(selected)}")
    return sorted(selected)


def from_pypi(pin: str) -> tuple[list[Artifact], dict]:
    name, _, value = pin.partition("==")
    try:
        project = canonicalize_name(name, validate=True)
        version = Version(value)
    except ValueError:
        raise InputError("specify a public release as NAME==VERSION") from None
    index = _fetch("pypi.org", f"/simple/{project}/", MAX_INDEX)
    try:
        rows = _select(json.loads(index), project, version)
    except InputError:
        raise
    except (AttributeError, KeyError, TypeError, ValueError):
        raise InputError("invalid PyPI index data") from None

    # Files sharing a published digest only need one verified metadata response.
    cache = {}
    with tempfile.TemporaryDirectory() as folder:
        for filename, path, sha, _ in rows:
            if sha not in cache:
                raw = _fetch("files.pythonhosted.org", path, MAX_METADATA)
                if hashlib.sha256(raw).hexdigest() != sha:
                    raise InputError(f"metadata digest mismatch for {filename}")
                cache[sha] = raw
            (Path(folder) / (filename + ".metadata")).write_bytes(cache[sha])
        artifacts = read_release([Path(folder)])
    return artifacts, {
        "name": "PyPI", "verified_metadata_payloads": len(cache),
        "yanked_wheels": [name for name, _, _, yanked in rows if yanked],
    }
