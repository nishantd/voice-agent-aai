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

    def socket(ws):
        sockets.append(ws)
        ws.on_message(lambda data: frames.append(len(data)))
        ws.send(json.dumps({"type": "ready"}))

    page.route_web_socket("**/voice/**", socket)
    page.goto(f"http://127.0.0.1:{port}")
    page.check("#patient")
    page.click("#start")
    page.wait_for_selector("#mic:visible")
    ws = sockets[0]
    assert ws.url.endswith("/voice/tutor?patient=true")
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
    page.click("#coach")
    page.click('[data-id="dc"]')
    page.click("#start")
    page.wait_for_selector("#mic:visible")
    assert "persona=dc" in sockets[-1].url
    assert page.is_hidden("#panel")
    page.click("#start")
    assert page.is_visible("#panel")
    assert not errors
