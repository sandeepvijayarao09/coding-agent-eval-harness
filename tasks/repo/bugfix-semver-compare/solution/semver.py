"""Parsing and precedence rules for Semantic Versioning 2.0.0."""
import functools
import re

from errors import InvalidVersion

_IDENT = r"[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*"
_VERSION_RE = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-(" + _IDENT + r"))?"
    r"(?:\+(" + _IDENT + r"))?$"
)


class Version:
    __slots__ = ("major", "minor", "patch", "prerelease", "build")

    def __init__(self, major, minor, patch, prerelease=(), build=()):
        self.major = major
        self.minor = minor
        self.patch = patch
        self.prerelease = tuple(prerelease)
        self.build = tuple(build)

    @classmethod
    def parse(cls, text):
        if not isinstance(text, str):
            raise InvalidVersion(text)
        m = _VERSION_RE.match(text)
        if not m:
            raise InvalidVersion(text)
        major, minor, patch, pre, build = m.groups()
        return cls(int(major), int(minor), int(patch),
                   pre.split(".") if pre else (),
                   build.split(".") if build else ())

    @property
    def core(self):
        return (self.major, self.minor, self.patch)

    def __str__(self):
        s = "%d.%d.%d" % self.core
        if self.prerelease:
            s += "-" + ".".join(self.prerelease)
        if self.build:
            s += "+" + ".".join(self.build)
        return s

    def __repr__(self):
        return f"Version({str(self)!r})"


def _cmp(x, y):
    return (x > y) - (x < y)


def _is_numeric(ident):
    return ident.isascii() and ident.isdigit()


def _compare_identifiers(a, b):
    a_num, b_num = _is_numeric(a), _is_numeric(b)
    if a_num and b_num:
        return _cmp(int(a), int(b))
    if a_num:
        return -1
    if b_num:
        return 1
    return _cmp(a, b)


def compare(a, b):
    """Return -1, 0 or 1 comparing the precedence of version strings a and b."""
    va, vb = Version.parse(a), Version.parse(b)
    if va.core != vb.core:
        return _cmp(va.core, vb.core)
    if not va.prerelease and not vb.prerelease:
        return 0
    if not va.prerelease:
        return 1
    if not vb.prerelease:
        return -1
    for x, y in zip(va.prerelease, vb.prerelease):
        c = _compare_identifiers(x, y)
        if c:
            return c
    return _cmp(len(va.prerelease), len(vb.prerelease))


def sort_versions(versions):
    """Return a new list of version strings sorted by ascending precedence."""
    return sorted(versions, key=functools.cmp_to_key(compare))


def max_version(versions):
    """Return the highest version string (first one wins on ties)."""
    best = None
    for v in versions:
        if best is None or compare(v, best) > 0:
            best = v
    if best is None:
        raise ValueError("max_version() arg is an empty sequence")
    return best
