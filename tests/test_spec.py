from __future__ import annotations

import pytest

from voicebox.spec import Spec, SpecError

SHA = "a" * 64
REFS = {"girl": {"sha256": SHA, "transcript": "x"}}
TURN = {"id": "t0", "voice": "girl", "text": "hi"}


@pytest.mark.parametrize(
    ("raw", "why"),
    [
        ("nope", "JSON object"),
        ({"turns": [TURN], "refs": {}}, "refs"),
        ({"turns": [TURN], "refs": {"girl": {"sha256": "short", "transcript": "x"}}}, "sha256"),
        ({"turns": [], "refs": REFS}, "turns"),
        ({"turns": ["x"], "refs": REFS}, "object"),
        ({"turns": [{**TURN, "voice": "ghost"}], "refs": REFS}, "no ref"),
        ({"turns": [{**TURN, "text": "  "}], "refs": REFS}, "empty"),
        ({"turns": [TURN, TURN], "refs": REFS}, "unique"),
        ({"turns": [TURN], "refs": REFS, "settings": 3}, "settings"),
    ],
)
def test_bad_specs_say_why(raw: object, why: str) -> None:
    with pytest.raises(SpecError, match=why):
        Spec.parse(raw)


def test_round_trip() -> None:
    spec = Spec.parse({"turns": [TURN], "refs": REFS, "settings": {"a": 1}})
    assert Spec.parse(spec.to_json()) == spec
