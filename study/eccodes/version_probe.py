"""Probe real ecCodes Python-binding / native-library version combinations.

This is exploratory evidence, not a compatibility guarantee. It installs no
system libraries and reports the Python distribution version separately from
the loaded native ecCodes API version.
"""
from __future__ import annotations

import json
import os
import sys
from importlib.metadata import version


def main() -> int:
    result = {
        "python": sys.version.split()[0],
        "eccodes_distribution": version("eccodes"),
        "eccodeslib_distribution": version("eccodeslib"),
        "runtime_api_version": None,
        "runtime_version_info": None,
        "round_trip": "not_run",
        "failure_type": None,
    }

    try:
        import eccodes
        from gribapi import bindings

        result["runtime_api_version"] = eccodes.codes_get_api_version()
        result["runtime_version_info"] = list(eccodes.codes_get_version_info())
        checks = {}
        for product, sample, expected_edition in (
            ("GRIB2", "GRIB2", 2),
            ("BUFR4", "BUFR4", 4),
        ):
            handle = None
            reopened = None
            try:
                if product == "GRIB2":
                    handle = eccodes.codes_grib_new_from_samples(sample)
                else:
                    handle = eccodes.codes_bufr_new_from_samples(sample)
                if eccodes.codes_get(handle, "edition") != expected_edition:
                    raise AssertionError(f"{product} sample reported the wrong edition")
                if product == "GRIB2":
                    eccodes.codes_set(handle, "centre", "ecmf")
                    if eccodes.codes_get(handle, "centre") != "ecmf":
                        raise AssertionError("GRIB2 centre setter/getter mismatch")
                message = eccodes.codes_get_message(handle)
                reopened = eccodes.codes_new_from_message(message)
                if eccodes.codes_get(reopened, "edition") != expected_edition:
                    raise AssertionError(f"reopened {product} message has the wrong edition")
                if product == "GRIB2" and eccodes.codes_get(reopened, "centre") != "ecmf":
                    raise AssertionError("reopened GRIB2 message lost the centre value")
                checks[product] = "passed"
            except Exception as exc:
                checks[product] = "failed:" + type(exc).__name__
            finally:
                if reopened is not None:
                    eccodes.codes_release(reopened)
                if handle is not None:
                    eccodes.codes_release(handle)

        result["product_checks"] = checks
        result["round_trip"] = "passed" if all(v == "passed" for v in checks.values()) else "failed"
        result["native_library_path"] = str(bindings.library_path)
    except Exception as exc:
        result["round_trip"] = "failed"
        result["failure_type"] = type(exc).__name__

    rendered = json.dumps(result, sort_keys=True, indent=2)
    print(rendered)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write("ecCodes compatibility probe\n\n")
            handle.write(rendered + "\n")
    # A failed compatibility probe is an observed outcome, not a broken
    # research harness. Installation failures remain CI failures.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
