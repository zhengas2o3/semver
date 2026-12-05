"""End-to-end tests for the semver CLI (``python -m semver``)."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run_cli(*args, stdin=None):
    """Run the CLI as a subprocess; return the CompletedProcess."""
    return subprocess.run(
        [sys.executable, "-m", "semver", *args],
        cwd=ROOT,
        input=stdin,
        text=True,
        capture_output=True,
    )


class TestParseCommand(unittest.TestCase):
    def test_parse_human_output(self):
        result = run_cli("parse", "1.2.3-alpha.1+build.5")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("1.2.3-alpha.1+build.5", result.stdout)
        self.assertIn("major:      1", result.stdout)
        self.assertIn("minor:      2", result.stdout)
        self.assertIn("patch:      3", result.stdout)
        self.assertIn("prerelease: alpha.1", result.stdout)
        self.assertIn("build:      build.5", result.stdout)

    def test_parse_json_output(self):
        result = run_cli("parse", "1.2.3-alpha.1+build.5", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(
            payload,
            {
                "version": "1.2.3-alpha.1+build.5",
                "major": 1,
                "minor": 2,
                "patch": 3,
                "prerelease": "alpha.1",
                "build": "build.5",
                "is_prerelease": True,
            },
        )

    def test_parse_invalid_exits_2(self):
        result = run_cli("parse", "01.2.3")
        self.assertEqual(result.returncode, 2)
        self.assertIn("leading zeros", result.stderr)
        self.assertIn("semver: error:", result.stderr)

    def test_parse_release_has_null_fields_in_json(self):
        payload = json.loads(run_cli("parse", "1.2.3", "--json").stdout)
        self.assertIsNone(payload["prerelease"])
        self.assertIsNone(payload["build"])
        self.assertFalse(payload["is_prerelease"])


class TestCompareCommand(unittest.TestCase):
    def test_compare_prints_minus_one_and_exits_1(self):
        result = run_cli("compare", "1.0.0-alpha", "1.0.0")
        self.assertEqual(result.stdout.strip(), "-1")
        self.assertEqual(result.returncode, 1)

    def test_compare_equal_exits_0(self):
        result = run_cli("compare", "1.0.0+build1", "1.0.0+build2")
        self.assertEqual(result.stdout.strip(), "0")
        self.assertEqual(result.returncode, 0)

    def test_compare_greater(self):
        result = run_cli("compare", "2.0.0", "1.0.0")
        self.assertEqual(result.stdout.strip(), "1")
        self.assertEqual(result.returncode, 1)

    def test_compare_json(self):
        result = run_cli("compare", "1.0.0-alpha", "1.0.0", "--json")
        self.assertEqual(result.returncode, 1)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["result"], -1)
        self.assertEqual(payload["symbol"], "<")

    def test_compare_invalid_exits_2(self):
        result = run_cli("compare", "1.0.0", "not-a-version")
        self.assertEqual(result.returncode, 2)


class TestSortMaxMinCommands(unittest.TestCase):
    def test_sort_from_args(self):
        result = run_cli("sort", "1.0.0", "1.0.0-rc.1", "0.9.9", "1.0.0-alpha")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout.splitlines(),
            ["0.9.9", "1.0.0-alpha", "1.0.0-rc.1", "1.0.0"],
        )

    def test_sort_from_stdin(self):
        result = run_cli("sort", stdin="2.0.0\n1.0.0\n1.5.0\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), ["1.0.0", "1.5.0", "2.0.0"])

    def test_sort_reverse_and_json(self):
        result = run_cli("sort", "1.0.0", "2.0.0", "--reverse", "--json")
        self.assertEqual(json.loads(result.stdout), ["2.0.0", "1.0.0"])

    def test_max_and_min(self):
        self.assertEqual(
            run_cli("max", "1.0.0", "2.0.0", "1.5.0").stdout.strip(), "2.0.0"
        )
        self.assertEqual(
            run_cli("min", "1.0.0", "2.0.0", "1.5.0").stdout.strip(), "1.0.0"
        )

    def test_sort_invalid_exits_2(self):
        result = run_cli("sort", "1.0.0", "bad")
        self.assertEqual(result.returncode, 2)


class TestBumpCommand(unittest.TestCase):
    def test_bump_major_minor_patch(self):
        self.assertEqual(run_cli("bump", "1.2.3", "--major").stdout.strip(), "2.0.0")
        self.assertEqual(run_cli("bump", "1.2.3", "--minor").stdout.strip(), "1.3.0")
        self.assertEqual(run_cli("bump", "1.2.3", "--patch").stdout.strip(), "1.2.4")

    def test_bump_prerelease(self):
        result = run_cli("bump", "1.2.3-alpha.1", "--prerelease", "alpha")
        self.assertEqual(result.stdout.strip(), "1.2.3-alpha.2")
        result = run_cli("bump", "1.2.3", "--prerelease", "alpha")
        self.assertEqual(result.stdout.strip(), "1.2.4-alpha.1")

    def test_bump_build(self):
        result = run_cli("bump", "1.2.3", "--build", "20261205")
        self.assertEqual(result.stdout.strip(), "1.2.3+20261205")

    def test_bump_json(self):
        payload = json.loads(
            run_cli("bump", "1.2.3", "--patch", "--json").stdout
        )
        self.assertEqual(payload, {"previous": "1.2.3", "version": "1.2.4"})

    def test_bump_requires_a_flag(self):
        result = run_cli("bump", "1.2.3")
        self.assertEqual(result.returncode, 2)


class TestSatisfiesCommand(unittest.TestCase):
    def test_satisfies_true_exits_0(self):
        result = run_cli("satisfies", "1.2.3", ">=1.0.0 <2.0.0")
        self.assertEqual(result.stdout.strip(), "true")
        self.assertEqual(result.returncode, 0)

    def test_satisfies_false_exits_1(self):
        result = run_cli("satisfies", "2.0.0", ">=1.0.0 <2.0.0")
        self.assertEqual(result.stdout.strip(), "false")
        self.assertEqual(result.returncode, 1)

    def test_satisfies_caret_json(self):
        result = run_cli("satisfies", "1.5.0", "^1.2.3", "--json")
        self.assertEqual(result.returncode, 0)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["satisfies"], True)

    def test_satisfies_invalid_range_exits_2(self):
        result = run_cli("satisfies", "1.2.3", "=>1.0.0")
        self.assertEqual(result.returncode, 2)

    def test_satisfies_invalid_version_exits_2(self):
        result = run_cli("satisfies", "bad", ">=1.0.0")
        self.assertEqual(result.returncode, 2)


class TestCheckCommand(unittest.TestCase):
    def test_check_mixed_list(self):
        result = run_cli("check", "1.2.3", "01.2.3", "1.0.0-alpha")
        self.assertEqual(result.returncode, 1)
        self.assertIn("1.2.3: valid", result.stdout)
        self.assertIn("01.2.3: invalid", result.stdout)
        self.assertIn("1.0.0-alpha: valid", result.stdout)

    def test_check_all_valid_exits_0(self):
        result = run_cli("check", "1.2.3", "0.1.0")
        self.assertEqual(result.returncode, 0)

    def test_check_from_stdin_json(self):
        result = run_cli("check", "--json", stdin="1.2.3\nbad\n")
        self.assertEqual(result.returncode, 1)
        payload = json.loads(result.stdout)
        self.assertFalse(payload["all_valid"])
        self.assertTrue(payload["results"][0]["valid"])
        self.assertFalse(payload["results"][1]["valid"])
        self.assertIsNotNone(payload["results"][1]["error"])

    def test_version_flag(self):
        result = run_cli("--version")
        self.assertEqual(result.returncode, 0)
        self.assertIn("semver 0.1.0", result.stdout)


if __name__ == "__main__":
    unittest.main()
