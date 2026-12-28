# Reproduce the measurements

Use the same project and model for comparison runs. Both live commands use AssemblyAI credit. The normal test suite runs offline with `uv run python -m pytest -q`.

## Tutor behavior

Run `uv run python -m evaluation.tutor --live` from the repository root. Review every reply in the JSON. Add `--holdout` for six more cases kept separate from the initial phrasebook. The twelve default cases include three context switches and independent requests in Spanish and French. A match requires an expected contiguous word group on a line tagged for the requested language. Matching ignores punctuation and case and preserves accents. Inspect plausible synonyms, negations, register and other mistakes manually.

The CLI waits 2.1 seconds between cases to reduce rate-limit pressure. That wait is outside the measured latency. It stops early for authentication errors and HTTP 429. Each independent case gets fresh conversation history. Follow-ups reuse the previous conversation. Latency includes the complete response, validation and any retry. Failed requests count as misses and have no latency sample. P50 and P95 are nearest ranks. With twelve timings the P95 is the maximum.

## Browser replay

Use a recording authorized for sending to AssemblyAI and downstream processing. The runner sends the selected file through a muted headless Chromium session connected to the **real local server**. It supplies a browser media stream, exercises the same worklet, WebSocket and playback scheduler as the app, and checks that the microphone track is released. The JSON omits transcript text and audio. The optional reference stays local.

The public speech fixture below comes from [Whisper's transcription tests](https://github.com/openai/whisper/blob/main/tests/jfk.flac). It is an excerpt of a US inaugural address with a long rhetorical pause. It exercises turn boundaries and overlapping speech. It is unrelated to tutoring. The recording is not bundled.

With FFmpeg, curl and [uv](https://docs.astral.sh/uv/) installed, run these in the checkout. Skip the Chromium installation if `chromium` is already on PATH.

```bash
uv run --group evaluation playwright install chromium
mkdir -p .venv/fixtures
curl -fLsS https://raw.githubusercontent.com/openai/whisper/main/tests/jfk.flac -o .venv/fixtures/jfk.flac
# SHA-256 for the original FLAC: 63a4b1e4c1dc655ac70961ffbf518acd249df237e5a0152faae9a4a836949715
ffmpeg -i .venv/fixtures/jfk.flac -ac 1 -ar 16000 .venv/fixtures/jfk.wav
echo 'And so my fellow Americans ask not what your country can do for you ask what you can do for your country' > .venv/fixtures/jfk.txt
uv run --group evaluation python main.py
```

In a second terminal run the following from the same directory.

```bash
uv run --group evaluation python -m evaluation.replay --live .venv/fixtures/jfk.wav \
  --reference .venv/fixtures/jfk.txt --repeat 3
```

Add `--patient` to replay the same file with the **Longer pauses** preset selected. Run `uv run --group evaluation python -m pytest -q` with Chromium installed for the offline browser test.

For new recordings use one mono 16 kHz PCM16 WAV per scenario, up to 60 seconds. Use separate reference files. Word error rate is word-level edit distance divided by the number of reference words across the entire clip. Splits are visible in the turn list even if WER is zero. For long pauses inspect whether the agent began too soon. An interrupted first stream can end before receiving a completion marker. The last reply must finish.

The current runner uses `signal_to_playback_ms` (browser signal to scheduled playback) for the top-level percentiles. The earlier browser-baseline.json used `playback_ms` (last recognized word to scheduled playback). See [timing definitions](../EVALUATION.md#timing-definitions) before comparing results. It includes network transport but excludes speaker hardware. The runner counts only measured starts in latency percentiles. Inspect the errors, turn list and counts before comparing distributions. Use controlled, labeled recordings to estimate interruption latency or true end-of-speech latency. Repeat runs of a single clip do not measure generalization.

## Paired speech recognition scenarios

Run these from the repository root using the fixture above or an approved recording. Each command opens two live STT sessions, sends the same WAV at real-time speed and changes the selected setting. No LLM or TTS is called. Each WAV must be one utterance of 60 seconds or less, mono 16 kHz PCM16. Supply a local UTF-8 reference transcript.

```bash
uv run python -m evaluation.scenarios pause .venv/fixtures/jfk.wav --reference .venv/fixtures/jfk.txt --live
uv run python -m evaluation.scenarios interrupt .venv/fixtures/jfk.wav --reference .venv/fixtures/jfk.txt --live
uv run python -m evaluation.scenarios switch mixed.wav --reference mixed.txt --target pero --target perro --live
uv run python -m evaluation.scenarios vocabulary lesson.wav --reference lesson.txt --target "Sagrada Família" --live
```

For the last two commands, record your own [scenario prompts](../CUSTOMER_PROBLEMS.md) and provide matching text. The reference stays local. Vocabulary targets go to the provider as keyterms in the second run. Use a single multiword target to require consecutive words in order. Count individual targets separately when there are intervening words. Check the reference and transcript order manually. First partial and final times start when streaming begins, including lead-in silence. Turn count can vary even if WER is zero. Repeat with the order counterbalanced before drawing conclusions.
