# A correct transcript can still interrupt a learner

**Recommendation:** pilot AssemblyAI with both pause settings before switching providers. The short setting was faster. On the same recording, the longer setting prevented an early response every time. A learner who is searching for a word may value that extra time. Test the choice with actual learners.

## One speech clip, two settings

We replayed the same 11-second English inaugural-address excerpt three times per setting in muted Chromium on the cloud machine. The real app sent audio to AssemblyAI Streaming, called the Gateway and streamed synthesized replies back to the browser. The speaker paused mid-thought. For this test we treated the entire excerpt as a single intended turn.

| Measurement | [Default](evaluation/results/browser-default.json) | [Allow longer pauses](evaluation/results/browser-patient.json) |
| --- | ---: | ---: |
| Reference words correct per replay | 22/22 | 22/22 |
| Sessions split into two replies | 3/3 | 0/3 |
| Playbacks interrupted by resumed speech | 3 | 0 |
| Scheduled playback starts | 6 | 3 |
| Signal to playback P50, all starts | 915 ms | 2,187 ms |
| Signal to playback P95, all starts | 1,135 ms | 2,235 ms |
| Median wait after the **last** segment only | 887 ms | 2,187 ms |

The last row compares just the final reply in each session. Allowing longer pauses added about **1.3 seconds** at that point. Its requested minimum silence is 1.1 seconds and maximum is 1.8 seconds. Default delegates both to the recognizer. The agent stopped queued audio on each interruption. The experiment did not measure how quickly a person would hear silence.

**Why there are two clocks.** A delayed transcript can include a later word-end estimate. In the first longer-pause replay, the provider timestamp suggested 970 ms to playback. The browser estimated 2,131 ms from its last above-threshold microphone window. The UI shows the browser estimate and the export keeps both. The [initial prototype](evaluation/results/browser-baseline.json) used the provider clock only. See [timing definitions](EVALUATION.md#timing-definitions).

These are small, sequential runs on one recording, with the longer-pause setting run first in the final comparison. Nearest-rank P95 is the maximum here. The fixture tests timing and cancellation, not bilingual speech recognition or headset quality. Hearing the speaker output, checking pronunciation, and collecting distributions across real learners require separate tests.

## Does the tutor preserve the target phrase?

We sent **text** through the tutor code using `qwen3.5-4b-32k-fast` on AssemblyAI Gateway. The check requires specific consecutive words on a line tagged with the target language. It does not grade the whole response or speech quality.

| Run | Phrase matches | Valid replies | Response P50 | P95 |
| --- | ---: | ---: | ---: | ---: |
| [Initial development set](evaluation/results/tutor-baseline.json) | 10/12 | 12 | 256 ms | 515 ms |
| [Revised development set](evaluation/results/tutor-revised.json) | 12/12 | 12 | 236 ms | 341 ms |
| [Separate validation prompts](evaluation/results/validation.json) | 6/6 | 6 | 229 ms | 270 ms |

- The original response to “good night” was *bonsoir* (“good evening”). For a bedtime farewell, the intended phrase was *bonne nuit*. A second answer used the wrong Spanish article with a word for peanuts. A small phrasebook now supplies those distinctions. The revised development score includes examples used to tune the tutor.
- For short switches such as “And in French?”, the tutor now sends the most recent target phrase to a focused translation prompt. In the water example, *un vaso de agua* became *un verre d’eau*.
- An early validation run mistakenly reset the session before two follow-ups. We discarded it, fixed the harness and added tests for the session boundaries. Because we saw those prompts while debugging, the six validation cases are regression evidence. A customer comparison needs fresh, blinded examples.
- The tables are individual completed runs. Intermediate prompt experiments, a run with request errors and the invalid context run are excluded. Latency can vary with provider load, retries and response length.

## Customer decision

There is no incumbent benchmark in this repository. Ask the customer for consented learner recordings and agree on task-success, cutoff, latency and cost guardrails before testing. Start by changing only transcription. If both systems transcribe the right phrase but the lesson fails, inspect translation and spoken delivery before attributing the error to the speech recognizer.

[Reproduce the checks](evaluation/README.md) · [Design the paired comparison](EVALUATION.md) · [Demo outline](DEMO.md)

## Session review smoke test

We used the browser's file picker to send the same 22-word clip through the live pipeline with Longer pauses. We recorded both channels, played the stereo WAV in Chromium, loaded only the learner channel and repeated with Balanced. These are single observations from the review branch, separate from the six earlier trials.

| Setting | Finalized turns | Playback interruptions | Signal to playback after the final segment |
| --- | ---: | ---: | ---: |
| Longer pauses | 1 | 0 | 2,399 ms |
| Balanced | 2 | 1 | 847 ms |

The customer can see this comparison in **Sessions** after running their own pair. The test verified playback readiness, non-silent audio in both channels, word preservation, the interruption flag and the side-by-side comparison. The browser was muted. Audible quality and real microphone performance remain unverified.

## Mid-session settings smoke test

In one muted Chromium session, we used the browser microphone harness to stream the same public 11-second clip twice. We queued eight changes without reopening transcription. These included presets, a threshold adjustment, setting and clearing vocabulary and language hints, and the longer-pauses shortcut. Review showed all eight changes with the correct turn labels. The recording input remained the same and steering was off for both attempts.

| Settings at speech detection | Recognized turns | Playback interruptions | Signal to final transcript after last segment |
| --- | ---: | ---: | ---: |
| Set 8, 1,100–1,800 ms silence | 1 | 0 | 1,460 ms |
| Set 9, 128–1,280 ms silence | 2 | 1 | 344 ms |

This pair checks the live update path and illustrates the trade-off. It does not establish a general performance improvement. The timing here ends at the final transcript, earlier than the playback measurements above. The SDK queues updates without a separate acknowledgement from the recognizer.

## Phrase recovery across finalized turns

In two separate muted Chromium sessions, a synthetic microphone played “How do I order a coffee in Spanish?”, then “Un café” and “Por favor” as separate utterances. The test used the live AssemblyAI streaming recognizer, Gateway and speech synthesis services. The browser waited for the first fragment to finalize in both runs.

| When the learner continued | What the browser observed | Result |
| --- | --- | --- |
| As soon as the continuation prompt appeared | No cue audio was scheduled | Both transcripts matched the target together |
| During the spoken cue | Playback was interrupted when speech resumed | Both transcripts matched the target together |

Session review kept both transcripts in each run and labeled the recovered phrase. These are functional checks with synthetic speech, without a physical microphone, background speech or acoustic echo. The app's matching logic joins the words for evaluation. The two recognizer turns remain separate. The intentional wait before a cue contributes to playback timing, so compare cue timing separately from ordinary replies.

Run `uv run python -m pytest -q tests/test_recovery.py` for offline cases or follow [the manual exercise](README.md#finish-a-phrase-across-pauses) to try the overlap with a headset.
