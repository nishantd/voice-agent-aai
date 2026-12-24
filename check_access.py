"""Read-only Gateway check. Never echo credentials or provider response bodies."""

import asyncio

import assemblyai as aai

from main import KEY, MODEL


async def check():
    if not KEY:
        raise SystemExit("Missing ASSEMBLYAI_API_KEY. Set it in the environment or local .env.")
    try:
        async with asyncio.timeout(15), aai.AsyncLLMGateway(api_key=KEY) as gateway:
            models = await gateway.models.list()
    except Exception as exc:
        code = getattr(exc, "status_code", None)
        if code in (401, 403):
            raise SystemExit(f"Gateway denied access ({code}). Check the project key and permissions.") from None
        raise SystemExit("Cannot list Gateway models. Check the network, project and API access.") from None
    names = sorted(model.id for model in models.data)
    if MODEL not in names:
        raise SystemExit("Set LLM_MODEL to an available JSON-capable chat model. Listed models: " + ", ".join(names))
    print(f"Gateway lists {MODEL}. Start a live session to verify streaming, chat and TTS.")


if __name__ == "__main__":
    asyncio.run(check())
