import pytest

from evaluation.scenarios import score, variants


def test_pause_cutoff_can_hide_in_an_accurate_transcript():
    result = score("How do I say bonjour?", ["bonjour"], ["How do I", "say bonjour"])
    assert result["wer"] == 0 and result["turn_count"] == 2


def test_mixed_language_targets_must_survive_in_order():
    result = score("Compare pero and perro", ["pero", "perro"], ["Compare pero and pero"])
    assert result["targets_present"] == 1 and result["targets_total"] == 2
    assert score("Un café", ["un café"], ["Café un"])["targets_present"] == 0


@pytest.mark.parametrize("scenario,field", [
    ("interrupt", "interruption_delay"), ("switch", "language_codes"), ("vocabulary", "keyterms_prompt")
])
def test_paired_requests_vary_one_parameter(scenario, field):
    (_, left), (_, right) = variants(scenario, ["Sagrada Família"])
    assert set(left) | set(right) == {field}
    assert left != right


def test_interruption_experiment_keeps_turn_silence_fixed():
    assert [p["interruption_delay"] for _, p in variants("interrupt", [])] == [0, 500]
