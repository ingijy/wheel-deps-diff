import hashlib
import io
import json
import tempfile
import unittest
import warnings
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from wheel_deps_diff.cli import main

HEADER = "Metadata-Version: 2.3\nName: My-lib\nVersion: 1.0\n"
WHEEL = "my_lib-1.0-py3-none-{}.whl"
EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class WheelTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.left = self.side("win_amd64")
        self.right = self.side("any")

    def side(self, tag, fields="", header=HEADER):
        path = self.folder / (WHEEL.format(tag) + ".metadata")
        path.write_text(header + fields + "\n", encoding="utf-8")
        return path

    def archive(self, members, tag="linux_x86_64"):
        path = self.folder / WHEEL.format(tag)
        with ZipFile(path, "w", ZIP_DEFLATED) as z, warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            for key, data in members:
                z.writestr(key, data)
        return path

    def call(self, code, *args, as_json=True):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = main((["--json"] if as_json else []) + [str(a) for a in args])
        self.assertEqual(rc, code, out.getvalue() + err.getvalue())
        if as_json:
            self.assertEqual(err.getvalue(), "")
            result = json.loads(out.getvalue())
            self.assertEqual(result["status"], ("match", "different", "error")[code])
            return result
        return out.getvalue() + err.getvalue()

    def test_order_names_extras_spacing_specifiers_and_duplicates(self):
        self.side("any", "Requires-Dist: foo_bar[b,a]>=1,<2\nRequires-Dist: A\n"
                  "Requires-Dist: A\nProvides-Extra: my_tests\n")
        self.side("win_amd64", "Provides-Extra: My-Tests\nRequires-Dist: a\n"
                  "Requires-Dist: Foo.Bar[A,B] (<2, >=1)\n")
        a = self.call(0, self.folder)
        self.assertEqual(a, self.call(0, self.right, self.left))
        self.assertEqual(a["common_requirements"], ["a", "foo-bar[a,b]<2,>=1"])

    def test_repair_uses_the_same_conditional_on_every_platform(self):
        field = "Requires-Dist: demo; sys_platform == 'linux'\n"
        self.side("any", field)
        result = self.call(1, self.folder)
        cases = {s["target"]: s["differs"] for s in result["scenarios"]}
        self.assertTrue(cases["linux-x64@3.12.0"])
        self.assertFalse(cases["windows-x64@3.12.0"])
        self.assertIn("demo", self.call(1, self.folder, as_json=False))
        self.side("win_amd64", field.replace("'", '"'))
        self.call(0, self.folder)

    def test_absent_from_examples_still_gates(self):
        self.side("any", 'Requires-Dist: demo; python_version >= "3.14"\n')
        self.assertFalse(any(s["differs"] for s in self.call(1, self.folder)["scenarios"]))
        self.assertIn("Exit 1", self.call(1, self.folder, as_json=False))
        args = ("--target", "linux-x64@3.14.1")
        self.assertTrue(self.call(1, *args, self.folder)["scenarios"][0]["differs"])
        self.assertNotIn("Exit 1", self.call(1, *args, self.folder, as_json=False))

    def test_reordered_conditions_keep_both_declarations_visible(self):
        example = EXAMPLES / "marker-order"
        report = self.call(1, example)
        self.assertEqual(report["schema"], 1)
        self.assertEqual(len(report["groups"]), 2)
        self.assertEqual([s["differs"] for s in report["scenarios"]], [False] * 3)
        output = self.call(1, example, as_json=False)
        for group in report["groups"]:
            [requirement] = group["distinct_requirements"]
            self.assertIn(requirement, output)
        self.assertIn("Exit 1", output)
        self.assertIn("no active difference", output)
        self.assertIn("--target", output)

    def test_missing_dependency_remains_visible_on_linux(self):
        example = EXAMPLES / "before"
        scenarios = self.call(1, example)["scenarios"]
        [linux] = [s for s in scenarios if s["differs"]]
        self.assertEqual(linux["target"], "linux-x64@3.12.0")
        self.assertEqual([g["distinct_active"] for g in linux["groups"]],
                         [[], ["runtime-demo==1.0"]])
        self.assertNotIn("no active difference", self.call(1, example, as_json=False))
        self.assertNotIn("Exit 1", self.call(0, EXAMPLES / "after", as_json=False))

    def test_excluded_python_can_hide_a_missing_runtime(self):
        floor = "Requires-Python: >=3.13\n"
        self.side("win_amd64", floor)
        self.side("any", floor + 'Requires-Dist: runtime-demo; python_version >= "3.13"\n')
        report = self.call(1, self.folder)
        for scenario in report["scenarios"]:
            self.assertFalse(scenario["differs"])
            self.assertFalse(any(g["python_allowed"] for g in scenario["groups"]))
        default = self.call(1, self.folder, as_json=False)
        self.assertNotIn("no difference", default)
        self.assertIn("Requires-Python", default)
        self.assertIn("--target", default)

        args = ("--target", "linux-x64@3.12.0", "--target", "linux-x64@3.13.0")
        old, new = self.call(1, self.folder, *args)["scenarios"]
        self.assertFalse(old["differs"])
        self.assertEqual([row["distinct_active"] for row in new["groups"]],
                         [["runtime-demo"], []])
        mixed = self.call(1, self.folder, *args, as_json=False)
        self.assertIn("linux-x64@3.12.0  excluded by Requires-Python", mixed)
        self.assertIn("linux-x64@3.13.0\n    G1  runtime-demo", mixed)

        # Keep hypothetical differences visible even outside the Python range.
        self.side("any", floor + "Requires-Dist: runtime-demo\n")
        self.assertIn("runtime-demo [Python excluded]", self.call(1, self.folder, as_json=False))

    def test_matching_declarations_do_not_guarantee_python_support(self):
        for tag in ("any", "win_amd64"):
            self.side(tag, "Requires-Python: >=3.13\n")
        output = self.call(0, self.folder, as_json=False)
        self.assertIn("MATCH", output)
        self.assertIn("Requires-Python", output)
        self.assertIn("--target", output)
        mixed = self.call(0, self.folder, "--target", "linux-x64@3.12.0",
                          "--target", "linux-x64@3.13.0", as_json=False)
        self.assertIn("linux-x64@3.12.0", mixed)
        self.assertNotIn("linux-x64@3.13.0", mixed)
        supported = self.call(0, self.folder, "--target", "linux-x64@3.13.0", as_json=False)
        self.assertNotIn("excluded", supported)

    def test_cross_platform_and_patch(self):
        self.side("any", "Requires-Dist: core; platform_machine == 'aarch64' and\n"
                  " python_full_version > '3.12.1'\n")
        data = self.call(1, "--target", "linux-arm64@3.12.2", "--target",
                         "linux-arm64@3.12.1", self.folder)
        self.assertEqual([s["differs"] for s in data["scenarios"]], [False, True])

    def test_requires_python_and_provided_extras(self):
        self.side("any", "Requires-Python: >=3.13\nProvides-Extra: plot\n")
        rows = self.call(1, self.folder, "--extra", "plot")["scenarios"][0]["groups"]
        self.assertFalse(rows[0]["python_allowed"])
        self.assertEqual(rows[1]["undeclared_extras"], ["plot"])

    def test_extra_and_base_are_both_included(self):
        self.side("any", "Provides-Extra: dev\nRequires-Dist: a; extra == 'dev'\n"
                  "Requires-Dist: b; extra == ''\n")
        data = self.call(1, "--extra", "DEV", self.folder)
        self.assertEqual(data["scenarios"][0]["groups"][0]["distinct_active"], ["a", "b"])
        self.call(2, "--extra", "typo", self.folder)

    def test_selected_extras_use_set_semantics(self):
        self.side("any", "Provides-Extra: dev\nProvides-Extra: docs\n"
                  "Requires-Dist: joined; extra == 'dev' and extra == 'docs'\n")
        self.side("win_amd64", "Provides-Extra: dev\nProvides-Extra: docs\n")
        report = self.call(1, "--extra", "dev", "--extra", "docs", self.folder)
        active = [group["distinct_active"] for group in report["scenarios"][0]["groups"]]
        self.assertIn(["joined"], active)

    def test_extra_operator_guard_uses_parsed_variable_identity(self):
        from packaging.markers import Marker
        from wheel_deps_diff.compare import _reject_unsupported_extra_operators
        from wheel_deps_diff.artifacts import InputError

        for marker in ['extra != "gpu"', '"gpu" != extra', 'extra in "gpu"']:
            with self.subTest(marker=marker):
                with self.assertRaises(InputError):
                    _reject_unsupported_extra_operators(Marker(marker))
        for marker in [
            'platform_system == "extra != value"',
            'platform_system == "extra == gpu"',
        ]:
            with self.subTest(marker=marker):
                _reject_unsupported_extra_operators(Marker(marker))

    def test_unsupported_negative_extra_markers_fail_closed(self):
        for marker in ['extra != "gpu"', '"gpu" != extra', 'extra in "gpu"']:
            with self.subTest(marker=marker):
                field = f"Provides-Extra: gpu\nRequires-Dist: optional; {marker}\n"
                self.side("any", field)
                self.side("win_amd64", field)
                self.call(2, "--extra", "gpu", self.folder)

    def test_extra_text_inside_other_marker_values_is_not_an_extra_operator(self):
        for marker in [
            'platform_system == "extra != value"',
            'platform_system == "extra == gpu"',
        ]:
            with self.subTest(marker=marker):
                field = f"Requires-Dist: optional; {marker}\n"
                self.side("any", field)
                self.side("win_amd64", field)
                self.call(0, self.folder)

    def test_three_groups_use_intersection(self):
        self.side("any", "Requires-Dist: a\nRequires-Dist: b\n")
        self.side("win_amd64", "Requires-Dist: a\n")
        self.side("linux_armv7l", "Requires-Dist: b\n")
        self.side("macosx_10_9_x86_64", "Requires-Dist: b\n")
        data = self.call(1, self.folder)
        self.assertEqual(data["common_requirements"], [])
        self.assertEqual([len(g["files"]) for g in data["groups"]], [2, 1, 1])
        self.assertEqual(data["groups"][0]["distinct_requirements"], ["b"])

    def test_archives_hash_only_metadata(self):
        data = HEADER.encode()
        file = self.archive([("my_lib-1.0.dist-info/METADATA", data), ("pkg/x", "unrelated")])
        group = self.call(0, self.left, file)["groups"][0]
        self.assertEqual(group["files"][0]["metadata_sha256"], hashlib.sha256(data).hexdigest())

    def test_body_does_not_add_headers(self):
        self.side("any", "\nRequires-Dist: never\n")
        self.call(0, self.folder)

    def test_malformed_headers(self):
        for bad in ["Name: second\n", "Requires-Dist: ???", "Requires-Python: >=bad",
                    "Requires-Dist:", "missing colon\nRequires-Dist: demo",
                    "Requires-Python: >1\nRequires-Python: >2", "Provides-Extra: ??"]:
            with self.subTest(bad=bad):
                self.side("any", bad)
                self.call(2, self.folder)

    def test_identity_and_missing_headers(self):
        for h in ["", HEADER.replace("My-lib", "wrong"), HEADER.replace("1.0", "1.1"),
                  HEADER.replace("Metadata-Version", "X-Metadata")]:
            self.side("any", header=h)
            self.call(2, self.folder)

    def test_rejects_url_without_echo(self):
        self.side("any", "Requires-Dist: name @ https://example.invalid/private-ref\n")
        for as_json in [True, False]:
            self.assertNotIn("private-ref", str(self.call(2, self.folder, as_json=as_json)))

    def test_incomplete_or_ambiguous_release(self):
        self.call(2, self.left)
        self.call(2, self.left, self.left)
        self.call(2, self.folder, "--target", "ubuntu@3.12")
        self.call(2, self.left, self.folder / "x.txt")
        self.call(2, self.folder, self.folder / "absent.whl")
        empty = self.folder / "empty"
        empty.mkdir()
        self.call(2, self.folder, empty)

    def test_rejects_mixed_release(self):
        for name, version in [("other", "1.0"), ("my_lib", "2.0")]:
            other = self.folder / f"{name}-{version}-py3-none-any.whl.metadata"
            other.write_text(HEADER.replace("My-lib", name).replace("1.0", version))
            self.call(2, self.left, other)

    def test_ambiguous_missing_or_corrupt_archives(self):
        meta = ("my_lib-1.0.dist-info/METADATA", HEADER)
        for entries in [[], [meta, meta], [("other-1.0.dist-info/METADATA", HEADER)]]:
            self.call(2, self.left, self.archive(entries))
        self.call(2, self.left, self.archive([meta], tag="win_amd64"))
        file = self.folder / WHEEL.format("linux_x86_64")
        file.write_bytes(b"bad")
        self.call(2, self.left, file)

    def test_read_limits_and_utf8(self):
        for data in [b"\xff", b"x" * (4 * 1024**2 + 1)]:
            self.right.write_bytes(data)
            self.call(2, self.folder)
            self.call(2, self.left, self.archive([("my_lib-1.0.dist-info/METADATA", data)]))
