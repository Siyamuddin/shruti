# Audio and future TTS integration

## What ships now

Shruti does not install, download, or run AI models and does not create spoken news. The three WAVs are generated locally from original quiet waveforms for testing playback and seeking. The accompanying original Bengali passages in `data/fixtures/demo-passages.json` are not spoken in the tone and have no alignment. The four fictional voices have no playable preview. Real stories remain `unavailable` unless a future authorized provider produces a valid asset; a publisher RSS feed is not an audio-adaptation license.

### Import a separately authorized demo reading

Only import narration you recorded or have permission to use, and only for the matching original passage. Stop Shruti first. Example (replace the WAV path and rights note with your own):

```sh
./scripts/stop.sh
./scripts/import-demo-audio.sh river-tone ./my-river-reading.wav \
  --rights-note 'I recorded and authorize this local demonstration.'
./scripts/start.sh
```

Passage IDs are `river-tone`, `window-tone`, `lamp-tone`. Imported narration gets its own sample ID (e.g. `river-narration`), with no link to a news story. Input is 16-bit PCM WAV, mono or stereo, 8–96 kHz, up to 50 MB and 10 minutes. Optional `--timings path.json` takes an array of `{paragraph_index,start_seconds,end_seconds}`. Indices are zero-based, start/end are seconds, entries must cover all original paragraphs in order, intervals cannot overlap, and all times must fit the actual WAV duration. Do not supply invented alignments. Files and rights note are stored locally; the note is not exposed by the API.

## Future adapter contract

`backend/app/providers/audio/provider.py` defines `TTSProvider`, `Capability`, `GenerationRequest` and `Job`, with a non-generating testing implementation. A future adapter reports real voice IDs and alignment support and provides async generation, polling, and cancellation. Persist stable job state and asset IDs with `unavailable → pending → generating → ready | failed | cancelled`; require a validated WAV file before reporting `ready`. Article media stays behind same-origin range-enabled routes, never raw filesystem paths. The existing catalog/queue stores article IDs, so UI and clients should not need provider-specific logic.

A future job requires explicit rights provenance for the input and permission to derive audio. Do not pass RSS headlines, passages or publisher bodies automatically to a model. Hash authorized source text, voice/version, normalization and chunk settings for cache keys. Chunk on paragraphs or sentence boundaries (Bengali danda, mixed punctuation, abbreviations), keep a consistent voice and pauses, concatenate with reproducible timing offsets, and store optional paragraph-level alignment. Only claim finer alignment if measured and supported. Limit jobs to one on the 8 GB machine initially; separate failure and cancellation, clean up incomplete files, bound retries and keep an eviction policy. Plan explicit per-profile authorization, background playback, and local-download expiry before mobile sync or offline distribution.

## Evaluation before selecting a model

Candidates for a **later** technical and licensing review, not integrated: BanglaBox, Indic Tiny TTS, IndicF5, and other suitable local Bengali providers. Eligibility requires a compatible Apple Silicon path, clear model/data/distribution rights, and no network inference. With authorized texts and native Bangladeshi Bengali listeners, compare names/places, Bangladeshi idiom and pronunciation, Bengali–English mixed text, numbers and dates, taka/currency, newsreader expression, pause quality, speaker consistency, generation real-time factor, peak RSS on the M1, ten-minute stability and cancellation/restart behavior. Record model/version/license and blind listener findings; do not equate general Bengali labels with authentic Bangladeshi pronunciation.
