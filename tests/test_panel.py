import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from conversation import Conversation, PANEL, ASIDES


@pytest.mark.parametrize("persona", list(PANEL))
def test_two_parody_questions_then_feedback(persona):
    def result(body):
        lines = [{"language":"english","text":t} for t in body]
        import json
        msg = SimpleNamespace(content=json.dumps({"lines":lines}))
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)])
    provider = Mock()
    provider.chat.completions.create = AsyncMock(side_effect=[
        result(["Who buys bread?"]), result(["Did they reorder?"]),
        result(["Strength: Evidence.", "Gap: Margin.", "Next step: Cite costs."])])
    chat = Conversation("coach", persona=persona)
    for i, text in enumerate(["bread", "cafes", "yes"]):
        lines = asyncio.run(chat.respond(text,provider,"model"))
        if i < 2:
            assert lines[0].text == ASIDES[persona][i]
            assert lines[1].text.endswith("?")
            assert PANEL[persona][i] in provider.chat.completions.create.call_args.kwargs["messages"][0]["content"]
        else:
            assert chat.complete and len(lines)==3
    final = provider.chat.completions.create.call_args.kwargs["messages"]
    assert all(joke not in str(final) for joke in ASIDES[persona])
    assert "Interviewer: Did they reorder?" in final[1]["content"]
    assert "Founder: cafes" in final[1]["content"]
    assert "Founder: yes" in final[1]["content"]


def test_invented_numeric_claim_retried():
    provider = Mock()
    def response(text):
        import json
        content = json.dumps({"lines": [{"text": text, "language": "english"}]})
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])
    provider.chat.completions.create = AsyncMock(side_effect=[
        response("Why did you lose 120 loaves?"), response("Who paid $50 for forecasts?"),
    ])
    chat = Conversation("coach", persona="pg")
    lines = asyncio.run(chat.respond("One customer pays $50 a month.", provider, "test"))
    assert lines[1].text == "Who paid $50 for forecasts?"
    assert "120" not in str(chat.history)
