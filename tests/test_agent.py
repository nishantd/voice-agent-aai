import asyncio
import json
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

import main
from conversation import Conversation


def completion(*texts):
    lines = [{"language": "english", "text": text} for text in texts]
    message = SimpleNamespace(content=json.dumps({"lines": lines}))
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def gateway(*responses):
    provider = Mock()
    provider.chat.completions.create = AsyncMock(side_effect=responses)
    return provider


def test_interview_waits_for_each_answer_and_stops():
    provider = gateway(
        completion("Who buys your bread?"),
        completion("How many of those cafés reordered?"),
        completion("Strength: Real demand.", "Gap: Missing margin.", "Next step: Quantify profit."),
    )
    chat = Conversation("coach")
    for n, text in enumerate(["We bake bread", "Local cafés", "All four"], 1):
        assert not chat.complete
        result = asyncio.run(chat.respond(text, provider, "model"))
        assert len(result) == (3 if n == 3 else 1)
        assert chat.answered == n
    assert chat.complete
    assert provider.chat.completions.create.call_args.kwargs["messages"][-3]["content"] == "Local cafés"
    with pytest.raises(ValueError):
        asyncio.run(chat.respond("more", provider, "model"))


def test_bad_question_does_not_advance_coach():
    chat = Conversation("coach")
    invalid = completion("How many? And why?")
    with pytest.raises(ValueError):
        asyncio.run(chat.respond("hats", gateway(invalid, invalid), "model"))
    assert chat.answered == 0 and not chat.history


def turn(text, end=True, number=0):
    return SimpleNamespace(transcript=text, end_of_turn=end, turn_order=number, words=[])


def test_interruption_cancels_inflight_generation():
    async def scenario():
        ws = AsyncMock()
        provider = gateway()
        started = asyncio.Event()

        async def blocked(**kwargs):
            started.set()
            await asyncio.Event().wait()

        provider.chat.completions.create = blocked
        session = main.Session(ws, "tutor", provider, None)
        await session.turn(None, turn("hello"))
        await started.wait()
        task = session.response
        await session.speech_started()
        assert task.cancelled()
        assert session.chat.history == []

    asyncio.run(scenario())


def test_browser_contract(monkeypatch):
    class Stt:
        def __init__(self, options):
            self.events = {}

        def on(self, event, handler):
            self.events[event] = handler

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def connect(self, params):
            assert params.sample_rate == 16000
            assert "es" in params.language_codes
            await self.events[main.RealTimeEvents.Begin](self, None)

        async def stream(self, data):
            emit = self.events[main.RealTimeEvents.Turn]
            await emit(self, turn("How", False))
            await emit(self, turn("How do you say hello in Spanish?"))
            await emit(self, turn("How do you say hello in Spanish?"))

    @asynccontextmanager
    async def stream(text, config):
        assert config.language == "spanish"
        assert text == "Hola"

        async def chunks():
            yield bytes(1)
            yield bytes(3)

        yield chunks()

    reply = completion("Hola")
    reply.choices[0].message.content = reply.choices[0].message.content.replace("english", "spanish")
    llm = gateway(reply)
    tts = SimpleNamespace(stream=stream)

    @asynccontextmanager
    async def client(provider):
        yield provider

    monkeypatch.setattr(main, "KEY", "test-only")
    monkeypatch.setattr(main, "AsyncRealTimeTranscriber", Stt)
    monkeypatch.setattr(main.aai, "AsyncLLMGateway", lambda **kw: client(llm))
    monkeypatch.setattr(main.aai, "AsyncTextToSpeech", lambda **kw: client(tts))
    with TestClient(main.app).websocket_connect("/voice/tutor", headers={"origin":"http://testserver"}) as ws:
        assert ws.receive_json()["type"] == "ready"
        ws.send_bytes(bytes(3200))
        assert [ws.receive_json()["type"] for _ in range(5)] == ["speech", "partial", "user", "reply", "audio"]
        assert ws.receive_bytes() == bytes(4)
        assert ws.receive_json()["type"] == "done"
    assert llm.chat.completions.create.await_count == 1


def test_no_key_and_origin_checks(monkeypatch):
    monkeypatch.setattr(main, "KEY", "")
    client = TestClient(main.app)
    assert client.get("/").status_code == 200
    assert client.get("/status").json() == {"configured": False}
    assert client.get("/.env").status_code == 404
    with client.websocket_connect("/voice/tutor", headers={"origin":"http://testserver"}) as ws:
        assert ws.receive_json()["type"] == "error"
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/voice/tutor", headers={"origin":"https://other.example"}):
            pass


def test_repeat_uses_latest_language_and_skips_generation():
    spanish = completion("Un café, por favor.")
    french = completion("Un café, s'il vous plaît.")
    for response, language in [(spanish, "spanish"), (french, "french")]:
        msg = response.choices[0].message
        msg.content = msg.content.replace("english", language)
    provider = gateway(spanish, french)
    chat = Conversation("tutor")
    asyncio.run(chat.respond("How do I order a coffee in Spanish?", provider, "model"))
    asyncio.run(chat.respond("And in French?", provider, "model"))
    lines = asyncio.run(chat.respond("un café s’il vous plaît!", provider, "model"))
    assert "French" in lines[0].text and "words match" in lines[0].text
    assert provider.chat.completions.create.await_count == 2
    assert "response_format" not in provider.chat.completions.create.call_args.kwargs
    assert chat.history[-2]["content"] == "un café s’il vous plaît!"


def test_accent_changes_and_missing_words_are_not_exact_repeats():
    from conversation import words

    assert words("sí") != words("si")
    assert words("Un café") != words("Un café, por favor.")
    assert words("café") == words("CAFE\u0301!")


def test_combined_coach_feedback_is_split_into_three_spoken_lines():
    chat = Conversation("coach", answered=2)
    provider = gateway(completion("Strength: Three pilots. Gap: No baseline. Next step: Give a comparison."))
    lines = asyncio.run(chat.respond("Three pilots", provider, "model"))
    assert [line.text for line in lines] == [
        "Strength: Three pilots.", "Gap: No baseline.", "Next step: Give a comparison."
    ]
    assert chat.complete
