"""Exercise the real app in Chromium using a prerecorded WAV as its microphone."""

import argparse
import base64
import json
import shutil
import wave
from pathlib import Path

from conversation import words
from evaluation.tutor import percentile

# Start the clip after the server is listening so setup cannot truncate the first word.
# The app still uses its own capture worklet, socket, decoder and playback scheduler.
MIC = """
async encoded => {
  const ctx = new AudioContext({sampleRate:16000});
  const mic = ctx.createMediaStreamDestination();
  const source = ctx.createBufferSource();
  source.buffer = await ctx.decodeAudioData(Uint8Array.from(atob(encoded), c=>c.charCodeAt(0)).buffer);
  source.connect(mic);
  navigator.mediaDevices.getUserMedia = async () => mic.stream;
  window.turnMeasurements = [];
  document.addEventListener("turn-timing", event => {
    window.turnMeasurements[event.detail.turn - 1] = event.detail;
  });
  window.playClip = async () => {
    await ctx.resume();
    source.start(ctx.currentTime + 0.25);
  };
  window.micStopped = () => mic.stream.getTracks()[0].readyState === "ended";
}
"""


def word_errors(reference, observed):
    """Minimum word edits against the reference, ignoring punctuation and case."""
    a, b = words(reference), words(observed)
    if not a:
        raise ValueError("Empty reference")
    prev = list(range(len(b) + 1))
    for i, token in enumerate(a, 1):
        row = [i]
        for j, other in enumerate(b, 1):
            row.append(min(prev[j] + 1, row[j - 1] + 1, prev[j - 1] + (token != other)))
        prev = row
    return {"edits": prev[-1], "reference_words": len(a), "wer": round(prev[-1] / len(a), 4)}


def replay(browser, audio, duration, reference, patient):
    page = browser.new_page()
    page.set_default_timeout(18000)
    turns, transcripts, errors = [], [], []
    page.on("pageerror", lambda _: errors.append("browser error"))

    def record(frame):
        if isinstance(frame, bytes):
            turns[-1]["pcm_bytes"] += len(frame)
            return
        event = json.loads(frame)
        kind = event["type"]
        if kind == "user":
            transcripts.append(event["text"])
            turns.append({"pcm_bytes": 0, "stream_finished": False})
        elif kind == "reply":
            turns[-1]["llm_ms"] = event["llm_ms"]
        elif kind == "audio":
            turns[-1]["tts_ms"] = event["tts_ms"]
        elif kind == "done":
            turns[-1]["stream_finished"] = True
        elif kind == "error":
            errors.append("provider error")

    page.on("websocket", lambda ws: ws.on("framereceived", record))
    try:
        page.goto("http://127.0.0.1:9000")
        page.evaluate(MIC, audio)
        if patient:
            page.click("#advanced summary")
            page.click('[data-preset="Longer pauses"]')
        page.click("#start")
        page.wait_for_function("document.querySelector('#state').textContent === 'Listening'")
        page.evaluate("playClip()")
        page.wait_for_timeout(1000 * duration + 1800)
        page.wait_for_function("""document.querySelector('#state').textContent === 'Listening'
            && document.querySelector('#count').textContent !== '0 turns'
            && window.turnMeasurements.at(-1)?.tts_ms != null""", timeout=35000)
        timings = page.evaluate("window.turnMeasurements")
        for index, row in enumerate(turns):
            if index < len(timings):
                row.update(timings[index])
        interrupted = sum(t["interrupted"] for t in timings)
        if len(timings) != len(turns):
            errors.append("timing count differs from transcript count")
        page.click("#start")
        if not page.evaluate("micStopped()"):
            errors.append("microphone left running")
        if not turns or not turns[-1]["stream_finished"] or not turns[-1]["pcm_bytes"]:
            errors.append("no complete final reply")
        result = {"turns": turns, "interruptions": interrupted, "errors": errors}
        if reference:
            result.update(word_errors(reference, " ".join(transcripts)))
        return result
    finally:
        page.close()


def main():
    from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wav", type=Path)
    parser.add_argument("--reference", type=Path, help="Local reference transcript for word error rate")
    parser.add_argument("--patient", action="store_true", help="Select the Longer pauses preset")
    parser.add_argument("--repeat", type=int, choices=range(1, 6), default=1)
    parser.add_argument("--live", action="store_true", required=True,
                        help="Send approved audio to AssemblyAI via the local app. Charges may apply.")
    args = parser.parse_args()
    with wave.open(str(args.wav), "rb") as wav:
        duration = wav.getnframes() / wav.getframerate()
        if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) != (1, 2, 16000) or not 0 < duration <= 60:
            parser.error("Use mono PCM16 WAV at 16 kHz, up to 60 seconds.")
    audio = base64.b64encode(args.wav.read_bytes()).decode()
    reference = args.reference.read_text().strip() if args.reference else None
    runs = []
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=shutil.which("chromium"), args=["--mute-audio"])
        for _ in range(args.repeat):
            try:
                runs.append(replay(browser, audio, duration, reference, args.patient))
            except PlaywrightTimeout:
                runs.append({"errors": ["timeout waiting for session or playback"], "turns": []})
        browser.close()
    times = [t["signal_to_playback_ms"] for r in runs for t in r["turns"]
             if t.get("signal_to_playback_ms") is not None]
    print(json.dumps({"anchor": "signal", "playbacks": len(times), "p50_ms": percentile(times, .5),
                      "p95_ms": percentile(times, .95), "runs": runs}, indent=2))
    if any(r["errors"] for r in runs):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
