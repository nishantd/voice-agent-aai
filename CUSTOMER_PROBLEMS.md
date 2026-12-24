# Why would a language tutor switch voice providers?

Start the customer call with three questions. What prompted this evaluation now? Can you play a failed lesson and a successful one from the same course? What measurable change would justify switching providers?

The brief leaves these answers open. The ranking below weighs the effect on learners, AssemblyAI's documented controls and what we can demonstrate fairly. Each item is a hypothesis. Change the order once the customer shares their baseline.

## 1. The tutor cuts learners off when they pause to think

**Learner impact.** A hesitant learner has to start over. An excessively long wait makes a fluent learner wonder whether the microphone worked.

**Show first.** Record “How do I … [pause] … order a coffee in Spanish?” Replay identical speech under balanced timing and longer pauses. Count premature responses and measure time from the last spoken segment to the first reply. AssemblyAI checks whether the thought looks complete after minimum silence and can wait up to maximum silence.

**Evidence.** In our [browser experiment](RESULTS.md), the same English speech clip split in three of three default trials and stayed intact in three of three longer-pause trials. The median wait after its final segment rose from 887 ms to 2,187 ms. One repeated speech is a mechanism check. Confirm the trade-off with real lessons by proficiency level.

## 2. The transcript loses the word the learner is asking about

**Learner impact.** Confusing *pero* and *perro* changes the entire lesson even if the surrounding English is perfect.

**Show next.** Record “What's the difference between pero and perro?” Use the language-switch scenario to compare English hints with English, Spanish and French hints. Check that both words survive in order. Repeat with a short French phrase and multiple speakers. Language hints steer recognition and still permit code-switching. Evaluate the transcript separately from the tutor's explanation.

## 3. Corrections feel slow or stop the tutor too easily

**Learner impact.** When a learner says “Actually, French,” they want an immediate response. A tutor that stops for every aside also disrupts practice.

**Show the mechanism.** Compare 0 and 500 ms interruption delay with the same input. The control changes the timing of an early partial. Our app uses the speech-start event or first transcript to stop its reply. The setting cannot identify the intended speaker. Measure false stops and time to stop during real overlap.

**Evidence.** With the public 22-word clip, the first partial arrived 537 ms and 1,038 ms from the start of streaming respectively. Both runs preserved all words. They yielded one and two turns respectively. This single pair includes lead-in silence and network delay. It cannot establish a false-interruption rate.

## 4. Lesson vocabulary is expensive to correct manually

**Test conditionally.** Replay a place name such as “Sagrada Família” with and without course keyterms. Also test similar words and clips containing none of the terms to detect over-bias. Only feature this if recognition improves on fresh recordings without introducing terms the learner never said.

## Keep competing speakers out of the headline demo

An airport announcement is speech. Raising the speech threshold can also lose quiet learner speech. AssemblyAI documents Voice Focus as a paid option with near-field and far-field modes. We have no paired airport recordings or verified benefit on this account. Keep it as a discovery topic. Test consented background speech, foreground speech and headset changes separately before making a claim.

## What AssemblyAI's writing supports

- [Turn detection and endpointing](https://www.assemblyai.com/blog/turn-detection-endpointing-voice-agent) explains how an incomplete thought can stay open across a short pause. [Streaming latency vs. turn detection](https://www.assemblyai.com/blog/streaming-stt-latency-vs-turn-detection) explains why the first partial, final transcript and first audible reply need separate clocks. This makes premature cutoffs a stronger opening demo than a speed claim.
- [Universal-3.5 Pro Realtime](https://www.assemblyai.com/blog/universal-3-5-pro-realtime) describes mid-sentence code-switching on the model used here. [Language steering](https://www.assemblyai.com/blog/fix-language-steering-streaming-transcription) describes how a borrowed word can steer a transcript into the wrong language. That motivates testing both the target word and the English around it.
- [Keyterms prompting](https://www.assemblyai.com/blog/streaming-keyterms-prompting) shows why supplying names is worth testing. Its benchmark covers a different model. None of the published gains are assumed for this app or the customer's audio.

## Evidence and decision

- [AssemblyAI streaming reference](https://github.com/AssemblyAI/assemblyai-skill/blob/main/skills/assemblyai/references/streaming.md) covers Universal-3.5 Pro timing presets, partials, language steering, keyterms and Voice Focus.
- [AssemblyAI reference agent](https://github.com/AssemblyAI/assemblyai-pipecat-reference-voice-agent) documents handling interruptions and steering vocabulary.
- [Tests](evaluation/README.md) and [our results](RESULTS.md) describe the scope and limitations of the measurements.

Keep the same speech, tutor, voice and network region for the incumbent comparison. Agree on improvement thresholds for target words and cutoffs, with guardrails for tail latency, cost per successful lesson and task completion. Recommend migration only after a paired benchmark and a controlled learner pilot.
