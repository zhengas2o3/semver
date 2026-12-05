"""Tests for semver.version: parsing, precedence, bumping, ranges."""

import unittest

from semver.version import SemVerError, Version, compare, parse, satisfies


class TestParseValid(unittest.TestCase):
    def test_simple_versions(self):
        for text in ("0.1.0", "1.0.0", "1.2.3", "10.20.30"):
            with self.subTest(text=text):
                version = parse(text)
                self.assertEqual(str(version), text)

    def test_spec_examples(self):
        cases = {
            "1.0.0-alpha": (1, 0, 0, ("alpha",), ()),
            "1.0.0-alpha.1": (1, 0, 0, ("alpha", "1"), ()),
            "1.0.0-0.3.7": (1, 0, 0, ("0", "3", "7"), ()),
            "1.0.0-alpha+001": (1, 0, 0, ("alpha",), ("001",)),
            "1.0.0+21AF26D3-117B344092BD": (
                1,
                0,
                0,
                (),
                ("21AF26D3-117B344092BD",),
            ),
            "1.2.3-alpha.1+build.5": (1, 2, 3, ("alpha", "1"), ("build", "5")),
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                version = parse(text)
                self.assertEqual(
                    (version.major, version.minor, version.patch,
                     version.prerelease, version.build),
                    expected,
                )
                self.assertEqual(str(version), text)

    def test_whitespace_is_stripped(self):
        self.assertEqual(parse("  1.2.3\n"), parse("1.2.3"))

    def test_version_parse_classmethod(self):
        self.assertEqual(Version.parse("2.0.0"), Version(2, 0, 0))


class TestParseInvalid(unittest.TestCase):
    def test_invalid_versions(self):
        invalid = [
            "",
            "   ",
            "1",
            "1.2",
            "1.2.3.4",
            "1.2.3-",
            "1.2.3+",
            "1.2.3-",
            "01.2.3",
            "1.02.3",
            "1.2.03",
            "1.2.3-01",
            "1.2.3-alpha..1",
            "1.2.3-alpha.01",
            "1.2.3-.1",
            "1.2.3-alpha_beta..2",
            "v1.2.3",
            "1.2.x",
            "1.2.3- alpha",
            "1.2.3++build",
            "a.b.c",
            "1.2.3-",
        ]
        for text in invalid:
            with self.subTest(text=text):
                with self.assertRaises(SemVerError):
                    parse(text)

    def test_error_messages_are_specific(self):
        with self.assertRaisesRegex(SemVerError, "leading zeros"):
            parse("01.2.3")
        with self.assertRaisesRegex(SemVerError, "leading zeros"):
            parse("1.2.3-01")
        with self.assertRaisesRegex(SemVerError, "empty identifiers"):
            parse("1.2.3-alpha..1")
        with self.assertRaisesRegex(SemVerError, "three dot-separated"):
            parse("1.2")

    def test_non_string_input(self):
        with self.assertRaises(SemVerError):
            parse(123)


class TestPrecedence(unittest.TestCase):
    def test_spec_ordering_chain(self):
        # The canonical ordering example from section 11 of semver.org.
        chain = [
            "1.0.0-alpha",
            "1.0.0-alpha.1",
            "1.0.0-alpha.beta",
            "1.0.0-beta",
            "1.0.0-beta.2",
            "1.0.0-beta.11",
            "1.0.0-rc.1",
            "1.0.0",
        ]
        versions = [parse(text) for text in chain]
        self.assertEqual(versions, sorted(versions))
        for earlier, later in zip(versions, versions[1:]):
            self.assertLess(earlier, later)
            self.assertEqual(compare(earlier, later), -1)
            self.assertEqual(compare(later, earlier), 1)

    def test_core_precedence(self):
        self.assertLess(parse("1.0.0"), parse("2.0.0"))
        self.assertLess(parse("1.2.3"), parse("1.10.0"))
        self.assertLess(parse("1.2.3"), parse("1.2.4"))
        self.assertGreater(parse("2.0.0"), parse("1.999.999"))

    def test_build_metadata_ignored(self):
        self.assertEqual(parse("1.0.0+build1"), parse("1.0.0+build2"))
        self.assertEqual(parse("1.0.0+build1"), parse("1.0.0"))
        self.assertEqual(hash(parse("1.0.0+a")), hash(parse("1.0.0+b")))

    def test_numeric_before_alphanumeric(self):
        self.assertLess(parse("1.0.0-1"), parse("1.0.0-alpha"))
        self.assertLess(parse("1.0.0-alpha.1"), parse("1.0.0-alpha.beta"))

    def test_numeric_identifiers_compare_numerically(self):
        self.assertLess(parse("1.0.0-beta.2"), parse("1.0.0-beta.11"))

    def test_shorter_prefix_is_smaller(self):
        self.assertLess(parse("1.0.0-alpha"), parse("1.0.0-alpha.1"))

    def test_compare_function(self):
        self.assertEqual(compare("1.0.0", "1.0.0"), 0)
        self.assertEqual(compare("1.0.0-alpha", "1.0.0"), -1)
        self.assertEqual(compare("2.0.0", "1.0.0"), 1)

    def test_sorting_a_mixed_list(self):
        shuffled = ["1.0.0", "1.0.0-rc.1", "0.9.9", "1.0.0-alpha", "2.0.0"]
        self.assertEqual(
            [str(v) for v in sorted(parse(t) for t in shuffled)],
            ["0.9.9", "1.0.0-alpha", "1.0.0-rc.1", "1.0.0", "2.0.0"],
        )


class TestBump(unittest.TestCase):
    def test_major_minor_patch(self):
        self.assertEqual(str(parse("1.2.3").bump_major()), "2.0.0")
        self.assertEqual(str(parse("1.2.3").bump_minor()), "1.3.0")
        self.assertEqual(str(parse("1.2.3").bump_patch()), "1.2.4")
        self.assertEqual(str(parse("0.0.0").bump_major()), "1.0.0")

    def test_bump_drops_prerelease_and_build(self):
        self.assertEqual(
            str(parse("1.2.3-alpha.1+build.5").bump_patch()), "1.2.4"
        )

    def test_prerelease_bump_increments_numeric_suffix(self):
        self.assertEqual(
            str(parse("1.2.3-alpha.1").bump_prerelease("alpha")), "1.2.3-alpha.2"
        )
        self.assertEqual(
            str(parse("1.2.3-alpha.9").bump_prerelease("alpha")), "1.2.3-alpha.10"
        )

    def test_prerelease_bump_starts_new_tag(self):
        self.assertEqual(
            str(parse("1.2.3-alpha.1").bump_prerelease("beta")), "1.2.3-beta.1"
        )
        self.assertEqual(
            str(parse("1.2.3").bump_prerelease("alpha")), "1.2.4-alpha.1"
        )

    def test_prerelease_bump_appends_counter(self):
        self.assertEqual(
            str(parse("1.2.3-alpha").bump_prerelease("alpha")), "1.2.3-alpha.1"
        )
        self.assertEqual(
            str(parse("1.2.3-alpha.beta").bump_prerelease("alpha")),
            "1.2.3-alpha.beta.1",
        )

    def test_with_build(self):
        self.assertEqual(
            str(parse("1.2.3").with_build("20261205")), "1.2.3+20261205"
        )
        self.assertEqual(
            str(parse("1.2.3+old").with_build("new")), "1.2.3+new"
        )
        with self.assertRaises(SemVerError):
            parse("1.2.3").with_build("")

    def test_invalid_prerelease_tag(self):
        with self.assertRaises(SemVerError):
            parse("1.2.3").bump_prerelease("")


class TestRanges(unittest.TestCase):
    def test_simple_comparators(self):
        self.assertTrue(satisfies("1.2.3", ">=1.0.0 <2.0.0"))
        self.assertFalse(satisfies("2.0.0", ">=1.0.0 <2.0.0"))
        self.assertFalse(satisfies("0.9.9", ">=1.0.0 <2.0.0"))
        self.assertTrue(satisfies("1.2.3", "=1.2.3"))
        self.assertTrue(satisfies("1.2.3", "1.2.3"))
        self.assertFalse(satisfies("1.2.4", "=1.2.3"))
        self.assertTrue(satisfies("1.2.3", ">1.2.2"))
        self.assertFalse(satisfies("1.2.3", ">1.2.3"))
        self.assertTrue(satisfies("1.2.3", "<=1.2.3"))
        self.assertTrue(satisfies("1.2.3", ">=1.2.3"))

    def test_caret_ranges(self):
        self.assertTrue(satisfies("1.5.0", "^1.2.3"))
        self.assertFalse(satisfies("2.0.0", "^1.2.3"))
        self.assertTrue(satisfies("0.2.5", "^0.2.3"))
        self.assertFalse(satisfies("0.3.0", "^0.2.3"))
        self.assertTrue(satisfies("0.0.3", "^0.0.3"))
        self.assertFalse(satisfies("0.0.4", "^0.0.3"))
        self.assertTrue(satisfies("0.9.9", "^0"))
        self.assertFalse(satisfies("1.0.0", "^0"))
        self.assertTrue(satisfies("1.2.9", "^1.2"))
        self.assertFalse(satisfies("2.0.0", "^1.2"))

    def test_tilde_ranges(self):
        self.assertTrue(satisfies("1.2.9", "~1.2.3"))
        self.assertFalse(satisfies("1.3.0", "~1.2.3"))
        self.assertTrue(satisfies("1.9.9", "~1"))
        self.assertFalse(satisfies("2.0.0", "~1"))
        self.assertTrue(satisfies("1.2.9", "~1.2"))
        self.assertFalse(satisfies("1.3.0", "~1.2"))

    def test_partial_equality(self):
        self.assertTrue(satisfies("1.2.9", "=1.2"))
        self.assertFalse(satisfies("1.3.0", "=1.2"))
        self.assertTrue(satisfies("1.9.9", "=1"))
        self.assertFalse(satisfies("2.0.0", "=1"))

    def test_or_groups(self):
        self.assertTrue(satisfies("3.0.0", ">=1.0.0 <2.0.0 || >=3.0.0"))
        self.assertFalse(satisfies("2.5.0", ">=1.0.0 <2.0.0 || >=3.0.0"))

    def test_prerelease_in_range(self):
        self.assertTrue(satisfies("1.0.0-alpha", ">=1.0.0-alpha <1.0.0"))
        self.assertFalse(satisfies("1.0.0", ">=1.0.0-alpha <1.0.0"))

    def test_invalid_ranges(self):
        for bad_range in ("", "   ", ">= ", "=>1.0.0", ">=01.0.0",
                          ">=1.0.0 ||", "foo", "^", ">=1.2.3.4"):
            with self.subTest(range=bad_range):
                with self.assertRaises(SemVerError):
                    satisfies("1.2.3", bad_range)

    def test_invalid_version_in_satisfies(self):
        with self.assertRaises(SemVerError):
            satisfies("not-a-version", ">=1.0.0")


if __name__ == "__main__":
    unittest.main()
