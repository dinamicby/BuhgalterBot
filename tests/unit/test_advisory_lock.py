from buhgalterbot.core.advisory_lock import key_for


def test_key_for_returns_stable_int():
    a = key_for("reminders_tick")
    b = key_for("reminders_tick")
    assert a == b
    assert isinstance(a, int)
    assert -(2**63) <= a < 2**63  # bigint range


def test_key_for_distinguishes_inputs():
    assert key_for("a") != key_for("b")
    assert key_for("checklist:1:2026-04") != key_for("checklist:1:2026-05")
