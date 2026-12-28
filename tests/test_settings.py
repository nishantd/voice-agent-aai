import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

import main
from settings import Settings


def test_parameters():
    assert Settings().parameters("coach").language_codes == ["en"]
    params = Settings(delay=0, languages="en-es", terms=[" Café "], threshold=0.35).parameters("tutor")
    assert params.interruption_delay == 0
    assert params.vad_threshold == 0.35
    assert params.keyterms_prompt == ["Café"]
    assert params.language_codes == ["en", "es"]
    assert Settings(languages="auto").parameters("tutor").language_codes is None


@pytest.mark.parametrize("bad", [
    {"minimum": 1400}, {"delay": -1}, {"threshold": 1.01}, {"terms": ["x"]*11},
    {"terms": ["x"*51]}, {"languages": "x"}, {"api_key": "unexpected"},
])
def test_settings_validate(bad):
    with pytest.raises(ValidationError):
        Settings.model_validate(bad)


def test_invalid_config_does_not_start_stream(monkeypatch):
    monkeypatch.setattr(main, "KEY", "fake")
    with TestClient(main.app).websocket_connect(
        "/voice/tutor?configure=true", headers={"origin": "http://testserver"}
    ) as ws:
        ws.send_json({"delay": 1500})
        assert ws.receive_json()["type"] == "error"


def test_update_only_sends_changes_and_preserves_falsey_values():
    original = Settings(record=True, languages="en-es", terms=["Madrid"])
    new = original.updated({"delay": 0, "threshold": 0, "languages": "auto", "terms": []})
    assert new.record and new.source == "microphone"
    params = new.changes_from(original, "tutor")
    assert params.model_dump(exclude_none=True) == {
        "interruption_delay": 0, "vad_threshold": 0, "language_codes": [], "keyterms_prompt": [],
    }
    assert new.changes_from(new, "tutor") is None


@pytest.mark.parametrize("patch", [{"source": "file"}, {"record": True}, {"minimum": 1450},
                                   {"terms": ["A"]*11}, {"key": "unknown"}, {"delay": "100"}, None])
def test_invalid_live_updates(patch):
    with pytest.raises(ValueError):
        Settings().updated(patch)


def test_failed_update_preserves_previous_settings():
    import asyncio
    from unittest.mock import AsyncMock

    with main.Journal("tutor", Settings(), "test") as journal:
        stt, ws = AsyncMock(), AsyncMock()
        stt.set_params.side_effect = RuntimeError("private")
        asyncio.run(main.handle_control(ws, stt, journal, "tutor", '{"type":"settings","changes":{"delay":0}}'))
        message = ws.send_json.await_args.args[0]
        assert message["type"] == "settings_error" and "private" not in message["text"]
        assert journal.settings.delay == 500 and not journal.data["changes"]
