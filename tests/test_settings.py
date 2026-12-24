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
