"""Local, single-user AssemblyAI reference agent."""

import asyncio
import os
from contextlib import suppress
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
from fastapi.staticfiles import StaticFiles
from starlette.websockets import WebSocketState

from conversation import Conversation
from settings import Settings

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")
KEY = os.getenv("ASSEMBLYAI_API_KEY", "").strip()
MODEL = os.getenv("LLM_MODEL", "qwen3.5-4b-32k-fast")
app = FastAPI()


@app.get("/status")
def status():
    return {"configured": bool(KEY)}


def elapsed(start):
    return round((monotonic() - start) * 1000)


class Session:
    def __init__(self, ws, mode, gateway, tts):
        self.ws = ws
        self.chat = Conversation(mode)
        self.gateway = gateway
        self.tts = tts
        self.response = None
        self.last_turn = -1
        self.speaking = False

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
        await self.cancel()
        await self.ws.send_json({"type": "speech"})

    async def turn(self, _, event):
        text = event.transcript.strip()
        if self.chat.complete or event.turn_order <= self.last_turn or not text:
            return
        # Some models provide partial transcripts without SpeechStarted.
        await self.speech_started()
        if not event.end_of_turn:
            await self.ws.send_json({"type": "partial", "text": text})
            return
        self.speaking = False
        self.last_turn = event.turn_order
        await self.ws.send_json({
            "type": "user", "text": text,
            "end_ms": event.words[-1].end if event.words else None,
        })
        self.response = asyncio.create_task(self.answer(text))

    async def answer(self, text):
        stage = "LLM Gateway"
        try:
            async with asyncio.timeout(35):
                start = monotonic()
                lines = await self.chat.respond(text, self.gateway, MODEL)
                await self.ws.send_json({
                    "type": "reply", "lines": [line.model_dump() for line in lines],
                    "llm_ms": elapsed(start), "complete": self.chat.complete,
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
                                await self.ws.send_json({"type": "audio", "tts_ms": elapsed(start)})
                                first = False
                            await self.ws.send_bytes(data[:n])
                if first:
                    raise ValueError("Empty audio")
                await self.ws.send_json({"type": "done"})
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
            await self.ws.send_json({"type": kind, "text": text})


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

    closing = False

    async def ready(*_):
        await ws.send_json({"type": "ready"})

    async def process(_, event):
        if not closing:
            await session.turn(_, event)

    async def failed(_, error):
        if closing:
            return
        code = getattr(error, "code", None)
        await ws.send_json({"type": "error", "text": f"Transcription disconnected ({code or 'network'}). Check access and retry."})
        await ws.close()

    try:
        async with (
            aai.AsyncLLMGateway(api_key=KEY) as gateway,
            aai.AsyncTextToSpeech(api_key=KEY) as tts,
            AsyncRealTimeTranscriber(options) as stt,
        ):
            session = Session(ws, mode, gateway, tts)
            stt.on(RealTimeEvents.Begin, ready)
            stt.on(RealTimeEvents.SpeechStarted, session.speech_started)
            stt.on(RealTimeEvents.Turn, process)
            stt.on(RealTimeEvents.Error, failed)
            stt.on(RealTimeEvents.Termination, failed)
            try:
                await stt.connect(settings.parameters(mode))
                if ws.application_state != WebSocketState.CONNECTED:
                    return
                async with asyncio.timeout(600):
                    async for data in ws.iter_bytes():
                        if len(data) != 3200:  # 100 ms of mono PCM16 at 16 kHz
                            await ws.close(code=1003)
                            break
                        if not session.chat.complete:
                            await stt.stream(data)
            finally:
                closing = True
                await session.cancel()
    except WebSocketDisconnect:
        pass
    except Exception:
        with suppress(WebSocketDisconnect, RuntimeError):
            await ws.send_json({"type": "error", "text": "Session ended. Check access or start again."})
            await ws.close()


app.mount("/", StaticFiles(directory=ROOT / "static", html=True), name="static")

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=9000)
