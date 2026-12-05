"""Command-line interface for the semver toolkit.

Runnable as ``python -m semver`` or via the ``semver`` console script.
Exit codes: 0 on success, 1 when a comparison/satisfaction/check
answer is negative, 2 for invalid versions, ranges or usage.
"""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .version import SemVerError, Version, compare, parse, satisfies

__all__ = ["build_parser", "main"]

_SYMBOLS = {-1: "<", 0: "=", 1: ">"}


def _read_versions(values):
    """Return versions from CLI args, or one per line from stdin."""
    if values:
        return list(values)
    if sys.stdin.isatty():
        raise SemVerError(
            "no versions given: pass versions as arguments "
            "or pipe them on stdin"
        )
    versions = [line.strip() for line in sys.stdin if line.strip()]
    if not versions:
        raise SemVerError("no versions given on stdin")
    return versions


def _emit_json(payload):
    print(json.dumps(payload, indent=2))


def _cmd_parse(args):
    version = parse(args.version)
    if args.json:
        _emit_json(
            {
                "version": str(version),
                "major": version.major,
                "minor": version.minor,
                "patch": version.patch,
                "prerelease": ".".join(version.prerelease) or None,
                "build": ".".join(version.build) or None,
                "is_prerelease": version.is_prerelease,
            }
        )
    else:
        print(str(version))
        print(f"  major:      {version.major}")
        print(f"  minor:      {version.minor}")
        print(f"  patch:      {version.patch}")
        print(f"  prerelease: {'.'.join(version.prerelease) or '-'}")
        print(f"  build:      {'.'.join(version.build) or '-'}")
    return 0


def _cmd_compare(args):
    left = parse(args.a)
    right = parse(args.b)
    result = compare(left, right)
    if args.json:
        _emit_json(
            {
                "a": str(left),
                "b": str(right),
                "result": result,
                "symbol": _SYMBOLS[result],
            }
        )
    else:
        print(result)
    return 0 if result == 0 else 1


def _cmd_sort(args):
    versions = sorted(parse(raw) for raw in _read_versions(args.versions))
    if args.reverse:
        versions.reverse()
    if args.json:
        _emit_json([str(version) for version in versions])
    else:
        for version in versions:
            print(version)
    return 0


def _cmd_extreme(args, want_max):
    versions = [parse(raw) for raw in _read_versions(args.versions)]
    chosen = max(versions) if want_max else min(versions)
    if args.json:
        _emit_json({"version": str(chosen)})
    else:
        print(chosen)
    return 0


def _cmd_bump(args):
    version = parse(args.version)
    if args.major:
        bumped = version.bump_major()
    elif args.minor:
        bumped = version.bump_minor()
    elif args.patch:
        bumped = version.bump_patch()
    elif args.prerelease is not None:
        bumped = version.bump_prerelease(args.prerelease)
    else:  # args.build is not None
        bumped = version.with_build(args.build)
    if args.json:
        _emit_json({"previous": str(version), "version": str(bumped)})
    else:
        print(bumped)
    return 0


def _cmd_satisfies(args):
    version = parse(args.version)
    result = satisfies(version, args.range)
    if args.json:
        _emit_json(
            {"version": str(version), "range": args.range, "satisfies": result}
        )
    else:
        print("true" if result else "false")
    return 0 if result else 1


def _cmd_check(args):
    raws = _read_versions(args.versions)
    results = []
    all_valid = True
    for raw in raws:
        try:
            parse(raw)
        except SemVerError as exc:
            all_valid = False
            results.append({"version": raw, "valid": False, "error": str(exc)})
        else:
            results.append({"version": raw, "valid": True, "error": None})
    if args.json:
        _emit_json({"results": results, "all_valid": all_valid})
    else:
        for item in results:
            if item["valid"]:
                print(f"{item['version']}: valid")
            else:
                print(f"{item['version']}: invalid ({item['error']})")
    return 0 if all_valid else 1


def build_parser():
    """Build the argument parser for the semver CLI."""
    parser = argparse.ArgumentParser(
        prog="semver",
        description="A Semantic Versioning (SemVer 2.0.0) toolkit.",
    )
    parser.add_argument("--version", action="version", version=f"semver {__version__}")
    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND")
    subparsers.required = True

    parse_parser = subparsers.add_parser(
        "parse", help="Parse and validate a version, showing its parts."
    )
    parse_parser.add_argument("version", help="Version to parse, e.g. 1.2.3-alpha.1+build.5")
    parse_parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    parse_parser.set_defaults(func=_cmd_parse)

    compare_parser = subparsers.add_parser(
        "compare",
        help="Compare two versions; prints -1, 0 or 1, exits 0 only when equal.",
    )
    compare_parser.add_argument("a", help="First version")
    compare_parser.add_argument("b", help="Second version")
    compare_parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    compare_parser.set_defaults(func=_cmd_compare)

    sort_parser = subparsers.add_parser(
        "sort", help="Sort versions given as arguments or piped on stdin."
    )
    sort_parser.add_argument("versions", nargs="*", help="Versions to sort")
    sort_parser.add_argument("--reverse", action="store_true", help="Sort in descending order")
    sort_parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    sort_parser.set_defaults(func=_cmd_sort)

    max_parser = subparsers.add_parser(
        "max", help="Print the largest of the given versions."
    )
    max_parser.add_argument("versions", nargs="*", help="Versions to choose from")
    max_parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    max_parser.set_defaults(func=lambda args: _cmd_extreme(args, want_max=True))

    min_parser = subparsers.add_parser(
        "min", help="Print the smallest of the given versions."
    )
    min_parser.add_argument("versions", nargs="*", help="Versions to choose from")
    min_parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    min_parser.set_defaults(func=lambda args: _cmd_extreme(args, want_max=False))

    bump_parser = subparsers.add_parser(
        "bump", help="Bump a version (major, minor, patch, pre-release or build)."
    )
    bump_parser.add_argument("version", help="Version to bump")
    group = bump_parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--major", action="store_true", help="Bump the major version")
    group.add_argument("--minor", action="store_true", help="Bump the minor version")
    group.add_argument("--patch", action="store_true", help="Bump the patch version")
    group.add_argument(
        "--prerelease",
        metavar="TAG",
        help="Bump the pre-release tag, e.g. --prerelease alpha",
    )
    group.add_argument(
        "--build", metavar="META", help="Set build metadata, e.g. --build 20261205"
    )
    bump_parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    bump_parser.set_defaults(func=_cmd_bump)

    satisfies_parser = subparsers.add_parser(
        "satisfies",
        help='Check a version against a range, e.g. ">=1.0.0 <2.0.0".',
    )
    satisfies_parser.add_argument("version", help="Version to check")
    satisfies_parser.add_argument(
        "range",
        help='Range expression, e.g. ">=1.0.0 <2.0.0", "^1.2.3", "~1.2.3"',
    )
    satisfies_parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    satisfies_parser.set_defaults(func=_cmd_satisfies)

    check_parser = subparsers.add_parser(
        "check", help="Validate versions given as arguments or piped on stdin."
    )
    check_parser.add_argument("versions", nargs="*", help="Versions to validate")
    check_parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    check_parser.set_defaults(func=_cmd_check)

    return parser


def main(argv=None):
    """Entry point for the ``semver`` console script."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except SemVerError as exc:
        print(f"semver: error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
