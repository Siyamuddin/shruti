import json
import math
import re
import shutil
import struct
import wave
from pathlib import Path
from tempfile import NamedTemporaryFile

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select

from .config import ROOT
from .http_api import DB, ResourceID, not_found
from .models import Article, AudioAsset

router = APIRouter()
SAMPLE_RATE = 12_000
SAMPLES = json.loads((ROOT / "data" / "fixtures" / "demo-passages.json").read_text())
MAX_IMPORT_BYTES = 50_000_000
RANGE = re.compile(r"bytes=(\d{0,19})-(\d{0,19})", re.ASCII)
VOICES = (
    ("arif", "আরিফ", "Arif", "শান্ত পুরুষ কণ্ঠ", "Calm male narrator"),
    ("nabila", "নাবিলা", "Nabila", "উষ্ণ নারী কণ্ঠ", "Warm female narrator"),
    ("farhan", "ফারহান", "Farhan", "পেশাদার সংবাদ পাঠক", "Professional newsreader"),
    ("mehjabin", "মেহজাবিন", "Mehjabin", "কথোপকথনের নারী কণ্ঠ", "Conversational female narrator"),
)


def within(root: Path, name: str) -> Path | None:
    # No user-controlled symlink is followed, even if its target has a WAV extension.
    path = root / name
    if (
        Path(name).name != name
        or path.is_symlink()
        or root.is_symlink()
        or root.parent.is_symlink()
    ):
        return None
    if not path.is_file() or path.suffix != ".wav":
        return None
    return path


def prepare_samples(settings):
    root = settings.data_dir / "audio" / "samples"
    if root.is_symlink() or root.parent.is_symlink():
        raise RuntimeError("Sample directories must not be symlinks")
    root.mkdir(parents=True, exist_ok=True)
    for sample in SAMPLES:
        target = root / f"{sample['id']}.wav"
        if within(root, target.name):
            continue
        # A one-second repeated waveform with smooth edges, quiet level, no speech.
        frames = b"".join(
            struct.pack(
                "<h",
                int(
                    2400
                    * math.sin(math.tau * sample["frequency"] * i / SAMPLE_RATE)
                    * min(1, i / 600, (SAMPLE_RATE - i - 1) / 600)
                ),
            )
            for i in range(SAMPLE_RATE)
        )
        with NamedTemporaryFile(dir=root, prefix=".tone-", suffix=".working", delete=False) as file:
            temporary = Path(file.name)
            try:
                with wave.open(file, "wb") as output:
                    output.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
                    for _ in range(sample["duration"]):
                        output.writeframesraw(frames)
                file.flush()
                temporary.replace(target)
            finally:
                temporary.unlink(missing_ok=True)


class Timing(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    paragraph_index: int = Field(ge=0)
    start_seconds: float = Field(ge=0)
    end_seconds: float = Field(gt=0)


class Narration(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    rights_note: str = Field(min_length=8, max_length=400)
    duration_seconds: float = Field(gt=0, le=600)
    paragraph_timings: list[Timing] | None = None

    @model_validator(mode="after")
    def check_timings(self):
        previous = 0.0
        for index, item in enumerate(self.paragraph_timings or ()):
            if (
                index != item.paragraph_index
                or not previous <= item.start_seconds < item.end_seconds <= self.duration_seconds
            ):
                raise ValueError(
                    "Timings must be sequential, non-overlapping, and within the WAV duration"
                )
            previous = item.end_seconds
        return self


def import_narration(settings, sample_id: str, source: Path, rights_note: str, timings=None):
    sample = next((sample for sample in SAMPLES if sample["id"] == sample_id), None)
    if sample is None:
        raise ValueError("Unknown original demo passage")
    if not source.is_file() or source.stat().st_size > MAX_IMPORT_BYTES:
        raise ValueError("Import requires a local PCM WAV file of at most 50 MB")
    with wave.open(str(source), "rb") as sound:
        if (
            sound.getnchannels() not in (1, 2)
            or sound.getsampwidth() != 2
            or not 8_000 <= sound.getframerate() <= 96_000
        ):
            raise ValueError("Use mono or stereo 16-bit PCM WAV at 8 to 96 kHz")
        samples = sound.getnframes()
        duration = samples / sound.getframerate()
        if (
            not 0 < duration <= 600
            or len(sound.readframes(samples))
            != samples * sound.getsampwidth() * sound.getnchannels()
        ):
            raise ValueError("Invalid or truncated WAV (maximum duration: ten minutes)")
    if timings is not None and len(timings) != len(sample["paragraphs"]):
        raise ValueError("When supplied, timings must cover every original paragraph")
    info = Narration(
        rights_note=rights_note.strip(), duration_seconds=duration, paragraph_timings=timings
    )
    root = settings.data_dir / "audio" / "samples"
    prepare_samples(settings)
    name = f"{sample_id.removesuffix('-tone')}-narration"
    temporary = root / f".{name}.working"
    temp_metadata = root / f".{name}.metadata.working"
    try:
        with temporary.open("xb") as out, source.open("rb") as original:
            shutil.copyfileobj(original, out)
        with temp_metadata.open("x") as meta:
            meta.write(info.model_dump_json())
        temporary.replace(root / f"{name}.wav")
        temp_metadata.replace(root / f"{name}.json")
    finally:
        temporary.unlink(missing_ok=True)
        temp_metadata.unlink(missing_ok=True)
    return name


def sample_catalog(root):
    for sample in SAMPLES:
        if within(root, f"{sample['id']}.wav"):
            yield {
                "id": sample["id"],
                "title": f"{sample['name']} — টেস্ট টোন (কথা নয়)",
                "description": "কৃত্রিম পরীক্ষামূলক শব্দ; কথ্য বর্ণনা বা খবর নয়। Synthetic WAV test tone, not speech or news.",
                "duration_seconds": sample["duration"],
                "is_demo": True,
                "paragraph_timings": None,
                "paragraphs": sample["paragraphs"],
            }
        name = sample["id"].removesuffix("-tone") + "-narration"
        metadata = root / f"{name}.json"
        if (
            within(root, f"{name}.wav")
            and not metadata.is_symlink()
            and metadata.is_file()
            and metadata.stat().st_size < 8_192
        ):
            try:
                record = Narration.model_validate_json(metadata.read_bytes())
            except ValueError:
                continue
            yield {
                "id": name,
                "title": f"{sample['name']} — নমুনা পাঠ",
                "description": "স্থানীয় অনুমোদিত নমুনা পাঠ; সংবাদ নয়। Locally imported authorized demo narration, not news.",
                "duration_seconds": record.duration_seconds,
                "is_demo": True,
                "paragraph_timings": [entry.model_dump() for entry in record.paragraph_timings]
                if record.paragraph_timings
                else None,
                "paragraphs": sample["paragraphs"],
            }


def send_wav(request, path):
    stats = path.stat()
    asked = request.headers.getlist("range")
    if asked:
        match = RANGE.fullmatch(asked[0]) if len(asked) == 1 else None
        valid = False
        if match:
            start, end = match.groups()
            valid = (
                bool(start) and int(start) < stats.st_size and (not end or int(end) >= int(start))
            ) or (not start and bool(end) and int(end) > 0)
        if not valid:
            raise HTTPException(
                416,
                "Only a satisfiable single byte range is supported",
                headers={"Content-Range": f"bytes */{stats.st_size}", "Accept-Ranges": "bytes"},
            )
    return FileResponse(
        path,
        media_type="audio/wav",
        stat_result=stats,
        headers={"Cache-Control": "private, max-age=300"},
    )


@router.get("/audio/samples")
def samples(request: Request):
    root = request.app.state.db.settings.data_dir / "audio" / "samples"
    return {
        "items": [
            {**sample, "audio_url": f"/api/v1/audio/samples/{sample['id']}/file"}
            for sample in sample_catalog(root)
        ]
    }


@router.get("/audio/samples/{sample_id}/file")
@router.head("/audio/samples/{sample_id}/file", include_in_schema=False)
def sample_file(sample_id: str, request: Request):
    root = request.app.state.db.settings.data_dir / "audio" / "samples"
    if any(item["id"] == sample_id for item in sample_catalog(root)) and (
        path := within(root, f"{sample_id}.wav")
    ):
        return send_wav(request, path)
    raise not_found("Audio sample")


def article_asset(db, article_id):
    if db.get(Article, article_id) is None:
        raise not_found("Article")
    return db.scalar(select(AudioAsset).filter_by(article_id=article_id, is_demo=False))


def asset_file(db, asset):
    if asset and asset.status == "ready" and asset.audio_path:
        return within(db.info["audio_root"] / "articles", asset.audio_path)
    return None


@router.get("/audio/{article_id}")
def article_audio(article_id: ResourceID, db: DB):
    asset = article_asset(db, article_id)
    ready_file = asset_file(db, asset)
    return {
        "status": asset.status
        if asset and (asset.status != "ready" or ready_file)
        else "unavailable",
        "audio_asset_id": asset.id if asset else None,
        "provider": asset.provider if asset else None,
        "voice_id": asset.voice_id if asset else None,
        "duration_seconds": asset.duration_seconds if ready_file else None,
        "audio_url": f"/api/v1/audio/{article_id}/file" if ready_file else None,
        "is_demo": False,
    }


@router.get("/audio/{article_id}/file")
@router.head("/audio/{article_id}/file", include_in_schema=False)
def article_audio_file(article_id: ResourceID, db: DB, request: Request):
    path = asset_file(db, article_asset(db, article_id))
    if path is None:
        raise not_found("Article audio")
    return send_wav(request, path)


@router.get("/voices")
def voices():
    return {
        "items": [
            {
                "id": spec[0],
                "name_bn": spec[1],
                "name_en": spec[2],
                "description_bn": spec[3],
                "description_en": spec[4],
                "status": "planned",
                "preview_url": None,
            }
            for spec in VOICES
        ]
    }
