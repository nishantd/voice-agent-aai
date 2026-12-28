# Lingo implementation and demo plan

Build a reference voice tutor for a language-learning customer evaluating a switch to AssemblyAI. The demo should let a learner ask for a phrase, try it and continue the conversation. The evaluation should establish which part of the pipeline improved and whether the learner benefitted.

## Scope and architecture

Run one Python process on the presenter's laptop. Open Chrome at http://localhost:9000. Development and automated tests can also run in Codex Cloud. AI requests require an internet connection and an AssemblyAI project key. No public deployment is needed.

1. Capture microphone audio in the browser and send 100 ms PCM frames over a WebSocket.
2. Use AssemblyAI streaming transcription with English, Spanish and French hints. Display partial transcripts and act on finalized turns. Clear playback and cancel pending responses on interruption.
3. Keep conversation history in memory. Ask the AssemblyAI LLM Gateway for short, language-tagged replies. Validate the output before speaking. The default model is qwen3.5-4b-32k-fast, verified with this project. It does not support response_format.
4. Stream AssemblyAI speech synthesis for each language in sequence. Show the transcript and timing events in the browser.
5. Reuse the pipeline for the optional founder exercise. Collect a pitch, ask two relevant follow-up questions one at a time, wait for both answers, then give a strength, a gap and a next step.

Direct SDK calls keep provider behavior visible for the evaluation. Waiting for the whole structured reply makes voice selection easier and adds latency. Measure it before optimizing. The [session review experiment](BRANCHES.md) adds a local archive and opt-in recording. Defer sign-in, public hosting, pitch scoring and phonetic grading.

## Build milestones and review order

| Stage | Budget | Review |
| --- | ---: | --- |
| Confirm provider access | 15 min | check_access.py and .env.example |
| Connect the voice pipeline | 35 min | static/capture.js, main.py, static/app.js |
| Implement phrase requests and repetition | 20 min | conversation.py |
| Instrument turn timing and interruptions | 25 min | Session in main.py and the browser event log |
| Check conversation behavior and design a comparison | 30 min | tests/test_agent.py and EVALUATION.md |
| Prepare the demo and run instructions | 25 min | README.md and checklist below |

These are planning estimates. Reserve another 30 minutes for recording within the 48-hour submission window. Keep the optional coach short.

## Verification checklist

- [x] Run offline tests covering turn handling, interruption, coaching, exact repeats and browser protocol.
- [x] Verify live Gateway responses for a Spanish coffee order, French follow-up, repeated phrases and the founder exercise.
- [x] Open authenticated transcription and TTS sessions. Send silent frames from Chromium to the real transcription connection in both modes.
- [x] Run recorded speech through the browser to real transcription, Gateway and TTS. Verify playback scheduling and interruption. See [results](RESULTS.md).
- [x] Add timing export, compare pause settings, test multilingual requests and prepare [the demo outline](DEMO.md).
- [ ] Test on a laptop with headphones. Check real microphone input, audible multilingual playback, pauses, interruptions, reconnection and session end.
- [ ] Run remaining accent and code-switching cases with consenting language learners. Review phrase quality with bilingual speakers.
- [ ] Compare providers on identical consented audio when incumbent access is available. Agree on phrase accuracy, cutoff, latency, cost and task completion thresholds with the customer. Roll out gradually with rollback available.

## Video outline (under eight minutes)

- 0:00–0:30 — Explain the learner problem and migration decision.
- 0:30–2:45 — Order coffee, repeat the phrase, switch languages and try another suggested phrase. Demonstrate an interruption.
- 2:45–4:00 — Walk through the pipeline, timing panel and one failure found during testing.
- 4:00–6:45 — Explain the paired evaluation, actual observations, limitations and rollout criteria.
- 6:45–7:45 — Show the two-question founder interview and condensed feedback.

Submit the repository and video links together after confirming the reviewer can access both.
