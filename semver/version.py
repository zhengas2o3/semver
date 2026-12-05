"""Core Semantic Versioning (SemVer 2.0.0) implementation.

Pure standard library. Implements parsing, strict validation,
precedence comparison, bumping and version-range matching.

See https://semver.org/ for the specification.
"""

from __future__ import annotations

import re
from functools import total_ordering

__all__ = [
    "SemVerError",
    "Version",
    "VersionRange",
    "compare",
    "parse",
    "satisfies",
]

_IDENTIFIER_RE = re.compile(r"[0-9A-Za-z-]+")
_NUMERIC_RE = re.compile(r"[0-9]+")


class SemVerError(ValueError):
    """Raised when a version string or range expression is invalid."""


def _check_numeric_part(value: str, name: str) -> int:
    if not value:
        raise SemVerError(f"{name} version is empty")
    if not _NUMERIC_RE.fullmatch(value):
        raise SemVerError(f"{name} version {value!r} must contain only digits")
    if len(value) > 1 and value.startswith("0"):
        raise SemVerError(f"{name} version {value!r} must not have leading zeros")
    return int(value)


def _check_identifiers(value: str, name: str, *, allow_leading_zeros: bool):
    """Validate a dot-separated list of identifiers, return them as a tuple."""
    identifiers = value.split(".")
    for ident in identifiers:
        if not ident:
            raise SemVerError(f"{name} must not contain empty identifiers")
        if not _IDENTIFIER_RE.fullmatch(ident):
            raise SemVerError(
                f"{name} identifier {ident!r} must contain only ASCII "
                "letters, digits and hyphens"
            )
        if (
            not allow_leading_zeros
            and _NUMERIC_RE.fullmatch(ident)
            and len(ident) > 1
            and ident.startswith("0")
        ):
            raise SemVerError(
                f"{name} numeric identifier {ident!r} must not have leading zeros"
            )
    return tuple(identifiers)


def parse(text):
    """Parse *text* into a :class:`Version`, raising :class:`SemVerError`.

    Leading/trailing whitespace is ignored. The version must follow
    ``MAJOR.MINOR.PATCH[-PRERELEASE][+BUILD]`` with no leading zeros in
    numeric core parts or numeric pre-release identifiers.
    """
    if not isinstance(text, str):
        raise SemVerError(f"version must be a string, got {type(text).__name__}")
    raw = text.strip()
    if not raw:
        raise SemVerError("version string is empty")
    if raw.count("+") > 1:
        raise SemVerError(
            f"version {raw!r} must contain at most one '+' "
            "separating build metadata"
        )
    core_and_pre, plus, build_part = raw.partition("+")
    build = ()
    if plus:
        if not build_part:
            raise SemVerError("build metadata must not be empty")
        build = _check_identifiers(
            build_part, "build metadata", allow_leading_zeros=True
        )
    core, dash, pre_part = core_and_pre.partition("-")
    prerelease = ()
    if dash:
        if not pre_part:
            raise SemVerError("pre-release version must not be empty")
        prerelease = _check_identifiers(
            pre_part, "pre-release version", allow_leading_zeros=False
        )
    core_parts = core.split(".")
    if len(core_parts) != 3:
        raise SemVerError(
            f"version core {core!r} must have exactly three dot-separated "
            "parts (MAJOR.MINOR.PATCH)"
        )
    major = _check_numeric_part(core_parts[0], "major")
    minor = _check_numeric_part(core_parts[1], "minor")
    patch = _check_numeric_part(core_parts[2], "patch")
    return Version(major, minor, patch, prerelease, build)


@total_ordering
class Version:
    """A parsed Semantic Version.

    Build metadata is stored but ignored for precedence, as required
    by the SemVer 2.0.0 specification.
    """

    __slots__ = ("major", "minor", "patch", "prerelease", "build")

    def __init__(self, major, minor, patch, prerelease=(), build=()):
        self.major = int(major)
        self.minor = int(minor)
        self.patch = int(patch)
        self.prerelease = tuple(prerelease)
        self.build = tuple(build)

    @classmethod
    def parse(cls, text):
        """Parse *text* into a :class:`Version`."""
        return parse(text)

    @property
    def core(self):
        """The ``(major, minor, patch)`` tuple."""
        return (self.major, self.minor, self.patch)

    @property
    def is_prerelease(self):
        """Whether this version carries a pre-release identifier."""
        return bool(self.prerelease)

    def __str__(self):
        text = f"{self.major}.{self.minor}.{self.patch}"
        if self.prerelease:
            text += "-" + ".".join(self.prerelease)
        if self.build:
            text += "+" + ".".join(self.build)
        return text

    def __repr__(self):
        return f"Version({str(self)!r})"

    def __eq__(self, other):
        if isinstance(other, str):
            other = parse(other)
        if not isinstance(other, Version):
            return NotImplemented
        return self.core == other.core and self.prerelease == other.prerelease

    def __hash__(self):
        return hash((self.core, self.prerelease))

    def __lt__(self, other):
        if isinstance(other, str):
            other = parse(other)
        if not isinstance(other, Version):
            return NotImplemented
        if self.core != other.core:
            return self.core < other.core
        return self._compare_prerelease(other) < 0

    def _compare_prerelease(self, other):
        """Compare only the pre-release parts; core parts are equal here."""
        if not self.prerelease and not other.prerelease:
            return 0
        if not self.prerelease:
            return 1  # A release outranks its own pre-release.
        if not other.prerelease:
            return -1
        for left, right in zip(self.prerelease, other.prerelease):
            if left == right:
                continue
            left_numeric = _NUMERIC_RE.fullmatch(left) is not None
            right_numeric = _NUMERIC_RE.fullmatch(right) is not None
            if left_numeric and right_numeric:
                return -1 if int(left) < int(right) else 1
            if left_numeric:
                return -1  # Numeric identifiers sort before alphanumeric ones.
            if right_numeric:
                return 1
            return -1 if left < right else 1
        if len(self.prerelease) == len(other.prerelease):
            return 0
        # A shorter pre-release list that is a prefix of the other is smaller.
        return -1 if len(self.prerelease) < len(other.prerelease) else 1

    # -- bumping ---------------------------------------------------------

    def bump_major(self):
        """Return the next major version, e.g. ``1.2.3`` -> ``2.0.0``."""
        return Version(self.major + 1, 0, 0)

    def bump_minor(self):
        """Return the next minor version, e.g. ``1.2.3`` -> ``1.3.0``."""
        return Version(self.major, self.minor + 1, 0)

    def bump_patch(self):
        """Return the next patch version, e.g. ``1.2.3`` -> ``1.2.4``."""
        return Version(self.major, self.minor, self.patch + 1)

    def bump_prerelease(self, tag):
        """Bump the pre-release identifier for *tag*.

        ``1.2.3-alpha.1`` bumped with tag ``alpha`` becomes ``1.2.3-alpha.2``;
        a different tag restarts at ``<tag>.1``; bumping a release version
        first moves to the next patch, e.g. ``1.2.3`` -> ``1.2.4-alpha.1``.
        """
        tag_ids = _check_identifiers(tag, "pre-release tag", allow_leading_zeros=False)
        if self.prerelease and self.prerelease[: len(tag_ids)] == tag_ids:
            rest = self.prerelease[len(tag_ids):]
            if rest and _NUMERIC_RE.fullmatch(rest[-1]):
                new_pre = self.prerelease[:-1] + (str(int(rest[-1]) + 1),)
            else:
                new_pre = self.prerelease + ("1",)
            return Version(self.major, self.minor, self.patch, new_pre)
        if self.prerelease:
            return Version(
                self.major, self.minor, self.patch, tag_ids + ("1",)
            )
        return Version(
            self.major, self.minor, self.patch + 1, tag_ids + ("1",)
        )

    def with_build(self, metadata):
        """Return a copy of this version with new build metadata."""
        build = _check_identifiers(
            metadata, "build metadata", allow_leading_zeros=True
        )
        return Version(
            self.major, self.minor, self.patch, self.prerelease, build
        )


def compare(left, right):
    """Compare two versions; return ``-1``, ``0`` or ``1``.

    Accepts :class:`Version` objects or version strings.
    """
    left_version = left if isinstance(left, Version) else parse(left)
    right_version = right if isinstance(right, Version) else parse(right)
    return (left_version > right_version) - (left_version < right_version)


# -- version ranges -------------------------------------------------------


def _parse_partial(text):
    """Parse a possibly partial version used inside a range.

    Returns ``(major, minor, patch, prerelease)`` where minor/patch may
    be ``None`` when omitted, e.g. ``"1.2"`` -> ``(1, 2, None, ())``.
    """
    raw = text.strip()
    if not raw:
        raise SemVerError("range version must not be empty")
    core, dash, pre_part = raw.partition("-")
    parts = core.split(".")
    if not 1 <= len(parts) <= 3:
        raise SemVerError(
            f"range version {raw!r} must have one to three "
            "dot-separated numeric parts"
        )
    names = ("major", "minor", "patch")
    numbers = [_check_numeric_part(part, names[i]) for i, part in enumerate(parts)]
    while len(numbers) < 3:
        numbers.append(None)
    prerelease = ()
    if dash:
        if not pre_part:
            raise SemVerError("pre-release version must not be empty")
        prerelease = _check_identifiers(
            pre_part, "pre-release version", allow_leading_zeros=False
        )
    return (numbers[0], numbers[1], numbers[2], prerelease)


def _padded(major, minor, patch, prerelease=()):
    return Version(major, minor or 0, patch or 0, prerelease)


def _caret_upper(major, minor, patch):
    if major > 0:
        return Version(major + 1, 0, 0)
    if minor is None:
        return Version(1, 0, 0)
    if minor > 0:
        return Version(0, minor + 1, 0)
    if patch is None:
        return Version(0, 1, 0)
    return Version(0, 0, patch + 1)


def _tilde_upper(major, minor, patch):
    if minor is None:
        return Version(major + 1, 0, 0)
    return Version(major, minor + 1, 0)


def _parse_comparator(token):
    """Parse one comparator token into a predicate over :class:`Version`."""
    match = re.match(r"^(>=|<=|>|<|=|\^|~)?(.*)$", token)
    operator = match.group(1) or "="
    rest = match.group(2)
    if not rest:
        raise SemVerError(f"missing version in range comparator {token!r}")
    major, minor, patch, prerelease = _parse_partial(rest)
    lower = _padded(major, minor, patch, prerelease)
    if operator == "^":
        upper = _caret_upper(major, minor, patch)
        return lambda v: lower <= v < upper
    if operator == "~":
        upper = _tilde_upper(major, minor, patch)
        return lambda v: lower <= v < upper
    if operator == "=" and (minor is None or patch is None):
        # "=1.2" matches the whole 1.2.x line; "=1" matches 1.x.
        if minor is None:
            upper = Version(major + 1, 0, 0)
        else:
            upper = Version(major, minor + 1, 0)
        return lambda v: lower <= v < upper
    if operator == "=":
        return lambda v: v == lower
    if operator == ">=":
        return lambda v: v >= lower
    if operator == "<=":
        return lambda v: v <= lower
    if operator == ">":
        return lambda v: v > lower
    if operator == "<":
        return lambda v: v < lower
    raise SemVerError(f"unsupported range operator {operator!r}")


class VersionRange:
    """A parsed version-range expression.

    Space-separated comparators are ANDed; groups separated by ``||``
    are ORed, e.g. ``">=1.0.0 <2.0.0 || >=3.0.0"``.
    """

    def __init__(self, text):
        if not isinstance(text, str) or not text.strip():
            raise SemVerError("version range must not be empty")
        self.text = text.strip()
        self.groups = []
        for group_text in self.text.split("||"):
            tokens = group_text.replace(",", " ").split()
            if not tokens:
                raise SemVerError(
                    f"version range {text!r} contains an empty group"
                )
            self.groups.append([_parse_comparator(tok) for tok in tokens])

    def matches(self, version):
        """Return whether *version* satisfies this range."""
        candidate = version if isinstance(version, Version) else parse(version)
        return any(
            all(predicate(candidate) for predicate in group)
            for group in self.groups
        )

    def __str__(self):
        return self.text


def satisfies(version, range_text):
    """Return whether *version* satisfies the range in *range_text*."""
    return VersionRange(range_text).matches(version)
