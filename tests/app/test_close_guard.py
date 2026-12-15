from types import SimpleNamespace
from pathlib import Path

from scd.app.main import close_guard


def test_close_without_changes_needs_no_question():
    asked = []
    assert close_guard(SimpleNamespace(dirty=False, path=None), ask=lambda t: asked.append(t) or False) is True
    assert asked == []


def test_close_with_unsaved_changes_asks_and_can_be_cancelled():
    s = SimpleNamespace(dirty=True, path=Path("C:/x/PP83.sbd"))
    asked = []
    assert close_guard(s, ask=lambda t: asked.append(t) or False) is False
    assert "PP83.sbd" in asked[0] and "unsaved" in asked[0]
    assert close_guard(s, ask=lambda t: True) is True
