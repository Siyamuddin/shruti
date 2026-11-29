import wave
from io import BytesIO

import pytest


def test_demo_samples_are_labelled_and_support_seek(client):
    response = client.get("/api/v1/audio/samples")
    assert response.status_code == 200
    samples = response.json()["items"]
    assert len(samples) >= 3
    sample = samples[0]
    assert sample["is_demo"] and "not speech or news" in sample["description"]
    assert sample["paragraph_timings"] is None
    file = client.get(sample["audio_url"])
    assert file.headers["content-type"] == "audio/wav"
    with wave.open(BytesIO(file.content)) as audio:
        assert audio.getnframes() / audio.getframerate() == sample["duration_seconds"]
    partial = client.get(sample["audio_url"], headers={"Range": "bytes=512-1023"})
    assert partial.status_code == 206
    assert partial.headers["content-range"] == f"bytes 512-1023/{len(file.content)}"
    assert partial.content == file.content[512:1024]
    assert client.head(sample["audio_url"]).headers["accept-ranges"] == "bytes"
    bad = client.get(sample["audio_url"], headers={"Range": "bytes=99999999-"})
    assert bad.status_code == 416
    assert bad.headers["content-range"] == f"bytes */{len(file.content)}"
    assert bad.json()["error"]["code"] == "invalid_range"


def test_news_has_no_synthetic_narration(client, articles):
    audio = client.get(f"/api/v1/audio/{articles[0]}").json()
    assert audio["audio_url"] is None and audio["status"] == "unavailable"
    assert client.get(f"/api/v1/audio/{articles[0]}/file").status_code == 404
    assert client.get("/api/v1/audio/samples/unknown/file").status_code == 404
    assert all(row["status"] == "planned" for row in client.get("/api/v1/voices").json()["items"])


def test_demo_import_validation_retains_only_real_timings_supplied(client, tmp_path):
    from app.audio import import_narration

    source = tmp_path / "fixture.wav"
    with wave.open(str(source), "wb") as file:
        file.setparams((1, 2, 12000, 0, "NONE", "not compressed"))
        file.writeframes(bytes(24000))
    settings = client.app.state.db.settings
    with pytest.raises(ValueError):
        import_narration(settings, "river-tone", source, "authorized for offline fixture only", [])
    timing = [
        {"paragraph_index": 0, "start_seconds": 0, "end_seconds": 0.5},
        {"paragraph_index": 1, "start_seconds": 0.5, "end_seconds": 1},
    ]
    assert (
        import_narration(
            settings, "river-tone", source, "authorized for offline fixture only", timing
        )
        == "river-narration"
    )
    records = client.get("/api/v1/audio/samples").json()["items"]
    sample = next(item for item in records if item["id"] == "river-narration")
    assert sample["paragraph_timings"] == timing and "rights_note" not in sample
    assert client.head(sample["audio_url"]).status_code == 200


def test_installed_sample_symlink_is_never_served(client):
    sample = client.get("/api/v1/audio/samples").json()["items"][0]
    audio_dir = client.app.state.db.settings.data_dir / "audio" / "samples"
    (audio_dir / f"{sample['id']}.wav").unlink()
    (audio_dir / f"{sample['id']}.wav").symlink_to(client.app.state.db.settings.db_path)
    assert client.get(sample["audio_url"]).status_code == 404
