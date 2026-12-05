"""semver — a Semantic Versioning (SemVer 2.0.0) toolkit.

Pure standard library, zero third-party dependencies.
"""

from .version import SemVerError, Version, VersionRange, compare, parse, satisfies

__version__ = "0.1.0"

__all__ = [
    "SemVerError",
    "Version",
    "VersionRange",
    "compare",
    "parse",
    "satisfies",
    "__version__",
]
