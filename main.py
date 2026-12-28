"""Local, single-user AssemblyAI reference agent."""

import asyncio
import json
import os
from contextlib import suppress
from dataclasses import asdict
from pathlib import Path
from time import monotonic
from urllib.parse import urlsplit

import assemblyai as aai
import uvicorn
from assemblyai.streaming.v3 import (
    AsyncRealTimeTranscriber,
    RealTimeEvents,
    RealTimeTranscriberOptions,
)
from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.websockets import WebSocketState

from conversation import Conversation, Line
from recovery import CUE_DELAY, RESUME_WINDOW, PhraseRecovery
from settings import Settings
from journal import Journal, router

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")
KEY = os.getenv("ASSEMBLYAI_API_KEY", "").strip()
MODEL = os.getenv("LLM_MODEL", "qwen3.5-4b-32k-fast")
app = FastAPI()
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])
app.include_router(router)


@app.middleware("http")
async def private_sessions(request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/sessions"):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    return response


@app.get("/status")
def status():
    return {"configured": bool(KEY)}


def elapsed(start):
    return round((monotonic() - start) * 1000)


class Session:
    def __init__(self, ws, mode, gateway, tts, journal=None):
        self.journal = journal
        self.ws = ws
        self.chat = Conversation(mode)
        self.gateway = gateway
        self.tts = tts
        self.response = None
        self.last_turn = -1
        self.recovery = PhraseRecovery() if mode == "tutor" else None
        self.speech_at = None
        self.speaking = False

    async def emit(self, message):
        if self.journal:
            self.journal.event(message)
        await self.ws.send_json(message)

    async def cancel(self):
        if self.response:
            self.response.cancel()
            with suppress(asyncio.CancelledError):
                await self.response
            self.response = None

    async def speech_started(self, *_):
        if self.speaking or self.chat.complete:
            return
        self.speaking = True
        self.speech_at = monotonic()
        await self.cancel()
        await self.emit({"type": "speech"})

    async def turn(self, _, event):
        text = event.transcript.strip()
        if self.chat.complete or event.turn_order <= self.last_turn or not text:
            return
        # Some models provide partial transcripts without SpeechStarted.
        await self.speech_started()
        if not event.end_of_turn:
            await self.emit({"type": "partial", "text": text})
            return
        self.speaking = False
        self.last_turn = event.turn_order
        # Commit the fragment before starting cancellable guidance. New speech can
        # interrupt a cue even before its task has had a chance to run.
        progress = None
        if self.recovery:
            progress = self.recovery.accept(
                self.chat.practice_target, text, started=self.speech_at, finalized=monotonic(),
            )
        await self.emit({
            "type": "user", "text": text,
            "end_ms": event.words[-1].end if event.words else None,
            **({"practice": asdict(progress)} if progress else {}),
            **({"resume_ms": round(RESUME_WINDOW * 1000)} if progress and progress.remaining else {}),
        })
        self.response = asyncio.create_task(self.answer(text, progress))

    async def answer(self, text, progress=None):
        stage = "LLM Gateway"
        try:
            async with asyncio.timeout(35):
                waiting = progress is not None and progress.kind == "waiting"
                if waiting:
                    await asyncio.sleep(CUE_DELAY)
                    # Keep encouragement out of the model history and preserve the target.
                    lines = [Line(
                        language="english",
                        text="Take your time. You can finish the phrase when you're ready.",
                    )]
                    llm_ms = None
                else:
                    start = monotonic()
                    attempt = progress.heard if progress else text
                    lines = await self.chat.respond(attempt, self.gateway, MODEL)
                    llm_ms = elapsed(start)
                await self.emit({
                    "type": "reply", "lines": [line.model_dump() for line in lines],
                    "llm_ms": llm_ms, "complete": self.chat.complete,
                    "repeat_matched": not waiting and self.chat.repeat_matched,
                    **({"practice_cue": True} if waiting else {}),
                })
                stage = "speech synthesis"
                start = monotonic()
                first = True
                for line in lines:
                    config = aai.TTSConfig(
                        language=line.language, sample_rate=24000,
                        encoding="pcm_s16le", container="raw",
                    )
                    async with self.tts.stream(line.text, config) as stream:
                        tail = b""
                        async for chunk in stream:
                            data = tail + chunk
                            n = len(data) // 2 * 2
                            tail = data[n:]
                            if not n:
                                continue
                            if first:
                                await self.emit({"type": "audio", "tts_ms": elapsed(start)})
                                first = False
                            await self.ws.send_bytes(data[:n])
                if first:
                    raise ValueError("Empty audio")
                await self.emit({"type": "done"})
        except WebSocketDisconnect:
            return
        except aai.LLMGatewayError as exc:
            if exc.status_code == 429:
                await self.report("Gateway rate limit reached. Wait a minute, then repeat your turn.")
            elif exc.status_code in (400, 401, 403):
                await self.report("Check your API key and LLM_MODEL access.", fatal=True)
            else:
                await self.report("Gateway unavailable. Please repeat your turn.")
        except TimeoutError:
            await self.report(f"{stage} timed out. Please try again.")
        except Exception:
            if stage == "speech synthesis":
                await self.report("Audio unavailable. Read the reply above.")
            else:
                await self.report("No valid tutor or coach reply. Please try again.")

    async def report(self, text, fatal=False):
        # A failed generation leaves history intact. A failed synthesis still
        # leaves the completed text visible, including the last interview turn.
        kind = "error" if fatal or self.chat.complete else "warning"
        with suppress(WebSocketDisconnect, RuntimeError):
            await self.emit({"type": kind, "text": text})


async def handle_control(ws, stt, journal, mode, raw):
    message = json.loads(raw)
    if not isinstance(message, dict):
        raise ValueError("Expected a control message")
    if message.get("type") != "settings":
        journal.timing(raw)
        return
    try:
        updated = journal.settings.updated(message.get("changes"))
        params = updated.changes_from(journal.settings, mode)
    except ValueError:
        await ws.send_json({"type": "settings_error", "text": "Invalid settings. Previous values restored."})
        return
    if params is not None:
        try:
            # Uses the same ordered SDK write queue as audio frames. There is
            # no provider acknowledgement for UpdateConfiguration.
            await stt.set_params(params)
        except Exception:
            await ws.send_json({"type": "settings_error", "text": "Could not queue settings. Please retry."})
            return
    journal.change_settings(updated)
    await ws.send_json({"type": "settings", "version": journal.version})


@app.websocket("/voice/{mode}")
async def voice(ws: WebSocket, mode: str, patient: bool = False, configure: bool = False):
    origin = urlsplit(ws.headers.get("origin", ""))
    if origin.netloc != ws.headers.get("host") or mode not in ("tutor", "coach"):
        await ws.close(code=1008)
        return
    await ws.accept()
    if not KEY:
        await ws.send_json({"type": "error", "text": "Set ASSEMBLYAI_API_KEY and restart."})
        await ws.close()
        return
    settings = Settings(minimum=1100, maximum=1800) if patient else Settings()
    if configure:
        try:
            async with asyncio.timeout(8):
                settings = Settings.model_validate_json(await ws.receive_text())
        except WebSocketDisconnect:
            return
        except (TimeoutError, KeyError, ValueError):
            await ws.send_json({"type": "error", "text": "Check your advanced settings and try again."})
            await ws.close(code=1008)
            return
    options = RealTimeTranscriberOptions(api_key=KEY, connect_timeout=5, max_connection_retries=1)

    async def stream(journal):
        closing = False

        async def ready(*_):
            await ws.send_json({"type": "ready"})

        async def process(_, event):
            if not closing:
                await session.turn(_, event)

        async def warning(*_):
            if not closing:
                await session.emit({
                    "type": "stream_warning",
                    "text": "AssemblyAI reported a streaming warning. Check the results before comparing settings.",
                })

        async def failed(_, error):
            if closing:
                return
            code = getattr(error, "code", None)
            await session.emit({"type": "error", "text": f"Transcription disconnected ({code or 'network'}). Check access and retry."})
            await ws.close()

        async with (
            aai.AsyncLLMGateway(api_key=KEY) as gateway,
            aai.AsyncTextToSpeech(api_key=KEY) as tts,
            AsyncRealTimeTranscriber(options) as stt,
        ):
            session = Session(ws, mode, gateway, tts, journal)
            stt.on(RealTimeEvents.Begin, ready)
            stt.on(RealTimeEvents.SpeechStarted, session.speech_started)
            stt.on(RealTimeEvents.Turn, process)
            stt.on(RealTimeEvents.Warning, warning)
            stt.on(RealTimeEvents.Error, failed)
            stt.on(RealTimeEvents.Termination, failed)
            try:
                await stt.connect(settings.parameters(mode))
                if ws.application_state != WebSocketState.CONNECTED:
                    return
                async with asyncio.timeout(600):
                    while True:
                        packet = await ws.receive()
                        if packet["type"] == "websocket.disconnect":
                            break
                        try:
                            if packet.get("text") is not None:
                                await handle_control(ws, stt, journal, mode, packet["text"])
                                continue
                            data = journal.frame(packet["bytes"])
                        except (ValueError, KeyError):
                            await ws.close(code=1003)
                            break
                        if not session.chat.complete:
                            await stt.stream(data)
            finally:
                closing = True
                await session.cancel()

    try:
        with Journal(mode, settings, MODEL) as journal:
            await stream(journal)
    except WebSocketDisconnect:
        pass
    except Exception:
        with suppress(WebSocketDisconnect, RuntimeError):
            await ws.send_json({"type": "error", "text": "Session ended. Check access and session storage."})
            await ws.close()


@app.get("/yc", include_in_schema=False)
@app.get("/yc/", include_in_schema=False)
def pitch_coach():
    return FileResponse(ROOT / "static" / "index.html")


app.mount("/", StaticFiles(directory=ROOT / "static", html=True), name="static")

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=9000)
