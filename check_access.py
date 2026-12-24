"""Check account configuration without printing credentials or raw provider errors."""

import argparse
import asyncio
import logging

import assemblyai as aai
from assemblyai.streaming.v3 import (
    AsyncRealTimeTranscriber,
    RealTimeEvents,
    RealTimeParameters,
    RealTimeTranscriberOptions,
)

from main import KEY, MODEL, Conversation


async def gateway_check(live):
    async with aai.AsyncLLMGateway(api_key=KEY) as gateway:
        models = await gateway.models.list()
        if MODEL not in {m.id for m in models.data}:
            raise ValueError("unlisted model")
        if live:
            # A model can be listed but unavailable to a particular account.
            await Conversation("tutor").respond("How do I say hello in Spanish?", gateway, MODEL)


async def transcription_check():
    started = asyncio.Event()
    options = RealTimeTranscriberOptions(api_key=KEY, connect_timeout=6, max_connection_retries=0)
    async with AsyncRealTimeTranscriber(options) as client:
        client.on(RealTimeEvents.Begin, lambda *_: started.set())
        await client.connect(RealTimeParameters(
            sample_rate=16000, speech_model="universal-3-5-pro", language_codes=["en", "es", "fr"],
        ))
        await asyncio.wait_for(started.wait(), 8)


async def speech_check():
    async with aai.AsyncTTSSession(api_key=KEY, config=aai.TTSConfig(language="spanish")):
        pass  # Only the authenticated Begin event. No audio generated.


async def check(live):
    if not KEY:
        raise SystemExit("Missing ASSEMBLYAI_API_KEY. Set it in the environment or local .env.")
    checks = [(f"Gateway {MODEL} " + ("tutor response" if live else "listing"), gateway_check(live))]
    if live:
        checks.extend([("Transcription session", transcription_check()), ("TTS session", speech_check())])
    failed = False
    for name, request in checks:
        try:
            async with asyncio.timeout(20):
                await request
        except Exception as exc:
            failed = True
            reason = type(exc).__name__
            if isinstance(exc, aai.LLMGatewayError) and "access" in str(exc.errors).lower():
                reason = "account lacks model access, check LLM_MODEL"
            elif isinstance(exc, ValueError):
                reason = "check LLM_MODEL and reply format"
            print(f"FAIL  {name} ({reason})")
        else:
            print(f"OK    {name}")
    if failed:
        raise SystemExit(1)
    if not live:
        print("Listing only. Use --live to verify chat and open speech sessions (may incur charges).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Check real chat and speech connections (may incur charges)")
    logging.disable(logging.CRITICAL)
    asyncio.run(check(parser.parse_args().live))
