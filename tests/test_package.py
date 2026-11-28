"""The package imports and carries a version."""

import voicebox


def test_version_is_set() -> None:
    assert voicebox.__version__ == "0.1.0"
