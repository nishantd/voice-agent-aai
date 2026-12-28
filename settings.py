"""Validated recognition controls and fixed audio settings."""

from typing import Annotated, Literal

from assemblyai.streaming.v3 import RealTimeParameters, RealTimeSessionParameters
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Term = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]


class Recognition(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    minimum: int = Field(default=128, ge=100, le=1500)
    maximum: int = Field(default=1280, ge=400, le=3000)
    delay: int = Field(default=500, ge=0, le=1000)
    threshold: float = Field(default=0.2, ge=0, le=1)
    languages: Literal["default", "auto", "en", "en-es", "en-fr", "en-es-fr"] = "default"
    terms: list[Term] = Field(default_factory=list, max_length=10)

    @model_validator(mode="after")
    def check_pause(self):
        if self.minimum > self.maximum:
            raise ValueError("Minimum silence exceeds maximum")
        return self

    def recognition(self, mode):
        hints = self.languages
        if hints == "default":
            hints = "en-es-fr" if mode == "tutor" else "en"
        return dict(
            min_turn_silence=self.minimum, max_turn_silence=self.maximum,
            interruption_delay=self.delay, vad_threshold=self.threshold,
            language_codes=[] if hints == "auto" else hints.split("-"),
            keyterms_prompt=self.terms,
        )

    def changes_from(self, previous, mode):
        # Explicit [] clears a hint or term list on an existing connection.
        old = previous.recognition(mode)
        changes = {k: v for k, v in self.recognition(mode).items() if v != old[k]}
        return RealTimeSessionParameters(**changes) if changes else None


class Settings(Recognition):
    record: bool = False
    source: Literal["microphone", "file"] = "microphone"

    def parameters(self, mode):
        return RealTimeParameters(
            sample_rate=16000, speech_model="universal-3-5-pro",
            **{k: v for k, v in self.recognition(mode).items() if v != []},
        )

    def updated(self, patch):
        if not isinstance(patch, dict) or patch.keys() - Recognition.model_fields.keys():
            raise ValueError("Only recognition controls can change during a session")
        return Settings.model_validate({**self.model_dump(), **patch})
