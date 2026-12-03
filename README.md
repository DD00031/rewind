# Rewind

A self-hosted, Wrapped-style recap of your year in music, built from your ListenBrainz history.
Nothing about you leaves your machine except calls to ListenBrainz (and, later, MusicBrainz and the Cover Art Archive).
The full brief is in [SPEC.md](SPEC.md).

## Status

| Milestone | State |
|---|---|
| 1. Data: config, ListenBrainz API + export import, DuckDB store, dedup, origin classification, `doctor` | done |
| 2. Enrichment: MusicBrainz, Cover Art Archive, Navidrome | not started |
| 3. Stats: non-AI families, JSON Schema | done, except genres, listening age and album completion (they need enrichment); TS type generation waits for the web app |
| 4–8. Slides, presets, audio, AI, polish | not started (needs Node + pnpm) |

## Quick start

Requires [uv](https://docs.astral.sh/uv/). Python 3.12 is installed by uv.

```bash
uv sync
uv run rewind demo          # synthetic history -> ingest -> doctor -> demo/out/{year,all-time}/stats.json
uv run pytest
```

With your own data:

```bash
uv run rewind init                                  # config.yaml + .env (put LISTENBRAINZ_TOKEN in .env)
uv run rewind ingest --export ~/Downloads/listenbrainz_export.zip
uv run rewind ingest --api                          # full backfill the first time, then incremental
uv run rewind doctor                                # coverage per month, Spotify/Navidrome split, warnings
uv run rewind stats --year 2026                     # out/2026/stats.json
uv run rewind stats --all-time                      # out/all-time/stats.json
uv run rewind schema                                # schema/stats.schema.json
```

If `doctor` puts listens in the wrong origin, edit `origin_rules` in `config.yaml`, then run `rewind reclassify`.
If the dedup window is wrong for your data, change `dedup.window_seconds`, then run `rewind dedup`.

## How it works

- **Ingest** (`py/rewind/ingest`): the export importer detects the format of each file in the ZIP (`listens/<year>/<month>.jsonl` today, or a JSON array in older exports) and streams it. The API sync pages backwards with `max_ts`, keeps to 1 request/s, honours `X-RateLimit-*` headers, and saves its progress in the database so an interrupted backfill resumes.
- **Store** (`py/rewind/store`): every listen gets an id that hashes its UTC timestamp, artist and title. The same listen arriving from both the API and the export is stored once. Near-duplicates (same normalized track and primary artist within ±30 s of the last kept play) are flagged with `is_duplicate`/`duplicate_of` and never deleted.
- **Stats** (`py/rewind/stats`): one module per family, each declaring what it `REQUIRES`. A family whose inputs are missing is listed under `skipped` in stats.json with the reason. All times are converted to the configured timezone.
- **Contract** (`py/rewind/config/stats_schema.py`): pydantic models → `schema/stats.schema.json` → (later) generated TypeScript types.

## Things to check against your real data

- Imported Spotify history may use the end of playback as its timestamp while live scrobbles use the start, so the two can be a full track length apart. If `doctor` shows double counting in months where both were active, widen `dedup.window_seconds`.
- The default origin rules match `music_service`/`submission_client`/`media_player`/`origin_url`/`spotify_id`. The client table in `doctor` shows what your listens actually contain.
- Sound-status thresholds are first guesses (see `py/rewind/stats/sound_status.py`).
