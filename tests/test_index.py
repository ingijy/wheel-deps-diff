import hashlib
import json
import unittest
from unittest.mock import patch

from wheel_deps_diff.artifacts import InputError
from wheel_deps_diff.index import from_pypi

PAYLOAD = b"Metadata-Version: 2.3\nName: public-demo\nVersion: 1.0\n\n"
DIGEST = hashlib.sha256(PAYLOAD).hexdigest()


def item(tag, version="1.0", digest=DIGEST):
    filename = f"public_demo-{version}-py3-none-{tag}.whl"
    return {"filename": filename, "core-metadata": {"sha256": digest},
            "url": "https://files.pythonhosted.org/packages/ab/" + filename}


class IndexTests(unittest.TestCase):
    def run_index(self, items, *payloads):
        index = json.dumps({"name": "public_demo", "files": items}).encode()
        with patch("wheel_deps_diff.index._fetch", side_effect=[index, *payloads]) as fetch:
            result = from_pypi("Public.Demo==1.0")
        self.assertEqual(fetch.call_args_list[0].args[:2], ("pypi.org", "/simple/public-demo/"))
        self.assertEqual(fetch.call_count, len(payloads) + 1)
        return result

    def test_filters_versions_and_reuses_identical_digests(self):
        a, b = item("any"), item("win_amd64")
        b["dist-info-metadata"] = b.pop("core-metadata")
        b["yanked"] = ""
        files, info = self.run_index([a, b, item("any", "2")], PAYLOAD)
        self.assertEqual(len(files), 2)
        self.assertEqual(info["verified_metadata_payloads"], 1)
        self.assertEqual(info["yanked_wheels"], [b["filename"]])

    def test_detects_distinct_payloads(self):
        raw = PAYLOAD[:-1] + b"Requires-Dist: dependency\n\n"
        files, info = self.run_index([item("any"), item("win", digest=hashlib.sha256(raw).hexdigest())],
                                     PAYLOAD, raw)
        self.assertNotEqual(files[0].dependencies, files[1].dependencies)
        self.assertEqual(info["verified_metadata_payloads"], 2)

    def test_fails_on_partial_evidence(self):
        for item_b in [item("any"), dict(item("win"), url="https://example.org/foo"),
                       dict(item("win"), **{"core-metadata": True}), item("win", version="2")]:
            with self.assertRaises(InputError):
                self.run_index([item("any"), item_b])
        with self.assertRaisesRegex(InputError, "digest mismatch"):
            self.run_index([item("any"), item("win")], b"mismatch")

    def test_requires_exact_public_pin(self):
        with patch("wheel_deps_diff.index._fetch") as fetch:
            for bad in ("private", "foo>=2", "https://example.org/==1", "a==1.*", "../foo==2"):
                with self.assertRaises(InputError):
                    from_pypi(bad)
            fetch.assert_not_called()
