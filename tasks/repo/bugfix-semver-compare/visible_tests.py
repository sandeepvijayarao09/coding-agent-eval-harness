from semver import compare, sort_versions


def test_release_outranks_prerelease():
    assert compare("1.0.0", "1.0.0-alpha") == 1
    assert compare("1.0.0-alpha", "1.0.0") == -1


def test_core_numeric_order():
    assert compare("1.10.0", "1.9.0") == 1
    assert sort_versions(["2.0.0", "1.0.0", "1.2.0"]) == ["1.0.0", "1.2.0", "2.0.0"]
