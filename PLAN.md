# Lingo implementation and demo plan

## Next session · Start with the demo script

1. [ ] Finalize the [spoken demo script](DEMO.md) first. Open with why the customer would replace their provider. Confirm or revise the two [working hypotheses](CUSTOMER_PROBLEMS.md) and what improvement would justify switching.
2. [ ] Rehearse one café lesson with a headset. For **X**, show how turn detection handles a thinking pause and how the app recovers a split repetition. For **Y**, check that “sin azúcar” survives inside an English request before judging the French answer. Note any failures and adjust the script to match the evidence.
3. [ ] Time the complete walkthrough. Keep the customer decision and comparison criteria in the first 6½ minutes. Include the optional founder exercise only if the video stays under eight minutes.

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

## Recording and submission

Use the [timed run of show](DEMO.md) for the latest sequence. Submit the repository and video links together after confirming the reviewer can access both.
