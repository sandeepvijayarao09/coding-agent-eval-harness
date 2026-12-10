from errors import InvalidVersion
from semver import compare, max_version, sort_versions


def test_numeric_identifiers_compare_numerically():
    assert compare("1.0.0-alpha.2", "1.0.0-alpha.10") == -1
    assert compare("1.0.0-rc.10", "1.0.0-rc.2") == 1


def test_numeric_lower_than_alphanumeric():
    assert compare("1.0.0-1", "1.0.0-alpha") == -1
    assert compare("1.0.0-alpha", "1.0.0-1") == 1
    assert compare("1.0.0-alpha.1", "1.0.0-alpha.beta") == -1


def test_more_identifiers_is_higher():
    assert compare("1.0.0-alpha", "1.0.0-alpha.1") == -1
    assert compare("1.0.0-alpha.1.0", "1.0.0-alpha.1") == 1


def test_ascii_lexical_order_for_alphanumerics():
    assert compare("1.0.0-alpha", "1.0.0-beta") == -1
    assert compare("1.0.0-Beta", "1.0.0-alpha") == -1


def test_build_metadata_ignored():
    assert compare("1.0.0+a", "1.0.0+b") == 0
    assert compare("1.0.0-rc.1+build.5", "1.0.0-rc.1") == 0
    assert compare("1.0.0+zzz", "1.0.0-rc.1") == 1


def test_spec_precedence_chain():
    chain = ["1.0.0-alpha", "1.0.0-alpha.1", "1.0.0-alpha.beta", "1.0.0-beta",
             "1.0.0-beta.2", "1.0.0-beta.11", "1.0.0-rc.1", "1.0.0"]
    shuffled = [chain[i] for i in (5, 2, 7, 0, 6, 3, 1, 4)]
    assert sort_versions(shuffled) == chain
    for lo, hi in zip(chain, chain[1:]):
        assert compare(lo, hi) == -1 and compare(hi, lo) == 1


def test_sort_is_stable_for_equal_precedence():
    vs = ["1.0.0+b", "0.1.0", "1.0.0+a", "1.0.0-rc.1"]
    assert sort_versions(vs) == ["0.1.0", "1.0.0-rc.1", "1.0.0+b", "1.0.0+a"]


def test_max_version_prefers_release_and_first_tie():
    assert max_version(["1.0.0-rc.1", "1.0.0", "1.0.0-rc.2"]) == "1.0.0"
    assert max_version(["2.0.0+x", "1.0.0", "2.0.0+y"]) == "2.0.0+x"
    assert max_version(["1.0.0-alpha.9", "1.0.0-alpha.10"]) == "1.0.0-alpha.10"


def test_invalid_versions_raise():
    for bad in ["1.0", "01.0.0", "1.0.0-", "v1.0.0", "1.0.0-alpha..1"]:
        try:
            compare(bad, "1.0.0")
        except InvalidVersion as exc:
            assert isinstance(exc, ValueError)
        else:
            raise AssertionError(f"{bad!r} should be invalid")


def test_compare_returns_exact_values():
    assert compare("1.2.3", "1.2.3") == 0
    assert compare("0.0.1", "0.0.2") == -1
    assert compare("3.0.0-x.7.z.92", "3.0.0-x.7.z.91") == 1
