"""Future TTS adapter boundary. No implementation can start inference in the MVP."""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

AudioStatus = Literal["unavailable", "pending", "generating", "ready", "failed", "cancelled"]


@dataclass(frozen=True)
class Capability:
    voices: tuple[str, ...]
    alignment: bool


@dataclass(frozen=True)
class GenerationRequest:
    authorized_text: str
    voice_id: str
    content_hash: str
    rights_reference: str


@dataclass(frozen=True)
class Job:
    id: str
    status: AudioStatus
    wav_path: Path | None = None
    duration_seconds: float | None = None
    alignment_path: Path | None = None


class TTSProvider(Protocol):
    def capabilities(self) -> Capability: ...
    async def generate(self, request: GenerationRequest) -> Job: ...
    async def status(self, job_id: str) -> Job: ...
    async def cancel(self, job_id: str) -> Job: ...


class MockTTSProvider:
    """A deterministic unavailable/cancelled test adapter with no output or jobs."""

    def capabilities(self) -> Capability:
        return Capability((), False)

    async def generate(self, request: GenerationRequest) -> Job:
        return Job(request.content_hash, "unavailable")

    async def status(self, job_id: str) -> Job:
        return Job(job_id, "unavailable")

    async def cancel(self, job_id: str) -> Job:
        return Job(job_id, "cancelled")
