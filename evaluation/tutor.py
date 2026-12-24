"""Run bilingual regression cases against the same conversation logic as the app."""

import argparse
import asyncio
import json
from dataclasses import dataclass
from math import ceil
from time import monotonic

import assemblyai as aai

from conversation import Conversation, words
from main import KEY, MODEL


@dataclass(frozen=True)
class Case:
    prompt: str
    language: str
    alternatives: tuple[str, ...]
    follow_up: bool = False


# Expected word groups are deliberately narrow, so humans can inspect misses.
CASES = [
    Case("How do I order a coffee in Spanish?", "spanish", ("un café",)),
    Case("And in French?", "french", ("un café",), follow_up=True),
    Case("How do I say thank you in Spanish?", "spanish", ("gracias",)),
    Case("How about in French?", "french", ("merci",), follow_up=True),
    Case("How do I say good night in French?", "french", ("bonne nuit",)),
    Case("Now in Spanish?", "spanish", ("buenas noches",), follow_up=True),
    Case("How do I ask for the bill in Spanish?", "spanish", ("la cuenta",)),
    Case("How do I ask for the bill in French?", "french", ("l'addition",)),
    Case("How do I say I am allergic to peanuts in Spanish?", "spanish",
         ("alérgico a los cacahuetes", "alérgica a los cacahuetes", "alérgico al maní", "alérgica al maní")),
    Case("What's the French for a table for two?", "french", ("table pour deux",)),
    Case("How do I ask where the train station is in Spanish?", "spanish",
         ("dónde está la estación", "dónde queda la estación")),
    Case("How do I ask where the train station is in French?", "french",
         ("où est la gare", "où se trouve la gare")),
]


# Kept separate from cases used while editing the tutor's phrasebook.
HOLDOUT = [
    Case("How do I say I am lost in French?", "french", ("je suis perdu", "je suis perdue")),
    Case("Could you say that in Spanish?", "spanish", ("estoy perdido", "estoy perdida", "me he perdido"), follow_up=True),
    Case("How do I ask for a glass of water in Spanish?", "spanish", ("vaso de agua",)),
    Case("And in French?", "french", ("verre d'eau",), follow_up=True),
    Case("How do I say see you tomorrow in French?", "french", ("à demain",)),
    Case("How do I say my name is Alex in Spanish?", "spanish", ("me llamo alex", "mi nombre es alex")),
]


def matches(case, lines):
    for line in lines:
        if line.language != case.language:
            continue
        tokens = words(line.text)
        for phrase in case.alternatives:
            target = words(phrase)
            if any(tokens[i:i + len(target)] == target for i in range(len(tokens))):
                return True
    return False


def percentile(values, fraction):
    """Nearest rank. Suppress estimates if no turns succeeded."""
    if not values:
        return None
    return sorted(values)[ceil(len(values) * fraction) - 1]


async def run(cases, gateway, interval=0):
    rows = []
    for case in cases:
        if rows and interval:
            await asyncio.sleep(interval)
        if not case.follow_up:
            chat = Conversation("tutor")
        row = {"prompt": case.prompt, "language": case.language, "match": False,
               "follow_up": case.follow_up}
        start = monotonic()
        try:
            async with asyncio.timeout(20):
                lines = await chat.respond(case.prompt, gateway, MODEL)
            row.update(ms=round(1000 * (monotonic() - start)), match=matches(case, lines),
                       reply=[line.model_dump() for line in lines])
        except Exception as exc:
            # Failed requests count against the success rate. Never record response bodies.
            row["error"] = type(exc).__name__
            if isinstance(exc, aai.LLMGatewayError):
                row["status"] = exc.status_code
                if exc.status_code in (401, 403, 429):
                    rows.append(row)
                    break
        rows.append(row)
    times = [r["ms"] for r in rows if "ms" in r]
    return {"model": MODEL, "cases": len(rows), "matched": sum(r["match"] for r in rows),
            "completed": len(times), "p50_ms": percentile(times, .5),
            "p95_ms": percentile(times, .95), "rows": rows}


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", required=True,
                        help="Send the scripted turns to AssemblyAI. Charges may apply.")
    parser.add_argument("--holdout", action="store_true", help="Use the six separate validation prompts")
    args = parser.parse_args()
    cases = HOLDOUT if args.holdout else CASES
    if not KEY:
        raise SystemExit("Missing ASSEMBLYAI_API_KEY")
    async with aai.AsyncLLMGateway(api_key=KEY) as gateway:
        report = await run(cases, gateway, interval=2.1)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report["completed"] != len(cases):
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
