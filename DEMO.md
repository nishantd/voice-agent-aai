# Would switching providers help more learners finish a lesson?

**Rehearsal draft · 7 minutes 30 seconds including optional extra credit.** Blockquotes are spoken lines. The other text is for the presenter. Replace the two [working hypotheses](CUSTOMER_PROBLEMS.md) if discovery points elsewhere.

## Before recording

Run `uv run python check_access.py --live` and `uv run python main.py`. Open [Lingo](http://localhost:9000), [results](RESULTS.md) and the [architecture diagram](README.md#how-it-works). Use headphones and verify that the screen recording captures both voices. Hide private sessions and credentials. Start on **Balanced** with the default language hints. Only speak the learner prompts while the microphone is live. Mute during narration.

## 0:00–0:40 · Why replace a working provider?

> Before I ask you to replace a working voice system, I want to understand what’s making you consider a switch now. Can you play me a lesson where a learner gave up? What went wrong, and how often does that happen?
>
> For this demo, I’ll assume we’ve heard two complaints. “The tutor jumps in while I’m thinking.” And “When I mix languages, it misses the very words I’m trying to learn.” Let’s test both in one coffee order.

## 0:40–2:30 · X — The tutor cuts me off

Start a session. Wait for **Listening**. Pause for about a second at the ellipsis.

> How do I … order a coffee in Spanish?

Wait for the answer. Mute, open **Advanced settings**, and point to minimum and maximum silence. Describe what actually happened. If the request stayed together, show the recorded splits in the results section below.

> Did the tutor wait through the pause? AssemblyAI lets me tune when it first checks whether the thought is complete and how long it waits before ending the turn. I can change both while we’re connected.

Select **Longer pauses**. Wait for the update to queue. Unmute and repeat the same request with a similar pause. Listen for the exact Spanish answer. If it’s “Un café, por favor,” say “Un café,” wait for the tutor’s gentle cue, then say “por favor” over it. Adapt the split to the actual phrase. Mute after the reply.

> There are two ways to help here. AssemblyAI can give a learner more time. And even when it finalizes a fragment, our app can keep the exercise open. Look at the transcript for that last attempt. The app checks the combined words against the target. It can’t grade my pronunciation from text.

If both pieces stayed in a single transcript, say so. Only claim recovery if the app labels it **Phrase completed across 2 turns**.

## 2:30–3:40 · Y — The tutor loses the words that matter

Show **Language hints**. The tutor defaults to English, Spanish and French. Unmute and ask the following in one breath.

> How do I say “sin azúcar” in French?

Point to the learner transcript **before** discussing the answer. Look for *sin azúcar* inside the English question. Listen for a French equivalent such as *sans sucre*. Repeat the French answer. End the session and open **Sessions**.

> The phrase means “without sugar.” Losing “sin” would change the order, even if every other word were right. AssemblyAI supports switching languages within a sentence. The hints tell it which languages to expect. I’m checking whether both Spanish words survived, in order, and then whether the tutor taught the correct French.

If either check fails, show the actual text. A missing Spanish word points to recognition. Correct input followed by a poor translation points to the tutor. This is a live test case. The earlier text-only translation scores cannot establish mixed-language speech accuracy.

## 3:40–4:40 · What I built and why

Show the session’s original turns, settings history and playback timing, then the [diagram](README.md#how-it-works).

> The browser sends audio to AssemblyAI Streaming. Early transcripts let me show words as they arrive. When the learner speaks over the tutor, I cancel the response and stop queued audio. A finalized request goes through AssemblyAI’s LLM Gateway. I validate the answer and select the right speech synthesis language for each line. Waiting for that structure costs time, so I measure the delay all the way to scheduled playback.
>
> For repetition we already know the target. Matching the words locally skips another model call. Keeping the original speech turns in review lets us see whether the recognizer waited or the app helped the learner recover.

## 4:40–5:30 · What the timing experiment showed

Show the [six recorded trials](RESULTS.md#one-speech-clip-two-settings). Point to the word count, split count and last-segment timing.

> Here’s why I wouldn’t pick a provider on word accuracy alone. We replayed one English clip six times. Both settings got all 22 words right. The default split the thought in all three runs. Longer pauses kept it together in all three, but the median wait for the final reply rose from about 0.9 to 2.2 seconds.
>
> That extra 1.3 seconds might be a good trade for beginners. I’d want evidence before asking fluent learners to pay that cost. These trials compare two AssemblyAI settings on one clip. We still need your provider’s baseline.

## 5:30–6:30 · What would earn the switch?

> I’d ask your team to label where learners intended to finish and which words had to survive. We’d replay the same consented audio through both providers, keeping the tutor and voice fixed. How often did each system answer too early? And how often did it preserve every word of the target phrase?

| Customer problem | AssemblyAI capability to test | What would count as an improvement |
| --- | --- | --- |
| Learners get cut off | Turn detection and adjustable silence limits | Fewer replies before the learner finishes, within an agreed limit for slow replies |
| Mixed-language requests lose crucial words | Multilingual streaming and language hints | More requests preserve the exact target words in order, including short words that change meaning |

For a follow-up test, replay the same mixed-language clip with English hints alone and then with all three languages. [The paired test](evaluation/README.md#paired-speech-recognition-scenarios) can check the target with `--target "sin azúcar"`.

> Before the test, let’s agree on the improvement that would justify migration and how quickly 95 percent of replies need to begin. If the benchmark clears those thresholds, I’d pilot with a small group. Do more learners complete the exercise without restarting, at an acceptable cost per completion? If so, expand gradually. If one group gets worse, keep that group on the existing provider while we investigate.
>
> Could we start with a sample of failed lessons and successful ones from the same courses?

## 6:30–7:30 · Optional founder demo

Finish the customer pitch first. Open [the separate coach](http://localhost:9000/yc) directly.

> Here’s a different use of the same voice pipeline. Founders, you get two follow-up questions and one concrete way to improve your pitch.

Start the coach. Use a fictional example.

> We help independent bakeries predict tomorrow’s bread orders so they throw away fewer unsold loaves.

Answer the two actual questions one at a time. Keep each answer to one sentence. Show the strength, gap and next step. Leave 30 seconds of margin under eight minutes.
