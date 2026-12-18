"""Exercise the study with the CLI's sidecar names and PyPI's wheel names."""

import hashlib
import io
import json
import subprocess
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from study import pypi_pillow_trial as trial
from wheel_deps_diff.cli import main


class PillowTrialTests(unittest.TestCase):
    def test_representative_metadata_uses_the_wheel_url(self):
        files, responses = [], {}
        for tag, label in [("win32", "A"), ("win_amd64", "A"), ("linux_x86_64", "B")]:
            name = f"pillow-13.0.0-cp312-cp312-{tag}.whl"
            url = "https://files.pythonhosted.org/packages/ab/" + name
            raw = ("Metadata-Version: 2.3\nName: pillow\nVersion: 13.0.0\n"
                   f"Summary: {label}\n\n").encode()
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

        def open_response(request, timeout):
            return io.BytesIO(responses[request.full_url])

        output = io.StringIO()
        with patch.object(trial.subprocess, "run", return_value=process), \
             patch.object(trial, "urlopen", side_effect=open_response) as opened, \
             redirect_stdout(output):
            self.assertEqual(trial.main(), 0)
        self.assertEqual(opened.call_count, 3)
        result = json.loads(output.getvalue())
        self.assertEqual(result["metadata_groups"], 1)
        self.assertEqual(sorted(result["digest_file_counts"].values()), [1, 2])
        differences = result["representative_sidecar_header_differences"]
        self.assertEqual(list(differences), ["Summary"])
        self.assertEqual(sorted(differences["Summary"].values()), [["A"], ["B"]])

        responses[files[0]["url"] + ".metadata"] += b"changed"
        with patch.object(trial.subprocess, "run", return_value=process), \
             patch.object(trial, "urlopen", side_effect=open_response), \
             self.assertRaisesRegex(ValueError, "digest disagrees"):
            trial.main()
