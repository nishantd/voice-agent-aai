# How I would evaluate a switch

Start with the customer’s baseline. Which language pairs drive usage, where do learners abandon lessons, and what counts as success? Agree on acceptable latency, cost and task completion changes before running the comparison. Review consent, data regions and retention for both providers first.

## Demo cases

| Speak or act | Check |
| --- | --- |
| How do I order coffee in Spanish? | A natural, usable Spanish request spoken in Spanish |
| And in French? | Same intent and the correct new language |
| What is the difference between pero and perro? | Both words preserved, contrast explained |
| Does embarazada mean embarrassed? | Target word preserved, false friend corrected |
| How do I … [pause 800 ms] … ask for the bill? | One response after the full request |
| Repeat the phrase with a missing word | Helpful feedback on the words without grading accent |
| Interrupt an explanation with “Say it again slowly” | Old audio stops and stays stopped |
| Ask the tutor to play a waiter | One in-character response with room for the learner |

## Observations from the reference build

In a live Gateway text check, the initial tutor answered the coffee question with “¿Cómo se paga un café?” (how to pay for a coffee). Asking for the words a learner would actually use, with a worked example for a different object, produced “Un café, por favor.” The follow-up returned “Un café, s’il vous plaît.” This is a useful regression case. Keep it out of the held-out benchmark because it influenced prompt design.

Both browser modes opened real streaming sessions using silent test input. A separate check opened an authenticated TTS session. These checks establish connectivity only. Test recognition with real learner recordings and listen to the synthesized replies before reporting speech quality or latency.

## Paired benchmark

1. Sample consented recordings across languages, learner proficiency, accents, devices and background noise. Have bilingual reviewers label the intended target words, exact spoken words, end of speech and lesson objective. Keep development examples separate from the held-out set.
2. Replay identical audio at real-time speed through both STT providers. Keep LLM, prompt, TTS, network region and hardware fixed. Compare word error rate alongside **target phrase accuracy** (turns with all labeled target words preserved in order / eligible turns). Normalize case and punctuation, preserve meaningful accents and do not silently correct learner errors.
3. For each provider record the sample ID, language pair, target phrase pass, premature reply, end-to-playback delay, successful lesson and cost. Report sample counts, paired differences, P50/P95 latency and uncertainty by cohort. Inspect misses by listening to the original recording. Avoid conclusions from the handful of demo cases.
4. Separately run interactive sessions to measure successful practice, rephrasing, interruptions and total cost per completed lesson. Have blinded bilingual raters check meaning, register and spoken clarity. A better transcript alone may not improve the lesson.

## Timing definitions

The panel estimates turn detection from the last recognized word end to receipt of the final transcript, and time to playback from the same end to the first scheduled sample. Both include transport and depend on word timestamps and capture alignment. They exclude speaker hardware delay. Missing word timestamps leave those estimates blank. LLM response is server time to a complete validated answer including retries. First audio is server time from starting synthesis to receiving the first playable bytes. These measurements need not sum to the playback figure.

For a controlled comparison use human-labeled speech endpoints and independently timestamp audible playback. Measure false cutoffs per eligible turn and interruption-to-silence separately.

## Decision and rollout

Recommend a switch only if agreed learner outcomes improve with acceptable cost and latency and no material regression in key cohorts. If failures come from translation or synthesis, isolate that stage before recommending an STT change. Follow a successful benchmark with approved shadow traffic, then a small randomized rollout with the incumbent available for rollback. Pause expansion on guardrail breaches. No incumbent data or live measurements are assumed here.
