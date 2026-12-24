import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from conversation import Line
from evaluation.replay import word_errors
from evaluation.tutor import Case, matches, percentile, run


def test_word_errors_handle_insert_delete_and_substitute():
    assert word_errors("Un café, por favor.", "un cafe por favor")["edits"] == 1
    assert word_errors("Un café", "café")["wer"] == .5
    assert word_errors("Bonjour", "Bonjour tout le monde")["wer"] == 3
    assert word_errors("L'addition !", "l’addition")["wer"] == 0
    with pytest.raises(ValueError):
        word_errors("", "noise")


def test_lexical_score_requires_correct_language_and_whole_words():
    case = Case("Ask for coffee", "french", ("un café",))
    assert matches(case, [Line(language="french", text="Un café, merci.")])
    assert not matches(case, [Line(language="spanish", text="Un café")])
    assert not matches(case, [Line(language="french", text="Un caféier")])
    assert not matches(case, [Line(language="french", text="Café un")])


def test_nearest_rank():
    assert percentile([], .95) is None
    assert percentile([3, 1, 5, 2], .5) == 2
    assert percentile(list(range(1, 21)), .95) == 19


def test_errors_count_as_misses_but_do_not_bias_latency():
    reply = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(
        content='{"lines":[{"language":"spanish","text":"Gracias."}]}'
    ))])
    create = AsyncMock(side_effect=[ValueError("private response"), reply])
    gateway = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    case = Case("Thanks in Spanish", "spanish", ("gracias",))
    report = asyncio.run(run([case, case], gateway))
    assert report["matched"] == report["completed"] == 1
    assert "private response" not in str(report)
    assert report["p50_ms"] == report["rows"][1]["ms"]


@pytest.mark.parametrize("set_name, indices", [("CASES", {1, 3, 5}), ("HOLDOUT", {1, 3})])
def test_follow_ups_share_history_and_independent_cases_reset(monkeypatch, set_name, indices):
    from evaluation import tutor
    seen = []

    async def fake_respond(self, transcript, gateway, model):
        seen.append(self)
        return [Line(language="english", text="Sample")]

    monkeypatch.setattr(tutor.Conversation, "respond", fake_respond)
    cases = getattr(tutor, set_name)
    asyncio.run(run(cases, None))
    assert {i for i in range(1, len(seen)) if seen[i] is seen[i-1]} == indices


def test_published_timing_summaries_come_from_measured_playback_starts():
    import json
    from pathlib import Path

    results = Path(__file__).resolve().parents[1] / "evaluation" / "results"
    for path in results.glob("browser-*.json"):
        report = json.loads(path.read_text())
        key = "signal_to_playback_ms" if report.get("anchor") == "signal" else "playback_ms"
        times = [t[key] for r in report["runs"] for t in r["turns"] if t.get(key) is not None]
        assert report["playbacks"] == len(times) > 0
        assert report["p50_ms"] == percentile(times, .5)
        assert report["p95_ms"] == percentile(times, .95)
