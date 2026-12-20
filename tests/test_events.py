from kingdomwindows.engine.events import NOTE, WARNING, EventBus
from support import Recorder


def test_emit_delivers_payload_to_subscribers():
    bus = EventBus()
    rec = Recorder(bus, NOTE)
    bus.emit(NOTE, text="hi")
    bus.emit(WARNING, text="ignored")
    assert rec.events == [(NOTE, {"text": "hi"})]


def test_failing_handler_does_not_block_others():
    bus = EventBus()
    seen = []

    def boom(**_):
        raise RuntimeError("x")

    bus.subscribe(NOTE, boom)
    bus.subscribe(NOTE, lambda **kw: seen.append(kw["text"]))
    bus.emit(NOTE, text="still delivered")
    assert seen == ["still delivered"]
