import json
import wave
from array import array

import pytest
from fastapi.testclient import TestClient

from journal import Journal, ROOT as DEFAULT_ROOT
from main import app
from settings import Settings

client = TestClient(app)
url = "/api/sessions"
origin = {"origin": "http://testserver"}


def test_archive_durable_before_close_without_audio():
    with Journal("tutor", Settings(), "test-model") as entry:
        assert entry.folder.parent != DEFAULT_ROOT
        endpoint = f"{url}/{entry.id}"
        assert client.delete(endpoint, headers=origin).status_code == 409
        assert entry.frame(bytes(3200)) == bytes(3200)
        entry.event({"type": "partial", "text": "deletable"})
        entry.event({"type": "user", "text": "<hello>"})
        entry.event({"type": "reply", "lines": [{"language": "spanish", "text": "Hola"}]})
        entry.timing(json.dumps(dict(turn=1, patient=False, interrupted=True)))
        entry.event({"type": "warning", "text": "Try again"})
        assert client.get(endpoint).json()["turns"][0]["text"] == "<hello>"
    res = client.get(endpoint)
    assert "deletable" not in res.text
    assert res.headers["cache-control"] == "no-store"
    assert res.json()["turns"][0]["timing"]["interrupted"]
    assert res.json()["notices"][0]["text"] == "Try again"
    assert client.get(endpoint + "/audio").status_code == 404
    assert not (entry.folder / "conversation.wav").exists()
    assert client.get(url).json()[0]["count"] == 1
    assert "<hello>" not in client.get(url).text
    assert client.delete(endpoint, headers={"origin": "https://example.com"}).status_code == 403
    assert client.delete(endpoint, headers=origin).status_code == 204
    assert client.get(url).json() == []


def test_stereo_archives_both_channels_and_transcribes_only_left():
    samples = array("h", [-20, 777] * 1600).tobytes()
    with Journal("coach", Settings(record=True), "model") as entry:
        endpoint = f"{url}/{entry.id}/audio"
        assert client.get(endpoint).status_code == 404
        assert entry.frame(samples) == array("h", [-20] * 1600).tobytes()
    with wave.open(str(entry.folder / "conversation.wav")) as wav:
        assert wav.getnchannels() == 2
        assert wav.getframerate() == 16000
        assert wav.readframes(1600) == samples
    assert client.get(endpoint, headers={"Range": "bytes=0-3"}).content == b"RIFF"
    assert client.delete(f"{url}/{entry.id}", headers=origin).status_code == 204
    assert not entry.folder.exists()


def test_invalid_frames_and_timings():
    with Journal("tutor", Settings(), "test") as entry:
        with pytest.raises(ValueError):
            entry.frame(bytes(6400))
        with pytest.raises(ValueError):
            entry.timing('{"turn":1,"patient":false,"interrupted":true}')
        with pytest.raises(ValueError):
            entry.timing('{"turn":0,"patient":true,"interrupted":false,"secret":"invalid"}')


def test_archive_boundaries(tmp_path):
    with Journal("tutor", Settings(), "test") as entry:
        root = entry.folder.parent
    (root / ("a"*32)).symlink_to(entry.folder, target_is_directory=True)
    assert client.get(f"{url}/{'a'*32}").status_code == 404
    assert client.get(f"{url}/invalid-id").status_code == 404
    assert client.get(url, headers={"host": "another.example"}).status_code == 400
    assert client.get(f"/sessions/{entry.id}/session.json").status_code == 404
    (entry.folder / "conversation.wav").symlink_to(tmp_path / "other")
    (tmp_path / "other").write_text("private")
    assert client.get(f"{url}/{entry.id}/audio").status_code == 404
    (entry.folder / "session.json").write_text("invalid")
    assert client.get(url).json() == []


def test_turns_link_to_timestamped_settings_without_overwriting_initial_values():
    with Journal("tutor", Settings(), "model") as entry:
        entry.event({"type": "speech"})
        new = entry.settings.updated({"minimum": 1100, "maximum": 1800})
        entry.change_settings(new)
        entry.change_settings(new)
        entry.event({"type": "user", "text": "one"})
        entry.event({"type": "speech"})
        entry.event({"type": "user", "text": "two"})
        entry.change_settings(new.updated({"terms": ["private"]}))
    assert client.get(url).json()[0]["change_count"] == 2
    assert "private" not in client.get(url).text
    data = client.get(f"{url}/{entry.id}").json()
    assert data["settings"]["minimum"] == 128
    a, b = data["changes"]
    assert a["settings"]["minimum"] == 1100 and a["settings"]["terms"] == []
    assert b["settings"]["terms"] == ["private"]
    assert 0 <= a["at_ms"] <= data["turns"][0]["at_ms"] <= b["at_ms"] <= data["duration_ms"]
    assert [(t["start_version"], t["end_version"]) for t in data["turns"]] == [(1, 2), (2, 2)]


def test_each_exercise_lists_only_its_own_sessions():
    with Journal("coach", Settings(), "test") as coach, Journal("tutor", Settings(), "test") as tutor:
        assert [row["id"] for row in client.get(url + "?mode=tutor").json()] == [tutor.id]
        assert [row["id"] for row in client.get(url + "?mode=coach").json()] == [coach.id]
        assert len(client.get(url).json()) == 2
        assert client.get(url + "?mode=other").status_code == 422
