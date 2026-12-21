import uuid

from kingdomwindows import app


def test_second_instance_hands_over(qapp, monkeypatch):
    monkeypatch.setattr(app, "INSTANCE_KEY", f"KingdomWindows.Test.{uuid.uuid4()}")
    first = app._acquire_single_instance()
    try:
        assert first is not None and first.isListening()
        assert app._acquire_single_instance() is None
    finally:
        first.close()


def test_restarted_instance_waits_for_the_old_one_to_exit(qapp, monkeypatch):
    monkeypatch.setattr(app, "INSTANCE_KEY", f"KingdomWindows.Test.{uuid.uuid4()}")
    old = app._acquire_single_instance()
    waits = []
    monkeypatch.setattr(app.time, "sleep", lambda s: waits.append(s) or old.close())
    new = app._acquire_single_instance(wait_ms=5000)
    try:
        assert waits == [0.25] and new is not None and new.isListening()
    finally:
        new.close()
