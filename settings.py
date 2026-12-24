"""Validated controls sent once per session, before streaming audio."""

from typing import Annotated, Literal

from assemblyai.streaming.v3 import RealTimeParameters
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Term = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    minimum: int = Field(default=128, ge=100, le=1500)
    maximum: int = Field(default=1280, ge=400, le=3000)
    delay: int = Field(default=500, ge=0, le=1000)
    threshold: float = Field(default=0.2, ge=0, le=1)
    languages: Literal["default", "auto", "en", "en-es", "en-fr", "en-es-fr"] = "default"
    terms: list[Term] = Field(default_factory=list, max_length=10)
    record: bool = False
    source: Literal["microphone", "file"] = "microphone"

    @model_validator(mode="after")
    def check_pause(self):
        if self.minimum > self.maximum:
            raise ValueError("Minimum silence exceeds maximum")
        return self

    def parameters(self, mode):
        hints = self.languages
        if hints == "default":
            hints = "en-es-fr" if mode == "tutor" else "en"
        return RealTimeParameters(
            sample_rate=16000, speech_model="universal-3-5-pro",
            min_turn_silence=self.minimum, max_turn_silence=self.maximum,
            interruption_delay=self.delay, vad_threshold=self.threshold,
            language_codes=None if hints == "auto" else hints.split("-"),
            keyterms_prompt=self.terms or None,
        )
