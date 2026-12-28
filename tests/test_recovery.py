import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

import main
from conversation import Line
from journal import Journal
from recovery import RESUME_WINDOW, PhraseRecovery
from settings import Settings

COFFEE = Line(language="spanish", text="Un café, por favor.")


def accept(tracker, text, at=1, target=COFFEE):
    return tracker.accept(target, text, started=at, finalized=at + 0.5)


def test_multiple_breaks_and_normalized_spelling():
    tracker = PhraseRecovery()
    assert accept(tracker, "UN").remaining == "café, por favor."
    assert accept(tracker, "Cafe\u0301.", 3).remaining == "por favor."
    result = accept(tracker, "POR FAVOR!", 7)
    assert result.kind == "recovered" and result.parts == 3
    assert tracker.pending is None
    assert accept(tracker, "por favor", 8) is None


def test_apostrophes_and_repeated_whole_words():
    tracker = PhraseRecovery()
    target = Line(language="french", text="Un café, s’il vous plaît.")
    assert accept(tracker, "Un café", target=target).remaining == "s’il vous plaît."
    assert accept(tracker, "S'il vous plaît", 3, target).kind == "recovered"
    target = Line(language="spanish", text="Muy, muy bien.")
    accept(tracker, "Muy", 5, target)
    assert accept(tracker, "muy bien", 7, target).kind == "recovered"


@pytest.mark.parametrize("different", [
    "And in French?", "How do I ask for water in Spanish?", "por favor y gracias",
    "favor", "café", "Un cafe", "Un caf", "por supuesto",
])
def test_unrelated_or_inexact_input_discards_fragment(different):
    tracker = PhraseRecovery()
    accept(tracker, "Un café")
    assert accept(tracker, different, 4) is None
    assert accept(tracker, "por favor", 6) is None


def test_full_or_partial_restart_and_changed_target():
    tracker = PhraseRecovery()
    assert accept(tracker, COFFEE.text) is None
    accept(tracker, "Un", 2)
    new_start = accept(tracker, "Un café", 4)
    assert new_start.parts == 1 and new_start.heard == "Un café"
    restart = accept(tracker, COFFEE.text, 6)
    assert restart.kind == "restarted" and restart.parts == 1
    assert tracker.pending is None
    accept(tracker, "Un café", 8)
    other = Line(language="spanish", text="Un té, por favor.")
    assert accept(tracker, "por favor", 9, other) is None


def test_window_uses_speech_onset_and_expired_words_do_not_attach():
    tracker = PhraseRecovery()
    accept(tracker, "Un café")
    assert accept(tracker, "Por favor", 2 + RESUME_WINDOW) is None
    accept(tracker, "Un café", 20)
    result = tracker.accept(COFFEE, "por favor", started=20 + RESUME_WINDOW,
                            finalized=30 + RESUME_WINDOW)
    assert result.kind == "recovered"


def turn(text, order, final=True):
    return SimpleNamespace(transcript=text, end_of_turn=final, turn_order=order, words=[])


@pytest.mark.parametrize("phase", ["grace", "speaking", "finished"])
def test_completion_survives_cue_cancellation_or_finished_playback(phase, monkeypatch):
    monkeypatch.setattr(main, "CUE_DELAY", 60 if phase == "grace" else 0)

    async def scenario():
        started, cancelled = asyncio.Event(), asyncio.Event()

        @asynccontextmanager
        async def stream(text, config):
            async def chunks():
                yield bytes(4)
                if "Take your time" in text and phase == "speaking":
                    started.set()
                    try:
                        await asyncio.Event().wait()
                    finally:
                        cancelled.set()
            yield chunks()

        with Journal("tutor", Settings(), "test") as journal:
            ws = AsyncMock()
            session = main.Session(ws, "tutor", None, SimpleNamespace(stream=stream), journal)
            session.chat.practice_target = COFFEE
            await session.turn(None, turn("Un café.", 0))
            cue = session.response
            if phase == "speaking":
                await asyncio.wait_for(started.wait(), 1)
            elif phase == "finished":
                await asyncio.wait_for(cue, 1)
            assert session.chat.practice_target == COFFEE
            assert not session.chat.history
            # The first partial cancels a pending or streaming cue without
            # counting its words again when the final arrives.
            await session.turn(None, turn("Por", 1, final=False))
            if phase != "finished":
                assert cue.cancelled()
            if phase == "speaking":
                assert cancelled.is_set()
            await session.turn(None, turn("Por favor!", 1))
            await session.turn(None, turn("Por favor!", 1))
            await asyncio.wait_for(session.response, 1)
            assert session.chat.repeat_matched and session.chat.answered == 1
            assert session.chat.practice_target == COFFEE
            assert session.chat.history[0]["content"] == "Un café. Por favor!"
            first, second = journal.data["turns"]
            assert first["text"] == "Un café." and second["text"] == "Por favor!"
            assert first["practice"]["kind"] == "waiting"
            assert second["practice"]["kind"] == "recovered"
            assert "words match" in second["lines"][0]["text"]
            assert bool(first["lines"]) == (phase != "grace")
            replies = [call.args[0] for call in ws.send_json.await_args_list if call.args[0]["type"] == "reply"]
            assert [r["repeat_matched"] for r in replies] == ([True] if phase == "grace" else [False, True])

    asyncio.run(scenario())
