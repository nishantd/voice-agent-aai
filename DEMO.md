# Lingo walkthrough for the take-home

Aim for 7 minutes 30 seconds. Use the same video for the founder exercise. Replace the suggested wording with your own and report live failures as they happen.

## Before recording

- Run `uv run python check_access.py --live` and `uv run python main.py`. Have the [results](RESULTS.md), [design](README.md#how-it-works) and [evaluation plan](EVALUATION.md) ready in browser tabs. Hide the dashboard, terminal environment and other private windows.
- Check the microphone and headphone output in Chrome on localhost. Do a complete rehearsal. Confirm the browser is recording both sides before starting the final take.
- Record the live conversation first. A noisy room can distort the signal-based clock. If playback fails, show what the transcript captured and check the session events. Label any prerecorded fallback explicitly.

## 0:00–0:30 · The customer decision

"The customer already has a language tutor. I want to find out whether switching speech providers helps learners finish a useful exercise. A learner may pause to find the next word. Does the agent let them finish?"

## 0:30–2:30 · One lesson

1. Start the language tutor and wait for Listening. Ask "How do I order a coffee in Spanish?" Point out the partial transcript and the Spanish repeat cue.
2. Repeat the actual phrase. Show the new suggested question after a match. Explain that the app checks the recognized words locally and cannot grade pronunciation.
3. Ask "And in French?" after repeating the Spanish. Listen for the same coffee order in French and repeat it. The app retains the previous phrase for this switch.
4. Ask for the next suggested phrase. Interrupt the English repetition cue with "How do I ask for a glass of water in Spanish?" Show the corresponding session event if playback was interrupted.
5. End the session and save the timings. If time allows, repeat a hesitant request with the **Longer pauses** preset selected.

## 2:30–3:40 · The engineering trade-off

Trace a single turn through the diagram. The browser captures microphone frames. Streaming transcription publishes partial words, then a finalized turn. A single session owns the reply task. New speech cancels its work and clears queued audio. Waiting for a validated reply lets us pick a voice per language, at the cost of waiting for the model's full answer.

Explain why the model was selected. A catalog listing alone did not mean this account could run the model. The live check verifies inference as well as session setup.

## 3:40–5:00 · What changed after testing

Show the [two timing profiles](RESULTS.md). Both recognized every reference word. The faster profile split an utterance at a pause. The slower one preserved the whole utterance. After the final segment, median wait rose from 887 milliseconds to about 2.2 seconds. Explain why this warrants a cohort test. The sample is one repeated English speech, with no learner accents or competitor data.

Show one language error, such as the distinction between bonsoir and bonne nuit. Describe the guidance added and why rerunning those same phrases measures regression rather than independent quality.

## 5:00–6:30 · How to win the evaluation

Ask which language pairs and breakdowns drive abandoned lessons. Propose replaying approved customer clips through both providers with the same downstream tutor and TTS. Break down exact target words, cutoffs, latency, successful practice and cost by learner proficiency and noise. Get bilingual reviews of meaning and register. Set numerical decision thresholds with the customer before running the benchmark. Move from shadow traffic to a limited randomized rollout only after passing guardrails. Keep rollback available.

## 6:30–7:30 · Founder exercise and close

Open [the separate pitch coach](http://localhost:9000/yc) directly. Give a short pitch such as "We help independent bakeries forecast tomorrow's bread orders." Answer each of its two questions concisely with a concrete example and a result. Use clearly fictional numbers for the demo. Show the three feedback lines. Close with the key decision you want the customer to make about a pilot. Leave 30 seconds of margin below the eight-minute limit.
