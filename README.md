# Lingo · a voice tutor on AssemblyAI

Ask for a phrase in Spanish or French, listen, and repeat it back.

**Phrase recovery experiment** · [Compare branches and follow the demo](BRANCHES.md) · [Why a customer might switch](CUSTOMER_PROBLEMS.md)

## Finish a phrase across pauses

1. Ask “How do I order a coffee in Spanish?” If the tutor gives you “Un café, por favor,” say only “Un café” and wait for the transcript to finalize.
2. The right panel shows “por favor.” Finish immediately or wait for the tutor to say “Take your time” and speak over it. The cue stops when the app detects speech. You can also restart with the whole phrase.
3. Open **Sessions** after ending. Each finalized transcript keeps its original timing. A successful continuation is labeled **Phrase completed across 2 turns** (or more). The tutor checks the joined words once. The turn count still measures recognizer turns.

The app waits 1.25 seconds after a matching fragment before offering a cue. Speech detected within 12 seconds of the last matching fragment can continue the attempt, even if its transcript arrives later. After that window, repeat the whole phrase. Changing the pause sliders affects transcription timing. The two recovery intervals are separate app defaults in [recovery.py](recovery.py).

Recovery applies only when repeating a known tutor phrase. Words must match consecutively from the beginning, ignoring case and punctuation while keeping accents. A fresh prefix starts over. A different request, language switch or mismatch clears the unfinished attempt and goes through normal tutoring. There is no automatic joining of unrelated conversation, initial requests or founder answers. A transcript error can still prevent recovery.

## Session review and privacy

Every configured session saves finalized transcripts, replies, settings (including lesson terms), notices and turn timing on the machine running the Python server. Use only consented examples. Files are unencrypted, remain until deleted and are excluded from Git on this branch. Keep the app on loopback on a trusted single-user machine. Anyone with access to the local service can read the archive. The server stores each session under `sessions/<id>/session.json` by default. To relocate it, export `LINGO_SESSIONS_DIR` in the shell before starting Python.

**Save both voices** opts in to a stereo `conversation.wav` for one session. The learner is on the left and scheduled agent playback on the right, sampled at 16 kHz (about 3.8 MB/minute). Only the learner channel goes to transcription. The recording captures browser audio before the physical speakers, including interruptions. Headphones help avoid microphone echo. Stopping can discard a partial 100 ms packet. A hard crash may leave an incomplete WAV.

Open **Sessions** after ending. Refresh if the server is still saving. Select a session to inspect turns and play any recording locally. **Compare with** displays results side by side. Interruptions count scheduled playback cancelled by new speech. Playback timing is a browser estimate. The player centers both voices in both ears and preserves their timing. The original stereo WAV stays unchanged. Listening uses no AssemblyAI credit. **Delete session** removes the local files after confirmation. Provider retention is separate.

## Run on your laptop

Use Python 3.11+ and [uv](https://docs.astral.sh/uv/getting-started/installation/). Open a terminal in this checkout.

1. Run `uv sync --locked`. Copy `.env.example` to `.env` if you don't already have one.
2. Put a project key from the [AssemblyAI dashboard](https://www.assemblyai.com/dashboard) in `.env` as `ASSEMBLYAI_API_KEY`. You can also export it. Never put the key in browser code or commit the file. The project needs Streaming STT, LLM Gateway and TTS access and credit. Live sessions can incur charges.
3. Run `uv run python check_access.py` to verify the model listing. Use `uv run python check_access.py --live` to also request a tutor response and briefly open transcription and speech synthesis sessions. The live check may incur charges. It does not record speech or play audio.
4. Run `uv run python main.py`. Open [localhost:9000](http://localhost:9000) in Chrome, click **Start session**, allow the microphone and wait for **Listening**. Headphones reduce echo. Restart after changing environment variables.

The app binds to loopback for a single user. No public server, database, GPU, separate OpenAI key or telephony account is required. The microphone and speakers are on the browser device. Internet access is required for the AI services, even when running locally. Cloud secrets do not transfer to your laptop.

### Gateway access

The default is `qwen3.5-4b-32k-fast`. If you downloaded an earlier version, update `LLM_MODEL` in your local `.env` or remove that line to use the default. An existing environment value takes precedence over the file. The Gateway catalog can include models that your account cannot call. The default model accepts a temperature parameter but rejects `response_format`, so Lingo asks for JSON in the prompt and checks the structure in Python.

## Live playground

Open **Advanced settings** before starting or while connected. The three presets set both silence limits, interruption delay and speech threshold. To adjust only the pause timing, use the two silence sliders. Try “Actually, French” during a reply at 500 ms and 0 ms interruption delay. This changes when the recognizer emits an early partial. Speech events can also stop playback, so the slider is not an exact stopwatch. Language hints and keyterms apply to recognition.

Once the app is listening, release a slider, pick a preset or choose a language hint. For vocabulary, press Enter or leave the field to send your edits. Clear the field to remove the terms. The exercise, audio input and recording choice stay fixed until you end the session.

The app uses the AssemblyAI SDK's `set_params` on the open stream. **Queued** means the SDK accepted the update for transmission. AssemblyAI sends no separate acknowledgement. Language steering starts on the next turn. For cleaner comparisons, change one setting between utterances and repeat the same request.

Open **Sessions** after the exercise. Set 1 is the initial configuration. **Settings history** records later selections with elapsed time and old and new values. Each turn identifies the settings at speech detection and final transcript. A change during a turn can affect only part of the audio. The timestamps reflect server events and cannot pin down which audio frame first used the new value. Session-wide medians include all turns. For a controlled comparison with identical input audio, use the [evaluation harness](evaluation/README.md).

Read [customer hypotheses and blog sources](CUSTOMER_PROBLEMS.md) for the recommended demo order. [Paired scenario tests](evaluation/README.md) isolate transcription from the rest of the agent.

## Try it

Select **Advanced settings → Longer pauses** if you need more time to form a sentence. The longer setting requests a minimum of 1,100 ms and maximum of 1,800 ms of turn silence. Balanced explicitly requests 128 ms and 1,280 ms. Compare both with the same spoken prompt.

- Ask “How do I order a coffee in Spanish?” Repeat the Spanish, then ask “And in French?” Listen for a French rendering of the same request.
- The right panel shows what to say next. It displays the phrase to repeat and advances to a fresh question after a word match. **Another prompt** cycles through ten suggestions without sending text to the recognizer. Try interrupting a reply with a new phrase request and check whether playback stops.

## Optional founder interview

Open [localhost:9000/yc](http://localhost:9000/yc) directly. Give a short pitch and answer two follow-up questions, pausing after each answer. The coach gives a strength, a gap and one next step. Each finalized speech turn counts as one answer.

The customer demo at [localhost:9000](http://localhost:9000) has no link to the coach. Each page lists only its own sessions. Both use the same local storage and API. Anyone with local access can open either page.

The timing panel is blank until you speak. Expand **Session events** for the order of events. Use **Save timings** before starting another session to export a JSON file of timing and interruption data without audio or transcripts. If the UI says access is missing, check the project key and restart. For transcription failures verify WebSocket access to `streaming.assemblyai.com`. The US Gateway and TTS hosts are `llmgw.us.assemblyai.com` and `tts.us.assemblyai.com`. Browser microphone access requires localhost or HTTPS.

## How it works

```mermaid
flowchart LR
    A[Browser microphone] -->|100 ms PCM| B[FastAPI session]
    B --> C[AssemblyAI Streaming]
    C -->|partial words| D[Transcript]
    C -->|final turn| E[Conversation state]
    E <-->|prompt and validated reply| F[AssemblyAI LLM Gateway]
    E -->|one language per line| G[AssemblyAI TTS]
    G -->|24 kHz PCM via session| H[Browser playback]
    C -->|new speech| I[Cancel generation and clear playback]
```

```text
Browser microphone → AudioWorklet → FastAPI WebSocket → AssemblyAI streaming STT
    ↑                                                        ↓ finalized turn
Browser playback ← PCM stream ← AssemblyAI TTS ← validated lines ← LLM Gateway
```

- [Browser](static/app.js) sends 100 ms frames of 16 kHz PCM16, mono by default and stereo during recording. Mute disables the microphone track and sends silence to keep timing aligned. Muting leaves the provider session open. End the session to release it.
- [Server](main.py) uses the [AssemblyAI Python SDK](https://pypi.org/project/assemblyai/1.12.1/) directly. One WebSocket carries events and binary audio. This keeps the local demo to one process. WebRTC would be worth revisiting for unreliable networks. Streaming uses `universal-3-5-pro` with English, Spanish and French hints for tutoring. Partials update the UI. Only a new finalized turn triggers a response.
- [Conversation](conversation.py) sends the latest six exchanges and the current request to Gateway. It validates the complete JSON reply before speaking. This adds a wait for the full text but lets us select the right voice for each language and enforce the interview sequence. Invalid formatting gets one retry. An exact repeat of the last practice phrase skips the model call. The comparison ignores punctuation and case but preserves accents. TTS streams raw 24 kHz PCM in line order. New speech cancels pending work and clears scheduled playback.
- The conversation engine uses in-memory state per connection. The review archive persists separately. It sends audio to AssemblyAI and text to its Gateway, downstream model provider and TTS service. Review provider retention policies before using customer data. Sessions time out after ten minutes. There is no authentication for public deployment.

## Checks and limitations

Run `uv run python -m pytest -q` without credentials for mocked pipeline, interview, interruption, origin and missing-key checks. Then use the live script above to verify access, language quality and latency. A transcript can show word choice but cannot certify pronunciation. An interrupted reply can remain in text history even when only part played. Long pauses can split one founder answer into two turns.

Read [the measured results](RESULTS.md) or use [the eight-minute demo outline](DEMO.md). Run [the evaluation harness](evaluation/README.md) to test multilingual follow-ups or replay a recording through Chromium. See [the customer evaluation plan](EVALUATION.md) for measurements, comparison cases and rollout criteria.
