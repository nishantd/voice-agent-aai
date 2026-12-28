"""Offline browser checks. Install the evaluation group and Chromium to enable."""

import json
import socket
import threading
from pathlib import Path
from shutil import which

import pytest
import uvicorn

import main

playwright = pytest.importorskip("playwright.sync_api")


def test_browser_mute_barge_in_recovery_export_and_stop(tmp_path):
    with playwright.sync_playwright() as driver:
        chrome = which("chromium") or driver.chromium.executable_path
        if not Path(chrome).exists():
            pytest.skip("Run playwright install chromium")
        browser = driver.chromium.launch(executable_path=chrome, args=["--mute-audio"])
        # Serve the actual app so direct navigation and refresh exercise FastAPI routing.
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            server = uvicorn.Server(uvicorn.Config(main.app, log_level="warning", ws="none"))
            thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
            thread.start()
            try:
                exercise(browser.new_page(), listener.getsockname()[1], tmp_path)
            finally:
                browser.close()
                server.should_exit = True
                thread.join(timeout=5)


def exercise(page, port, tmp_path):
    page.set_default_timeout(5000)
    errors, frames, sockets = [], [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route("**/status", lambda route: route.fulfill(json={"configured": True}))
    page.add_init_script("""navigator.mediaDevices.getUserMedia = async () => {
        const ctx = new AudioContext();
        window.silent = ctx.createMediaStreamDestination();
        return silent.stream;
    }""")

    configurations, updates = [], []

    def socket(ws):
        sockets.append(ws)
        def receive(data):
            if isinstance(data, bytes):
                frames.append(len(data))
            elif json.loads(data).get("type") == "settings":
                patch = json.loads(data)["changes"]
                updates.append(patch)
                if patch == {"delay": 750}:
                    ws.send(json.dumps({"type": "settings_error", "text": "Could not queue settings."}))
                else:
                    ws.send(json.dumps({"type": "settings", "version": 1 + len(updates)}))
            elif "turn" not in json.loads(data):
                configurations.append(json.loads(data))
                ws.send(json.dumps({"type": "ready"}))
        ws.on_message(receive)

    page.route_web_socket("**/voice/**", socket)
    page.goto(f"http://127.0.0.1:{port}")
    assert page.locator("nav button").all_text_contents() == ["Language tutor", "Sessions"]
    assert page.locator("#coach").count() == 0
    assert "coach" not in page.inner_text("body").lower()
    assert "coffee in Spanish" in page.inner_text("#sample")
    page.click("#another")
    assert "bill in French" in page.inner_text("#sample")
    assert page.inner_text("#count") == "0 turns"
    assert page.locator("#patient").count() == 0
    page.click("#advanced summary")
    page.click('[data-preset="Longer pauses"]')
    page.click("#start")
    page.wait_for_selector("#mic:visible")
    ws = sockets[0]
    assert ws.url.endswith("/voice/tutor?configure=true")
    assert configurations[0]["minimum"] == 1100
    assert page.is_enabled("#minimum")
    assert page.is_enabled('[data-preset="Longer pauses"]')
    assert page.is_disabled("#record") and page.is_disabled("#exercise")
    page.click("#advanced summary")
    page.fill("#delay", "250")
    page.wait_for_function("current.version === 2")
    assert updates == [{"delay": 250}]
    page.fill("#threshold", "0.4")
    page.select_option("#languages", "en-es")
    page.fill("#terms", "Madrid, Café")
    page.press("#terms", "Enter")
    page.wait_for_function("current.settings.terms.length === 2")
    assert page.evaluate("current.settings.languages") == "en-es"
    assert page.evaluate("current.settings.threshold") == 0.4
    page.fill("#terms", "")
    page.press("#terms", "Enter")
    page.wait_for_function("current.settings.terms.length === 0")
    assert updates[-1] == {"terms": []}
    page.click('[data-preset="Fast response"]')
    page.wait_for_function("current.settings.maximum === 640")
    page.click('[data-preset="Longer pauses"]')
    page.wait_for_function("current.settings.minimum === 1100")
    assert updates[-1] == {"minimum": 1100, "maximum": 1800, "delay": 500}
    page.fill("#delay", "750")
    page.wait_for_function("document.querySelector('#liveStatus').textContent.includes('Could not queue')")
    assert page.input_value("#delay") == "500"
    assert len(sockets) == 1
    page.click("#advanced summary")
    page.click("#mic")
    assert page.inner_text("#state") == "Muted"
    page.click("#mic")

    def send(kind, **fields):
        ws.send(json.dumps({"type": kind, **fields}))

    assert "bill in French" in page.inner_text("#sample")
    send("speech")
    send("partial", text="private")
    page.wait_for_selector("#partial:visible")
    send("user", text="private transcript", end_ms=5)
    send("reply", lines=[{"language": "spanish", "text": "Hola"}], llm_ms=250, complete=False)
    send("audio", tts_ms=90)
    ws.send(bytes(24000 * 2 * 5))
    page.wait_for_function("document.querySelector('#state').textContent === 'Speaking'")
    assert page.text_content("#cue") == "Repeat in Spanish"
    assert "Hola" in page.inner_text("#sample")
    send("speech")
    send("user", text="second", end_ms=25)
    send("warning", text="Try again.")
    page.wait_for_function("document.querySelector('#state').textContent === 'Try again.'")
    assert page.evaluate("current.sources.size") == 0
    assert page.inner_text("#start") == "End session"
    page.click("#start")
    assert page.evaluate("silent.stream.getTracks()[0].readyState") == "ended"
    assert page.is_hidden("#liveStatus") and page.is_enabled("#record")
    with page.expect_download() as download:
        page.click("#export")
    path = tmp_path / "timings.json"
    download.value.save_as(path)
    rows = json.loads(path.read_text())
    assert len(rows) == 2 and rows[0]["interrupted"] and rows[0]["patient"]
    assert rows[0]["llm_ms"] == 250 and "private transcript" not in path.read_text()
    assert set(frames) == {3200}
    assert not errors

    page.click("#start")
    page.wait_for_selector("#mic:visible")
    ws = sockets[-1]
    send("user", text="Coffee in Spanish?", end_ms=10)
    target = "Un café, por favor."
    send("reply", lines=[{"language": "spanish", "text": target}], llm_ms=30, complete=False)
    page.wait_for_selector('#sample[lang="es"]')
    progress = dict(kind="waiting", language="spanish", heard="Un café.", target=target,
                    parts=1, remaining="por favor.")
    send("speech")
    send("user", text="Un café.", end_ms=20, practice=progress, resume_ms=12000)
    page.wait_for_function("document.querySelector('#cue').textContent === 'Continue in Spanish'")
    assert page.inner_text("#sample") == "“por favor.”"
    send("reply", lines=[{"language": "english", "text": "Take your time."}],
         practice_cue=True, repeat_matched=False, llm_ms=None, complete=False)
    send("audio", tts_ms=60)
    ws.send(bytes(24000 * 2 * 5))
    page.wait_for_function("document.querySelector('#state').textContent === 'Speaking'")
    assert page.inner_text("#sample") == "“por favor.”"
    assert page.is_hidden("#another")
    send("speech")
    send("partial", text="Por")
    page.wait_for_selector("#partial:visible")
    assert page.evaluate("current.sources.size") == 0
    assert page.evaluate("timings[1].interrupted")
    send("user", text="Por favor.", end_ms=30, practice=dict(
        progress, kind="recovered", parts=2, heard="Un café. Por favor.", remaining=""))
    send("reply", lines=[{"language": "english", "text": "The words match."}],
         repeat_matched=True, llm_ms=0, complete=False)
    page.wait_for_selector('#sample[lang="en"]')
    assert "train station" in page.inner_text("#sample")
    assert "And in French?" in page.inner_text("#tip")
    assert "train station" not in page.inner_text("#log")
    assert "Phrase completed across 2 turns" in page.inner_text("#log")
    assert page.is_visible("#another")
    send("speech")
    send("user", text="Un café.", end_ms=40, practice=progress, resume_ms=150)
    page.wait_for_selector("#another", state="hidden")
    page.wait_for_selector("#another:visible")
    assert page.inner_text("#sample") == "“Un café, por favor.”"
    page.click("#start")
    # A silent file ends before the first complete packet. Silence must continue
    # after it ends to let the recognizer finalize without using a microphone.
    import wave
    clip = tmp_path / "silence.wav"
    with wave.open(str(clip), "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", ""))
        wav.writeframes(bytes(1600))
    page.click("#advanced summary")
    page.click('[data-preset="Fast response"]')
    assert page.inner_text("#delayValue") == "0 ms"
    page.fill("#minimum", "1100")
    assert page.inner_text("#maximumValue") == "1100 ms"
    page.fill("#terms", "Montmartre, Café")
    assert page.is_hidden("#clip")
    assert "live replay" not in page.inner_text("body").lower()
    # Even a file restored by the browser must leave the microphone selected.
    page.set_input_files("#clip", clip)
    assert page.inner_text("#start") == "Start session"
    page.click("#start")
    page.wait_for_selector("#mic:visible")
    assert configurations[-1]["source"] == "microphone"
    page.click("#start")
    assert page.inner_text("#start") == "Start session"

    # Keep exercising the underlying file path with the controls explicitly unhidden.
    page.click("#advanced summary")
    page.evaluate("document.getElementById('replayControls').hidden = false")
    page.set_input_files("#clip", clip)
    page.evaluate("() => { navigator.mediaDevices.getUserMedia = () => { throw Error('unexpected mic') } }")
    frames.clear()
    page.click("#start")
    page.wait_for_selector("text=File finished · End after reply")
    page.wait_for_timeout(450)
    assert len(frames) >= 2 and set(frames) == {3200}
    assert configurations[-1]["terms"] == ["Montmartre", "Café"]
    assert configurations[-1]["source"] == "file"
    assert page.is_hidden("#mic")
    page.click("#start")
    assert not errors

    # Return to the default customer UI and inspect a recorded session.
    page.reload()
    cfg = configurations[-1]
    row = dict(id="a"*32, started="2026-04-23T17:15:00Z", mode="tutor", playable=True,
               count=1, status="ended", duration_ms=2100, **cfg)
    detail = dict(**row, settings=cfg, model="test", notices=[], turns=[dict(
        text="<button>unsafe</button>", at_ms=1010, lines=[],
        timing=dict(signal_to_playback_ms=800, interrupted=True),
    )])
    changed = dict(cfg, delay=500, terms=[])
    detail["changes"] = [dict(at_ms=750, settings=changed)]
    detail["turns"][0].update(start_version=1, end_version=2, practice=dict(
        progress, kind="recovered", parts=2, heard="Un café. Por favor.", remaining=""))
    other = dict(row, id="b"*32)
    page.route("**/api/sessions?mode=tutor", lambda r: r.fulfill(json=[row, other]))
    page.route("**/api/sessions/" + row["id"], lambda r: r.fulfill(json=detail))
    legacy = dict(detail, id=other["id"], turns=[])
    del legacy["changes"]
    page.route("**/api/sessions/" + other["id"], lambda r: r.fulfill(json=legacy))
    page.route("**/api/sessions/*/audio", lambda r: r.fulfill(path=clip, content_type="audio/wav"))
    page.click("#history")
    page.wait_for_selector("#report:visible")
    assert page.is_visible("#player")
    page.wait_for_function("document.querySelector('#player').readyState >= 1")
    assert "Learner on the left" not in page.inner_text("#listen")
    # Render isolated learner and agent samples, overlap and silence. Both
    # output channels should carry the same complete sequence without clipping.
    output = page.evaluate("""async () => {
        const context = new OfflineAudioContext(2, 4, 16000);
        const source = context.createBufferSource();
        source.buffer = context.createBuffer(2, 4, 16000);
        source.buffer.getChannelData(0).set([1, 0, 1, 0]);
        source.buffer.getChannelData(1).set([0, -0.5, 1, 0]);
        centerVoices(source, context.destination);
        source.start();
        const buffer = await context.startRendering();
        return [0, 1].map(i => Array.from(buffer.getChannelData(i)));
    }""")
    assert output == [[0.5, -0.25, 1, 0]] * 2
    page.evaluate("document.querySelector('#player').play()")
    page.wait_for_function("playbackContext?.state === 'running' || document.querySelector('#player').ended")
    assert page.is_hidden("#prepare")
    assert "live replay" not in page.inner_text("body").lower()
    assert page.inner_text("#reviewTurns .learner") == "<button>unsafe</button>"
    assert page.locator("#reviewTurns button").count() == 0
    assert "800 ms" in page.inner_text("#stats")
    assert "Set 2 · 0.75 s" in page.inner_text("#changes")
    assert "Interruption delay 0 ms → 500 ms" in page.inner_text("#changes")
    assert "changed during turn" in page.inner_text("#reviewTurns")
    assert "Phrase completed across 2 turns" in page.inner_text("#reviewTurns")
    page.select_option("#compare", other["id"])
    page.wait_for_selector("#comparison .changed")
    assert "800 ms" in page.inner_text("#comparison")
    page.locator("#listing button").last.click()
    page.wait_for_selector("#reviewTurns", state="visible")
    page.wait_for_function("document.querySelector('#reviewTurns').textContent.includes('No finalized speech')")
    assert page.is_hidden("#changeHistory")
    page.evaluate("document.querySelector('#player').play()")
    page.wait_for_function("document.querySelector('#player').ended && playbackContext.state === 'suspended'")
    page.click("#exercise")
    assert page.is_hidden("#archive")
    assert page.is_visible("#practice")
    assert page.get_attribute("#exercise", "aria-pressed") == "true"

    page.goto(f"http://127.0.0.1:{port}/yc")
    page.reload()
    assert page.locator("nav button").all_text_contents() == ["Pitch coach", "Sessions"]
    assert page.is_hidden("#practice")
    assert "cafés" in page.inner_text("#empty")
    assert "Pitch your startup" in page.inner_text("#title")
    page.click("#start")
    page.wait_for_selector("#mic:visible")
    assert sockets[-1].url.endswith("/voice/coach?configure=true")
    assert page.inner_text("#state") == "Listening for your pitch"
    page.click("#start")
    page.click("#history")
    page.wait_for_selector("text=Start a session to see transcripts", state="visible")
    assert page.locator("#listing button").count() == 0
    page.click("#exercise")
    assert page.is_visible("#empty") and page.is_hidden("#practice")
    assert not errors
