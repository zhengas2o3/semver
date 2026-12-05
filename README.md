# semver

[![Python](https://img.shields.io/badge/python-%3E%3D3.9-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![SemVer](https://img.shields.io/badge/SemVer-2.0.0-orange.svg)](https://semver.org/)
[![Dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen.svg)](pyproject.toml)

A Semantic Versioning (SemVer 2.0.0) toolkit for the command line.
Parse and validate versions, compare them with the full precedence rules,
sort them, bump them, and check them against version ranges — with zero
third-party dependencies and only the Python standard library.

## Features

- **Strict parsing & validation** — full SemVer 2.0.0 grammar with clear
  error messages for leading zeros, empty identifiers, and malformed input.
- **Correct precedence** — numeric vs. alphanumeric pre-release identifiers,
  shorter pre-release lists, and build metadata ignored for ordering, exactly
  as the specification defines.
- **Sorting & extremes** — sort versions from arguments or stdin, pick the
  maximum or minimum.
- **Bumping** — `--major`, `--minor`, `--patch`, `--prerelease <tag>`
  (increments a numeric suffix, e.g. `alpha.1` → `alpha.2`), and
  `--build <meta>`.
- **Ranges** — `>=`, `<=`, `>`, `<`, `=`, `^` (caret), `~` (tilde),
  space-separated AND conditions, and `||` OR groups.
- **Batch validation** — `semver check` reports valid/invalid for a list of
  versions from arguments or stdin.
- **Machine-readable output** — every command accepts `--json`.
- **Script-friendly exit codes** — `0` on success, `1` when a comparison,
  range check, or validation answer is negative, `2` for invalid
  versions, ranges, or usage.

## Installation

Requires Python 3.9 or later. No third-party dependencies.

```bash
pip install .
```

Or install from source in editable mode for development:

```bash
git clone https://github.com/zhengas2o3/semver.git
cd semver
pip install -e .
```

## Quickstart

```console
$ semver parse 1.2.3-alpha.1+build.5
1.2.3-alpha.1+build.5
  major:      1
  minor:      2
  patch:      3
  prerelease: alpha.1
  build:      build.5
```

```console
$ semver compare 1.0.0-alpha 1.0.0
-1
$ echo $?
1
```

`compare` prints `-1`, `0`, or `1`, and exits `0` only when the versions
are equal — so it works directly in shell conditionals.

```console
$ semver satisfies 1.2.3 ">=1.0.0 <2.0.0"
true
$ semver satisfies 1.5.0 "^1.2.3" --json
{
  "version": "1.5.0",
  "range": "^1.2.3",
  "satisfies": true
}
```

```console
$ semver sort 1.0.0 1.0.0-rc.1 0.9.9 1.0.0-alpha
0.9.9
1.0.0-alpha
1.0.0-rc.1
1.0.0
```

```console
$ semver bump 1.2.3 --minor
1.3.0
$ semver bump 1.2.3-alpha.1 --prerelease alpha
1.2.3-alpha.2
$ semver bump 1.2.3 --prerelease alpha
1.2.4-alpha.1
```

```console
$ semver check 1.2.3 01.2.3 1.0.0-alpha
1.2.3: valid
01.2.3: invalid (major version '01' must not have leading zeros)
1.0.0-alpha: valid
$ echo $?
1
```

Invalid input fails cleanly with exit code `2`:

```console
$ semver parse 01.2.3
semver: error: major version '01' must not have leading zeros
$ echo $?
2
```

### Range rules

| Expression | Meaning |
|---|---|
| `=1.2.3` / `1.2.3` | Exactly `1.2.3` |
| `>=1.0.0 <2.0.0` | `1.0.0` up to, but not including, `2.0.0` |
| `^1.2.3` | `>=1.2.3 <2.0.0` (compatible changes) |
| `^0.2.3` | `>=0.2.3 <0.3.0` |
| `^0.0.3` | `>=0.0.3 <0.0.4` |
| `~1.2.3` | `>=1.2.3 <1.3.0` (patch-level changes) |
| `~1` | `>=1.0.0 <2.0.0` |
| `=1.2` | Any `1.2.x` |
| `>=1.0.0 <2.0.0 \|\| >=3.0.0` | Either range |

## Usage

```
semver parse VERSION [--json]
semver compare A B [--json]
semver sort [VERSION ...] [--reverse] [--json]
semver max [VERSION ...] [--json]
semver min [VERSION ...] [--json]
semver bump VERSION (--major | --minor | --patch | --prerelease TAG | --build META) [--json]
semver satisfies VERSION RANGE [--json]
semver check [VERSION ...] [--json]
```

`sort`, `max`, `min`, and `check` accept versions as arguments or, when no
arguments are given, one per line on stdin:

```bash
printf '2.0.0\n1.0.0\n1.5.0\n' | semver sort
```

## Project Structure

```
semver/
├── semver/
│   ├── __init__.py      # Public API: Version, parse, compare, satisfies
│   ├── __main__.py      # Enables `python -m semver`
│   ├── cli.py           # argparse CLI (parse/compare/sort/max/min/bump/satisfies/check)
│   └── version.py       # Parsing, validation, precedence, bumping, ranges
├── tests/
│   ├── test_version.py  # Unit tests: parsing, spec ordering, bumps, ranges
│   └── test_cli.py      # End-to-end CLI tests via `python -m semver`
├── LICENSE
├── pyproject.toml
└── README.md
```

The library is usable without the CLI:

```python
from semver import Version, parse, satisfies

assert parse("1.0.0-alpha") < parse("1.0.0")
assert satisfies("1.5.0", "^1.2.3")
assert str(Version(1, 2, 3).bump_minor()) == "1.3.0"
```

## Development

```bash
python3 -m unittest discover -s tests -v
```

## Roadmap

- [ ] Hyphen ranges (`1.2.3 - 2.3.4`)
- [ ] Wildcard ranges (`1.2.x`, `*`)
- [ ] A `semver diff` command describing what changed between two versions
- [ ] Shell completions for bash/zsh/fish
- [ ] Pre-release-aware range matching following npm-style rules

## License

MIT — see [LICENSE](LICENSE).
