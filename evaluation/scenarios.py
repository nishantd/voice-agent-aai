"""Replay one consented utterance twice, changing one recognition setting."""

import argparse
import asyncio
import json
import wave
from pathlib import Path
from time import monotonic

from assemblyai.streaming.v3 import (
    AsyncRealTimeTranscriber, RealTimeEvents, RealTimeParameters, RealTimeTranscriberOptions,
)

from conversation import words
from evaluation.replay import word_errors
from main import KEY

MODEL = "universal-3-5-pro"
LANGUAGES = ["en", "es", "fr"]


def variants(scenario, targets):
    if scenario == "pause":
        return [("balanced", {}), ("learner", {"min_turn_silence": 1100, "max_turn_silence": 1800})]
    if scenario == "interrupt":
        return [(f"{ms} ms", {"interruption_delay": ms}) for ms in [0, 500]]
    if scenario == "switch":
        return [("English hint", {"language_codes": ["en"]}), ("three hints", {"language_codes": LANGUAGES})]
    if scenario == "vocabulary" and targets:
        return [("unprompted", {}), ("keyterms", {"keyterms_prompt": targets})]
    raise ValueError("Vocabulary needs at least one --target")


def score(reference, targets, turns):
    transcript = " ".join(turns)
    tokens = words(transcript)
    hits = 0
    for target in targets:
        part = words(target)
        hits += any(tokens[i:i + len(part)] == part for i in range(len(tokens)))
    return {
        "turn_count": len(turns), "targets_present": hits, "targets_total": len(targets),
        **word_errors(reference, transcript),
    }


async def replay(data, settings):
    options = RealTimeTranscriberOptions(api_key=KEY, connect_timeout=6, max_connection_retries=0)
    params = {"language_codes": LANGUAGES, **settings}
    ready, failed = asyncio.Event(), asyncio.Event()
    turns, events = {}, {}

    def on_turn(_, event):
        if not event.transcript.strip():
            return
        kind = "final" if event.end_of_turn else "partial"
        events.setdefault(f"first_{kind}_ms", round((monotonic() - start) * 1000))
        if event.end_of_turn:
            turns[event.turn_order] = event.transcript

    def on_error(*_):
        failed.set()
        ready.set()

    async with AsyncRealTimeTranscriber(options) as client:
        client.on(RealTimeEvents.Begin, lambda *_: ready.set())
        client.on(RealTimeEvents.Error, on_error)
        client.on(RealTimeEvents.Turn, on_turn)
        await client.connect(RealTimeParameters(sample_rate=16000, speech_model=MODEL, **params))
        await asyncio.wait_for(ready.wait(), 10)
        start = monotonic()
        # Pace 100 ms packets and leave time for the last turn to finish before disconnect.
        for index in range(0, len(data) + 32000 * 3, 3200):
            if failed.is_set():
                raise RuntimeError("Transcription failed. Check project access and settings.")
            await asyncio.sleep(start + (index + 3200) / 32000 - monotonic())
            await client.stream(data[index:index + 3200].ljust(3200, b"\0"))
    if failed.is_set() or not turns:
        raise RuntimeError("No complete transcription. Inspect the recording and API access.")
    return list(turns.values()), events


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=["pause", "interrupt", "switch", "vocabulary"])
    parser.add_argument("wav", type=Path)
    parser.add_argument("--reference", required=True, type=Path)
    parser.add_argument("--target", action="append", default=[])
    parser.add_argument("--live", action="store_true", required=True, help="Uses paid streaming sessions")
    args = parser.parse_args()
    if not KEY:
        parser.error("Missing ASSEMBLYAI_API_KEY")
    reference = args.reference.read_text(encoding="utf-8")
    if not words(reference) or any(not words(t) or len(t) > 50 for t in args.target) or len(args.target) > 10:
        parser.error("Use nonempty reference text and up to ten terms of at most 50 characters")
    if args.scenario in ("switch", "vocabulary") and not args.target:
        parser.error("Provide at least one --target")
    with wave.open(str(args.wav), "rb") as wav:
        if (wav.getnchannels(), wav.getframerate(), wav.getsampwidth()) != (1, 16000, 2) or not 0 < wav.getnframes() <= 960000:
            parser.error("Use mono 16 kHz PCM16 of at most 60 seconds")
        data = wav.readframes(wav.getnframes())
    runs = []
    for name, settings in variants(args.scenario, args.target):
        turns, events = await replay(data, settings)
        runs.append({"variant": name, **score(reference, args.target, turns), **events})
    print(json.dumps({"scenario": args.scenario, "model": MODEL, "runs": runs}, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
