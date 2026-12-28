"""Single-user session archive. No provider credentials or raw SDK events."""

import json
import os
import re
import wave
from array import array
from datetime import datetime, timezone
from pathlib import Path
from time import monotonic
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict

ROOT = Path(os.getenv("LINGO_SESSIONS_DIR", Path(__file__).parent / "sessions"))
router = APIRouter(prefix="/api/sessions")
active = set()


class Timing(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    turn: int
    patient: bool
    interrupted: bool
    endpoint_ms: int | None = None
    signal_to_final_ms: int | None = None
    llm_ms: int | None = None
    tts_ms: int | None = None
    signal_to_playback_ms: int | None = None
    playback_ms: int | None = None


class Journal:
    def __init__(self, mode, settings, model):
        self.started = monotonic()
        self.id = uuid4().hex
        self.folder = ROOT / self.id
        self.audio = None
        self.settings = settings
        self.speech_version = None
        self.data = {
            "id": self.id, "started": datetime.now(timezone.utc).isoformat(),
            "mode": mode, "model": model, "settings": settings.model_dump(),
            "status": "open", "changes": [], "turns": [], "notices": [], "duration_ms": 0,
        }

    def __enter__(self):
        self.folder.mkdir(mode=0o700, parents=True)
        # Keep the private files ignored even when another branch is checked out.
        (self.folder / ".gitignore").write_text("*\n", encoding="utf-8")
        self.save()
        if self.data["settings"]["record"]:
            self.audio = wave.open(str(self.folder / "conversation.wav"), "wb")
            self.audio.setparams((2, 2, 16000, 0, "NONE", ""))
        active.add(self.id)
        return self

    def __exit__(self, kind, exc, tb):
        active.discard(self.id)
        if self.audio:
            self.audio.close()
        self.data["status"] = "ended" if kind is None else "disconnected"
        self.save()

    def elapsed(self):
        return round((monotonic() - self.started) * 1000)

    def save(self):
        self.data["duration_ms"] = self.elapsed()
        temp = self.folder / "session.tmp"
        temp.write_text(json.dumps(self.data, ensure_ascii=False), encoding="utf-8")
        temp.replace(self.folder / "session.json")

    @property
    def version(self):
        return len(self.data["changes"]) + 1

    def change_settings(self, settings):
        if settings != self.settings:
            self.settings = settings
            self.data["changes"].append({
                "at_ms": self.elapsed(), "settings": settings.model_dump(),
            })
            self.save()

    def event(self, msg):
        turns = self.data["turns"]
        kind = msg["type"]
        if kind == "speech":
            self.speech_version = self.version
            return
        if kind == "user":
            turns.append({
                "at_ms": self.elapsed(), "text": msg["text"], "lines": [], "timing": {},
                "start_version": self.speech_version or self.version, "end_version": self.version,
                **({"practice": msg["practice"]} if "practice" in msg else {}),
            })
            self.speech_version = None
        elif kind == "reply" and turns:
            turns[-1]["lines"] = msg["lines"]
        elif kind in ("warning", "error", "stream_warning"):
            self.data["notices"].append({"at_ms": self.elapsed(), "text": msg["text"]})
        else:
            return
        self.save()

    def timing(self, raw):
        row = Timing.model_validate_json(raw)
        if not 1 <= row.turn <= len(self.data["turns"]):
            raise ValueError("Unknown turn")
        self.data["turns"][row.turn - 1]["timing"] = row.model_dump()
        self.save()

    def frame(self, data):
        if len(data) != (6400 if self.audio else 3200):
            raise ValueError("Invalid PCM packet")
        if self.audio:
            self.audio.writeframesraw(data)
            # Only the left (learner) channel goes to transcription.
            return array("h", data)[::2].tobytes()
        return data


def folder_for(key):
    path = ROOT / key
    if not re.fullmatch("[a-f0-9]{32}", key) or path.is_symlink() or not path.is_dir():
        raise HTTPException(404)
    return path


def read(key):
    folder = folder_for(key)
    path = folder / "session.json"
    if path.is_symlink():
        raise HTTPException(404)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data["id"] != key or not isinstance(data["turns"], list):
            raise ValueError
        audio = folder / "conversation.wav"
        data["playable"] = data["status"] != "open" and not audio.is_symlink() and audio.is_file()
        if data["status"] == "open" and key not in active:
            data["status"] = "disconnected"
        return data
    except (OSError, TypeError, KeyError, ValueError):
        raise HTTPException(404) from None


@router.get("")
def sessions(mode: Literal["tutor", "coach"] | None = None):
    rows = []
    if ROOT.exists():
        for folder in ROOT.iterdir():
            try:
                data = read(folder.name)
                if mode is not None and data["mode"] != mode:
                    continue
                rows.append({
                    **{k: data[k] for k in ("id", "started", "mode", "duration_ms", "playable", "status")},
                    "change_count": len(data.get("changes", [])),
                    "count": len(data["turns"]), "source": data["settings"]["source"],
                    "minimum": data["settings"]["minimum"], "maximum": data["settings"]["maximum"],
                })
            except (HTTPException, TypeError, KeyError):
                continue
    return sorted(rows, key=lambda row: row["started"], reverse=True)


@router.get("/{key}")
def session(key: str):
    return read(key)


@router.get("/{key}/audio")
def recording(key: str):
    if not read(key)["playable"]:
        raise HTTPException(404)
    return FileResponse(folder_for(key) / "conversation.wav", media_type="audio/wav")


@router.delete("/{key}")
async def remove_session(key: str, request: Request):
    if request.headers.get("origin") != str(request.base_url).rstrip("/"):
        raise HTTPException(403)
    folder = folder_for(key)
    if key in active:
        raise HTTPException(409)
    for name in ("conversation.wav", "session.json", "session.tmp", ".gitignore"):
        (folder / name).unlink(missing_ok=True)
    folder.rmdir()
    return Response(status_code=204)
