"""Keep a learner's repetition separate from the recognizer's turn boundaries."""

import re
import unicodedata
from dataclasses import dataclass
from typing import Literal

from conversation import Line, words

# Measured after an incomplete final transcript. Ordinary requests incur no delay.
CUE_DELAY = 1.25
RESUME_WINDOW = 12.0


@dataclass(frozen=True)
class Progress:
    kind: Literal["waiting", "recovered", "restarted"]
    parts: int
    heard: str
    target: str
    language: str
    remaining: str = ""


class PhraseRecovery:
    def __init__(self):
        self.pending: Progress | None = None
        self.deadline = 0.0

    def accept(self, target: Line | None, text: str, *, started: float, finalized: float) -> Progress | None:
        """Consume one final transcript. Only exact, consecutive words can extend an attempt."""
        previous, self.pending = self.pending, None
        if target is None:
            return None
        expected, incoming = words(target.text), words(text)
        if not incoming or not expected:
            return None

        if previous and (
            started > self.deadline
            or previous.target != target.text
            or previous.language != target.language
        ):
            previous = None

        heard, parts = text, 1
        if incoming == expected:
            # A complete restart always wins over appending a second copy.
            if not previous:
                return None  # Existing single-turn match.
            return Progress("restarted", 1, text, target.text, target.language)

        if previous:
            combined = words(previous.heard) + incoming
            if combined == expected[:len(combined)]:
                heard = previous.heard + " " + text
                parts = previous.parts + 1
                if combined == expected:
                    return Progress("recovered", parts, heard, target.text, target.language)

        # A new prefix starts over. Anything else goes through normal tutor handling.
        prefix = words(heard)
        if prefix != expected[:len(prefix)]:
            return None

        # Preserve the original spelling, apostrophes and punctuation in the reading cue.
        phrase = unicodedata.normalize("NFC", target.text)
        spans = list(re.finditer(r"\w+", phrase))
        if len(spans) != len(expected):
            # Case folding can change word boundaries in a proper noun.
            return None
        remaining = phrase[spans[len(prefix)].start():]
        self.pending = Progress("waiting", parts, heard, target.text, target.language, remaining)
        self.deadline = finalized + RESUME_WINDOW
        return self.pending
