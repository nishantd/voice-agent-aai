"""Offline browser checks. Install the evaluation group and Chromium to enable."""

import json
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from shutil import which

import pytest

playwright = pytest.importorskip("playwright.sync_api")


def test_browser_mute_barge_in_recovery_export_and_stop(tmp_path):
    root = Path(__file__).resolve().parents[1] / "static"
    handler = partial(SimpleHTTPRequestHandler, directory=str(root))
    with playwright.sync_playwright() as driver:
        chrome = which("chromium") or driver.chromium.executable_path
        if not Path(chrome).exists():
            pytest.skip("Run playwright install chromium")
        browser = driver.chromium.launch(executable_path=chrome, args=["--mute-audio"])
        with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                exercise(browser.new_page(), server.server_port, tmp_path)
            finally:
                server.shutdown()
                thread.join()
                browser.close()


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

    configurations = []

    def socket(ws):
        sockets.append(ws)
        def receive(data):
            if isinstance(data, bytes):
                frames.append(len(data))
            elif "turn" not in json.loads(data):
                configurations.append(json.loads(data))
                ws.send(json.dumps({"type": "ready"}))
        ws.on_message(receive)

    page.route_web_socket("**/voice/**", socket)
    page.goto(f"http://127.0.0.1:{port}")
    page.check("#patient")
    page.click("#start")
    page.wait_for_selector("#mic:visible")
    ws = sockets[0]
    assert ws.url.endswith("/voice/tutor?configure=true")
    assert configurations[0]["minimum"] == 1100
    assert page.is_disabled("#minimum")
    page.click("#mic")
    assert page.inner_text("#state") == "Muted"
    page.click("#mic")

    def send(kind, **fields):
        ws.send(json.dumps({"type": kind, **fields}))

    send("speech")
    send("user", text="private transcript", end_ms=5)
    send("reply", lines=[{"language": "spanish", "text": "Hola"}], llm_ms=250, complete=False)
    send("audio", tts_ms=90)
    ws.send(bytes(24000 * 2 * 5))
    page.wait_for_function("document.querySelector('#state').textContent === 'Speaking'")
    send("speech")
    send("user", text="second", end_ms=25)
    send("warning", text="Try again.")
    page.wait_for_function("document.querySelector('#state').textContent === 'Try again.'")
    assert page.evaluate("current.sources.size") == 0
    assert page.inner_text("#start") == "End session"
    page.click("#start")
    assert page.evaluate("silent.stream.getTracks()[0].readyState") == "ended"
    with page.expect_download() as download:
        page.click("#export")
    path = tmp_path / "timings.json"
    download.value.save_as(path)
    rows = json.loads(path.read_text())
    assert len(rows) == 2 and rows[0]["interrupted"] and rows[0]["patient"]
    assert rows[0]["llm_ms"] == 250 and "private transcript" not in path.read_text()
    assert set(frames) == {3200}
    assert not errors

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

    # Inspect saved timing and safely render untrusted transcript text.
    cfg = configurations[-1]
    row = dict(id="a"*32, started="2026-04-23T17:15:00Z", mode="tutor", playable=False,
               count=1, status="ended", duration_ms=2100, **cfg)
    detail = dict(**row, settings=cfg, model="test", notices=[], turns=[dict(
        text="<button>unsafe</button>", at_ms=1010, lines=[],
        timing=dict(signal_to_playback_ms=800, interrupted=True),
    )])
    other = dict(row, id="b"*32)
    page.route("**/api/sessions", lambda r: r.fulfill(json=[row, other]))
    page.route("**/api/sessions/" + row["id"], lambda r: r.fulfill(json=detail))
    page.route("**/api/sessions/" + other["id"], lambda r: r.fulfill(json=dict(detail, turns=[])))
    page.click("#history")
    page.wait_for_selector("#report:visible")
    assert page.inner_text("#reviewTurns .learner") == "<button>unsafe</button>"
    assert page.locator("#reviewTurns button").count() == 0
    assert "800 ms" in page.inner_text("#stats")
    page.select_option("#compare", other["id"])
    page.wait_for_selector("#comparison .changed")
    assert "800 ms" in page.inner_text("#comparison")
    page.click("#coach")
    assert page.is_hidden("#archive")
    assert not errors
