"""A smoke test: proves the package installs and imports. Real tests start in Phase 1."""

import tcg_bank


def test_package_imports():
    assert tcg_bank.__version__ == "0.1.0"
