"""Exercise the study with the CLI's sidecar names and PyPI's wheel names."""

import hashlib
import io
import json
import subprocess
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

from study import pypi_pillow_trial as trial
from wheel_deps_diff.cli import main

BASE = b"Metadata-Version: 2.3\nName: pillow\nVersion: 13.0.0\nSummary: A\n\n"


class PillowTrialTests(unittest.TestCase):
    def compare(self, first, second, *, tamper=False):
        files, responses = [], {}
        for tag, raw in [("win32", first), ("win_amd64", first), ("linux_x86_64", second)]:
            name = f"pillow-13.0.0-cp312-cp312-{tag}.whl"
            url = "https://files.pythonhosted.org/packages/ab/" + name
            digest = hashlib.sha256(raw).hexdigest()
            files.append({"filename": name, "url": url, "core-metadata": {"sha256": digest}})
            responses[url + ".metadata"] = raw

        def fetch(host, path, limit):
            if host == "pypi.org":
                return json.dumps({"name": "pillow", "files": files}).encode()
            return responses["https://" + host + path]

        report = io.StringIO()
        with patch("wheel_deps_diff.index._fetch", side_effect=fetch), redirect_stdout(report):
            self.assertEqual(main(["--pypi", "pillow==13.0.0", "--json"]), 0)
        process = subprocess.CompletedProcess([], 0, report.getvalue(), "")
        responses["https://pypi.org/pypi/pillow/13.0.0/json"] = json.dumps({"urls": files}).encode()
        if tamper:
            # Even a newline-only change in transit must fail raw verification.
            responses[files[0]["url"] + ".metadata"] = first.replace(b"\n", b"\r\n")

        def open_response(request, timeout):
            return io.BytesIO(responses[request.full_url])

        output = io.StringIO()
        with patch.object(trial.subprocess, "run", return_value=process), \
             patch.object(trial, "urlopen", side_effect=open_response) as opened, \
             redirect_stdout(output):
            self.assertEqual(trial.main(), 0)
        self.assertEqual(opened.call_count, 0 if first == second else 3)
        result = json.loads(output.getvalue())
        self.assertEqual(result["metadata_groups"], 1)
        return result

    def test_incomplete_comparison_keeps_cli_diagnostics(self):
        for response, reason in [(TimeoutError(), "cannot read pypi.org (TimeoutError)"),
                                 (b"{}", "invalid PyPI index data"),
                                 (b'{"name":"pillow","files":[]}', "found 0")]:
            with self.subTest(reason=reason):
                report = io.StringIO()
                with patch("wheel_deps_diff.index.HTTPSConnection") as connect, redirect_stdout(report):
                    reply = connect.return_value.getresponse.return_value
                    reply.status = 200
                    reply.read.side_effect = [response]
                    self.assertEqual(main(["--pypi", "pillow==13.0.0", "--json"]), 2)
                self.assertIn(reason, json.loads(report.getvalue())["error"])
                process = subprocess.CompletedProcess([], 2, report.getvalue(), "warning\n")
                out, err = io.StringIO(), io.StringIO()
                with patch.object(trial.subprocess, "run", return_value=process), \
                     patch.object(trial, "urlopen") as opened, redirect_stdout(out), redirect_stderr(err):
                    self.assertEqual(trial.main(), 2)
                opened.assert_not_called()
                self.assertEqual(out.getvalue(), "")
                self.assertIn("warning", err.getvalue())
                self.assertIn(reason, err.getvalue())

    def test_representative_metadata_uses_the_wheel_url(self):
        result = self.compare(BASE, BASE.replace(b"Summary: A", b"Summary: B"))
        self.assertEqual(sorted(result["digest_file_counts"].values()), [1, 2])
        differences = result["representative_sidecar_header_differences"]
        self.assertEqual(list(differences), ["Summary"])
        self.assertEqual(sorted(differences["Summary"].values()), [["A"], ["B"]])

        self.assertIs(result["equal_after_crlf_to_lf"], False)

    def test_verify_raw_bytes_before_normalizing(self):
        with self.assertRaisesRegex(ValueError, "digest disagrees"):
            self.compare(BASE, BASE + b"description\n", tamper=True)

    def test_line_endings_can_explain_the_entire_difference(self):
        lf = BASE + b"description\n"
        crlf = lf.replace(b"\n", b"\r\n")
        result = self.compare(lf, crlf)
        self.assertEqual(result["representative_sidecar_header_differences"], {})
        self.assertIs(result["equal_after_crlf_to_lf"], True)
        stats = result["representative_line_endings"]
        self.assertEqual(stats[hashlib.sha256(lf).hexdigest()],
                         {"bytes": len(lf), "lf": 6, "crlf": 0, "bare_cr": 0})
        self.assertEqual(stats[hashlib.sha256(crlf).hexdigest()],
                         {"bytes": len(lf) + 6, "lf": 0, "crlf": 6, "bare_cr": 0})

    def test_equal_headers_do_not_hide_different_descriptions(self):
        for tail in (b"other\n", b"description", b"description\r", b"description \n"):
            with self.subTest(tail=tail):
                result = self.compare(BASE + b"description\n", BASE + tail)
                self.assertEqual(result["representative_sidecar_header_differences"], {})
                self.assertIs(result["equal_after_crlf_to_lf"], False)

    def test_one_digest_needs_no_second_fetch_or_comparison(self):
        result = self.compare(BASE, BASE)
        self.assertEqual(result["representative_line_endings"], {})
        self.assertIsNone(result["equal_after_crlf_to_lf"])
