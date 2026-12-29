# What would make a language tutor switch voice providers?

**Lead with two learner complaints.** “The tutor jumps in while I’m thinking.” “It misses the one word that changes what I meant.” Both have precedents in real provider decisions. The customer’s current provider, failure rates and reasons for leaving are unknown. Use these as discovery questions for the [demo](DEMO.md).

**Customization, live updates and multilingual support appear across competing products.** The useful distinction is how well they work together. Can a beginner pause, finish a mixed-language request, hear a correct example and repeat it successfully without starting over? How much extra waiting does that cost a fluent speaker?

## What actually drove provider decisions?

The strongest match is [Super’s switch to AssemblyAI](https://www.assemblyai.com/customers/super). Its phone agents struggled with conversational timing and specialized terms. Its QA included short replies, language detection and background noise. Super reported roughly 30% lower transcription costs after switching to Universal-3 Pro Streaming. That saving applies to Super’s traffic and pricing. Our tutor uses a different model version.

| Customer and decision | What mattered in production | What to ask this customer |
| --- | --- | --- |
| [Anam evaluated Deepgram Flux against self-hosted recognition](https://deepgram.com/customers/anam) | The team measured unwanted interruptions alongside transcription latency, then had staff talk to the avatars. | When you extended the silence timeout, did complaints change from cutoffs to slow replies? |
| [Callers consolidated several speech engines onto Speechmatics](https://www.speechmatics.com/product/case-studies/callers-global-multilingual-voice-accuracy) | Inconsistent multilingual recognition and maintaining different stacks by market made expansion difficult. | Which language pairs or accents generate the most retries? Do they need separate integrations? |
| [Prosper AI evaluated providers on production calls](https://deepgram.com/customers/prosper-ai) | A setup that worked in pilots developed variable delays under load. Predictable failures mattered alongside accuracy. | Do learners wait longer at peak hours? What happens when the service stalls? |
| [Goodcall switched from ElevenLabs to Cartesia](https://www.cartesia.ai/customers/goodcall) | The team cared about time to first audio, voice quality and whether callers stayed to finish. This was a speech synthesis decision. | Is the delay before the transcript, during translation or while waiting for audible speech? |
| [Synthflow selected Deepgram](https://deepgram.com/customers/synthflow-ai) | Hosting, cost control and EU data residency mattered alongside speech quality. | Which regions, retention rules, concurrency limits or budgets could rule out a provider? |

These are vendor-published customer accounts. They document specific buying decisions and selection criteria. They cannot establish how often buyers switch for each reason or rank vendors on our audio.

**For a language product, the outcome is learning.** [Duolingo’s research on guided video calls](https://blog.duolingo.com/video-call-research-report/) assessed whether beginners could speak useful phrases. That suggests a follow-up study of unaided recall. For a short technical trial, use **first-attempt lesson completion** as a proxy. Count a success when the tutor teaches the intended phrase and correctly assesses the learner’s first repetition without a forced restart. A human reviewer checks the audio and meaning. Include abandoned attempts in the denominator and report false acceptance separately.

## Which capabilities distinguish the experience?

These three examples cover different layers. AssemblyAI and Deepgram supply streaming speech recognition here. OpenAI Realtime also manages spoken responses. The comparison describes documented controls, with no assumption that two similarly named controls behave identically.

| Capability | What is already available | Where a difference could matter |
| --- | --- | --- |
| Customization | [OpenAI Realtime](https://developers.openai.com/api/docs/guides/realtime-conversations) can update instructions during a call. [AssemblyAI](https://www.assemblyai.com/docs/streaming/prompting-and-keyterms) and [Deepgram Flux](https://github.com/deepgram/deepgram-python-sdk/blob/main/src/deepgram/listen/v2/types/listen_v2configure.py) expose vocabulary controls at the recognition layer. | Instructions change what the tutor says. Vocabulary hints change what it hears. Test whether a hint improves rare words **and** whether it makes the tutor accept a similar wrong answer. |
| In-session changes | [AssemblyAI](https://www.assemblyai.com/docs/streaming/updating-configuration-mid-stream) can change silence limits, speech sensitivity, interruption delay, keyterms and language hints over the existing connection. Flux exposes [turn thresholds and a timeout](https://github.com/deepgram/deepgram-python-sdk/blob/main/src/deepgram/listen/v2/types/listen_v2configure_thresholds.py). [OpenAI](https://developers.openai.com/api/docs/guides/realtime-vad) offers silence-based detection or semantic detection with adjustable eagerness. | Ask exactly what changes, when it takes effect, whether the stream reconnects and whether the lesson survives. AssemblyAI language changes take effect on the next turn. OpenAI locks the output voice once it has produced audio. |
| Language coverage | [AssemblyAI streaming](https://www.assemblyai.com/docs/streaming/multilingual-transcription) and [Flux Multilingual](https://deepgram.com/blog/introducing-flux-multilingual) both describe language hints, mid-session changes and switching languages within a sentence. | Score the actual language pairs, directions, accents and short responses. Test recognition, translation and spoken output separately. A long language list says little about the word “sin” inside an English question. |
| Interruptions | [LiveKit](https://docs.livekit.io/agents/logic/turns/) documents interruption handling and resuming speech after false stops. The recognizer, application and audio player all contribute. | Can the learner correct the tutor immediately? Does a cough or another speaker stop it? Does cancelled audio come back later? |
| Session review and testing | [LiveKit](https://docs.livekit.io/testing/observability/) supports traces and recordings. Its [testing guidance](https://docs.livekit.io/testing/overview/) separates conversational tests from audio runs. | Can support reproduce a bad lesson, locate the first failing stage and safely delete the recording? Can engineering turn the failure into a regression test? |

## Two tests to lead the evaluation

Start with “Can you play me a lesson where someone gave up? What did they intend to say, and what happened next?” Ask for a successful example from the same course. Choose the first test based on what broke.

### 1. Can a learner think without being cut off?

Say “How do I … order a coffee in Spanish?” Pause mid-question. Repeat on **Balanced** and **Longer pauses**. Then try a short, complete question with no hesitation. This exposes the cost of waiting when the learner really is done.

- Mark the intended end by listening to the recording. Count early transcript splits and audible early replies separately. An app can suppress a reply after a split.
- Compare median and 95th-percentile time from the true end of learner speech to first audible tutor speech. Keep the pause benefit and latency cost side by side.
- [Our existing test](RESULTS.md) replayed one English speech clip three times per setting. Default split 3/3 times and Longer pauses split 0/3. Both preserved 22/22 words. Median delay after the final segment rose from 887 to 2,187 ms, measured to **scheduled playback** in a muted browser. This establishes a tradeoff on one clip. It leaves learner experience and incumbent performance open.
- If “Un café” and “por favor” arrive as separate final transcripts, [the app can combine them](recovery.py) during repetition. Credit that recovery to the tutor and keep the original split in the recognition score.

### 2. Does the tutor hear the word that changes the lesson?

Ask “How do I say *sin azúcar* in French?” Then try *con azúcar*. A tutor that always answers *sans sucre* will fail the second test. Add short repetitions, accented speakers and a similar-sounding pair such as *pero* and *perro*.

1. Inspect the original transcript. Score whether the target words survived together and in order. Track meaning reversals separately from harmless punctuation errors.
2. Check the translation (*sans sucre* versus *avec du sucre*) and have a fluent listener judge the spoken example. A correct transcript can still lead to a bad lesson.
3. Repeat correctly, then deliberately substitute the wrong word. Measure both correct repetitions rejected and incorrect ones accepted. Matching transcript text alone cannot establish pronunciation quality.
4. Compare **Exercise default** (English, Spanish and French) with **No hints**. AssemblyAI’s [current guidance](https://www.assemblyai.com/docs/streaming/multilingual-transcription) warns that listing several languages can cause unexpected translations, especially with accents. Verify this on [our pinned model](settings.py) before changing defaults. Test vocabulary hints in a separate run so their effect is visible.

The [paired recognition runner](evaluation/README.md#paired-speech-recognition-scenarios) currently compares English-only with three hints for the switch scenario. The no-hints option is in the UI. The [text-only tutor results](RESULTS.md) cover answer generation. Mixed-language microphone accuracy still needs measurement.

## What else could decide the deal?

Use [Full-Duplex-Bench](https://arxiv.org/abs/2503.04721) for the distinction between pauses, brief acknowledgements, turn-taking and interruptions. [VoiceBench](https://arxiv.org/abs/2410.17196) motivates varying speakers, environments and content. Neither benchmark tests this tutor against the customer’s provider.

| Priority after discovery | How to test it |
| --- | --- |
| A learner needs to correct the tutor | Say “Actually, French” during playback. Measure from the first sound of the correction to the last audible tutor sample. Check that the old reply stays cancelled and the next answer uses the new language. |
| Background sound causes false stops | Repeat with a cough, a brief “mm-hmm” and competing speech. Report false stops per playback minute alongside missed genuine interruptions. **Interruption delay** changes when the first tentative transcript appears. It cannot identify who spoke. Test speaker isolation separately if required. |
| The agent forgets context or takes the wrong action | After the coffee order, ask “And in French?” Check that it keeps the order and changes the language. This tests conversation state. In a tool-using agent, also check the correct action, arguments, retries and handoff. |
| Quality drops under load or the service costs too much | At expected peak concurrency, track long waits, errors, disconnects and lost turns after reconnect. Divide total recognition, model, synthesis and infrastructure spend, including retries, by successful lessons. Account for migration and support costs separately. |
| Privacy or deployment rules block adoption | Verify regions, retention, consent, deletion and access for each processor and local session files. Confirm required limits, support and rollback options before a pilot. |

## How to make a fair switch decision

1. **Agree on a win before testing.** Ask for today’s completion and retry rates, the minimum improvement worth migrating for, and limits on wrong answers, long waits and cost. Treat deployment and privacy requirements as pass/fail.
2. **Compare matched inputs.** Use approved recordings with speaker-reviewed transcripts, intended boundaries and acceptable translations. Include successful lessons and failures. Tune each provider on the same development set, then freeze settings and score unseen speakers. For a recognition comparison keep the tutor, synthesis and player fixed. Use a separate full-product comparison if the incumbent only exposes a complete agent.
3. **Run live lessons too.** Alternate which provider learners try first. Blind reviewers to provider identity. A fixed recording cannot adapt to an agent that talks over it. Report paired wins and losses with sample sizes and uncertainty by language pair, proficiency, device and noise condition.
4. **Decide on outcomes.** Pilot only if the agreed improvement holds on unseen lessons and all limits are met. If recognition is already correct and translation or playback fails, fix that layer first. We have yet to benchmark the incumbent.
