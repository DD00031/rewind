# Rewind: a self-hosted, Wrapped-style year in music

> Working name "Rewind", change it if you like. This file is the build brief for Claude Code.

## 1. Goal

Build a local, private tool that turns a user's full ListenBrainz listening history into a Spotify-Wrapped-style recap, in two forms:

1. An **interactive web story**: tap-through slides, real audio clips, quizzes.
2. A **rendered vertical video**: MP4, 1080×1920, beat-synced, shareable.

Both are made from the same slide components. What appears is controlled by **presets** (`minimal`, `wrapped-like`, `all-out`) and user presets that build on them. AI features (captions, narration, audio analysis, art) run **locally** and are **optional**: the tool must work fully without them.

### Context about the first user
- Listening history lives on **ListenBrainz**. It includes an imported Spotify extended history (from **2023**), imported Last.fm history, live Spotify scrobbles, and live **Navidrome** scrobbles.
- Music library is served by **Navidrome** and is used for audio clips, cover art and durations.
- Hardware: MacBook M1 Max with 64 GB (Metal), and a laptop with an Intel Core Ultra 7 255H and an NVIDIA RTX PRO 1000 (CUDA; check VRAM, probably 8 GB).
- Timezone Europe/Amsterdam. The timezone must be configurable, since all ListenBrainz timestamps are UTC.

### Non-goals
- No Last.fm integration (its API now costs money; the history is already in ListenBrainz).
- No cloud services apart from ListenBrainz, MusicBrainz and the Cover Art Archive. Nothing about the user is uploaded anywhere.
- No real Spotify brand assets (logo, wordmark, fonts, artwork). The `wrapped-like` preset copies Wrapped's *structure and pacing* with its own visual theme.

---

## 2. Platforms and hardware

| Platform | Status | Acceleration |
|---|---|---|
| macOS (Apple silicon) | Required | Metal (PyTorch `mps`, llama.cpp/Ollama Metal, optional MLX) |
| Linux x86_64 | Required | CUDA (PyTorch `cuda`, llama.cpp/Ollama CUDA) or CPU |
| Windows 11 x86_64 | Optional, best effort | CUDA or CPU |

Rules:
- **Device selection** goes in one place (`rewind.ai.device`): `auto` picks `cuda`, then `mps`, then `cpu`. It can be overridden in config. Every AI component asks this module and never hardcodes a device.
- **No platform-only dependency is required.** Platform-specific speedups (MLX, mflux, Essentia, NVENC/VideoToolbox) are optional extras with a portable fallback.
- Use `pathlib` everywhere and no shell scripts in the core flow. All entry points are Python CLI commands or npm scripts.
- **CI matrix**: `macos-14` (arm64), `ubuntu-latest`, `windows-latest`. Windows is allowed to fail at first. CI runs the non-AI path (ingest from fixtures → stats → render a short `minimal` video).
- Low-VRAM awareness: if VRAM is below a threshold (around 10 GB), image generation uses a smaller or quantized model or is skipped with a warning.

---

## 3. Architecture

```
rewind/
├── py/                      # Python package "rewind" (managed with uv)
│   ├── cli.py               # typer CLI
│   ├── config/              # pydantic models: config, presets, stats schema
│   ├── ingest/              # listenbrainz_api.py, listenbrainz_export.py
│   ├── store/               # DuckDB schema, migrations, dedup
│   ├── enrich/              # musicbrainz.py, coverart.py, navidrome.py
│   ├── stats/               # one module per stat family -> stats.json
│   ├── ai/                  # device.py, llm.py, tts.py, audio_analysis.py, image.py
│   ├── media/               # ffmpeg clip extraction, beat detection, palette extraction
│   └── server.py            # FastAPI: serves stats, media, presets to the web app
├── web/                     # Node/TypeScript (pnpm)
│   ├── src/slides/          # one folder per slide module
│   ├── src/themes/
│   ├── src/remotion/        # Remotion compositions (video)
│   ├── src/app/             # Vite + React app: story player, preset editor
│   └── src/types/stats.ts   # GENERATED from the pydantic JSON Schema
├── presets/                 # built-in preset YAML files
├── fixtures/                # synthetic listen data for tests and CI
└── SPEC.md
```

**Python** handles data, stats and AI. **TypeScript** handles everything visual. They share one contract: `stats.json` (plus a media folder), validated by a JSON Schema generated from pydantic models, with TS types generated from that schema (`json-schema-to-typescript`). Never write the types by hand on both sides.

### Pipeline

```
ingest → store (dedup) → enrich → stats → [ai: captions/tts/art/analysis] → bundle → render (video) / serve (web)
```

Each stage:
- can be run on its own (`rewind ingest`, `rewind enrich`, `rewind stats`, `rewind ai`, `rewind render`, `rewind serve`), plus `rewind build` to run them all;
- is **incremental and cached**: AI outputs are keyed by a hash of their inputs, so re-rendering after changing a preset costs almost nothing;
- uses no network for any stage after `ingest`/`enrich`.

---

## 4. Data sources

Both sources write into the same `listens` table. The user can use one or both.

### 4.1 ListenBrainz API
- Auth: user token from `.env` (`LISTENBRAINZ_TOKEN`). Never log it.
- Backfill: page backwards through `GET /1/user/{user}/listens` using `max_ts` (100 listens per request at most). Then do incremental syncs with `min_ts` from the newest stored listen.
- Respect the rate-limit headers (`X-RateLimit-Remaining`, `X-RateLimit-Reset-In`): sleep instead of retrying in a loop.
- Other endpoints used where available (**check each against the current docs before implementing**): similar users (audio twin), recording popularity (obscure picks), and the user's own stats endpoints (as a check against our stats only, never as the source).

### 4.2 ListenBrainz export
- Input: the ZIP from the user's ListenBrainz profile export.
- **Detect the format instead of hardcoding it** (JSON vs JSONL, single file vs per-month files). Fail with a clear message listing the files found if the format isn't recognized.
- Streaming parse, so a history of several hundred thousand listens doesn't need to fit in memory.

### 4.3 Listen record (DuckDB)

```
listens(
  id               TEXT PRIMARY KEY,     -- hash of normalized fields
  listened_at      TIMESTAMP (UTC),
  track_name       TEXT,
  artist_name      TEXT,
  release_name     TEXT NULL,
  recording_mbid   TEXT NULL,
  artist_mbids     TEXT[] NULL,
  release_mbid     TEXT NULL,
  duration_ms      INTEGER NULL,
  origin           TEXT,   -- 'spotify' | 'navidrome' | 'other' (classified, see below)
  submission_client TEXT NULL,
  music_service    TEXT NULL,
  ingest_source    TEXT,   -- 'lb_api' | 'lb_export'
  raw              JSON
)
```

- **Origin classification**: rules in config that match `additional_info` fields (`music_service`, `submission_client`, `media_player`, etc.), with sensible defaults. Print a summary (`rewind doctor`) so the user can check that Spotify vs. Navidrome is split correctly.
- **Deduplication**: the same track by the same artist within a time window (default ±30 s, configurable) counts as one listen. This covers overlap between API and export ingests and between the Spotify import and live scrobbles. Keep the full row and mark duplicates; don't delete them.
- **Data coverage report** (`rewind doctor`): listens per month per origin, shown as a text chart, so gaps (like a missing Last.fm import) are obvious before rendering.

---

## 5. Enrichment

| Source | Gives | Notes |
|---|---|---|
| MusicBrainz | genres/tags, release year, recording length, artist country | Respect the 1 req/s limit and send a proper User-Agent. Cache on disk forever. |
| Cover Art Archive | album art | Cache locally. |
| Navidrome (Subsonic API) | track matching, duration, cover art fallback, **audio** | Token+salt auth. Match by MBID first, then normalized artist/title/album, with a fuzzy fallback and a confidence score. |

- **Audio access**: if `navidrome.music_root` is set and the path is readable, read files directly (fastest). Otherwise use the Subsonic `download`/`stream` endpoints. Clips are cut with ffmpeg and stored in the media cache.
- **Durations** for "minutes listened": in order, Navidrome, MusicBrainz, then the listen's own metadata, then the configured average (with a note in the stats about how much was estimated).
- **Album art palettes**: extract 3–5 dominant colors per cover for themes and trading cards.

---

## 6. Stats engine

Output: `out/{year}/stats.json` (schema-validated), plus `out/all-time/stats.json` for the time capsule.

- Year = full **calendar year** in the configured timezone by default. Configurable: `range: {from, to}`.
- All time-of-day stats use the configured timezone.
- Each stat family is its own module that declares what data it needs. A slide whose data is missing (e.g. no audio analysis) is skipped automatically, with a warning in the CLI.

Stat families:
- **totals**: listens, minutes, unique tracks/artists/albums, top day, days with music.
- **tops**: artists, tracks, albums, genres (top N, with play counts and minutes).
- **firsts**: first listen of the year (intro track), first listen of the #1 song.
- **journey**: monthly plays for the #1 track and the top 5 artists.
- **habits**: hour×weekday heatmap, night owl/early bird, weekday vs. weekend, longest session.
- **loyalty**: repeat ratio, share of new artists, album completion, artist streaks (consecutive days).
- **discovery**: new artists this year and their share of listening, the biggest new discovery.
- **listening age**: weighted release years, then an "age" in the style of Wrapped.
- **origin split**: Spotify vs. Navidrome, by month.
- **seasons**: top track and artist per season and per month.
- **time capsule** (all-time, from 2023): top track per season, top 5 per year, "Lost & Found" (heavy past plays, none in the last 12 months), "ride or die" (top 20 in every year), then vs. now.
- **eras**: groups of time periods by artist/genre and, if available, audio features. Names come from the LLM.
- **obscure picks**: tracks with high personal plays and low global ListenBrainz popularity.
- **audio twin**: the ListenBrainz similar user with the highest score, plus one of their top tracks.
- **mood/energy** (needs audio analysis): monthly averages of energy/valence/BPM.
- **sound status**: a label from rules over loyalty, discovery and habits (six fixed statuses, like Wrapped's). The LLM can write the explanation text.

---

## 7. Slides

### 7.1 Slide module contract (TypeScript)

```ts
export interface SlideModule<P = {}> {
  id: string;                         // e.g. "top-artists"
  title: string;
  requires: StatKey[];                // skipped automatically if missing
  params: z.ZodType<P>;               // validated preset parameters
  defaultParams: P;
  durationInFrames: (stats: Stats, p: P) => number;
  videoSafe: boolean;                 // false = web-only (e.g. quizzes)
  audio?: (stats: Stats, p: P) => ClipRef | null;   // which clip plays
  Component: React.FC<SlideProps<P>>; // the same component for Remotion and the web
}
```

- Every slide must look right at 1080×1920 and in a phone-sized browser.
- Animations are driven only by the frame/time (Remotion's `useCurrentFrame`), so the video and the web player look the same.
- **Beat sync**: when a slide has an audio clip, the transition points snap to beats detected by `librosa` on that clip.

### 7.2 Slide catalog and preset membership

| Slide id | minimal | wrapped-like | all-out |
|---|:-:|:-:|:-:|
| `intro` (year title) | ✓ | ✓ | ✓ |
| `minutes` | ✓ | ✓ | ✓ |
| `top-tracks` | ✓ | ✓ | ✓ |
| `top-artists` | ✓ | ✓ | ✓ |
| `top-albums` | ✓ | ✓ | ✓ |
| `top-genres` | ✓ | ✓ | ✓ |
| `discoveries` | ✓ | ✓ | ✓ |
| `intro-track` | | ✓ | ✓ |
| `top-song-journey` | | ✓ | ✓ |
| `sound-status` | | ✓ | ✓ |
| `listening-age` | | ✓ | ✓ |
| `audio-twin` | | ✓ | ✓ |
| `time-capsule` | | ✓ | ✓ |
| `trading-cards` | | ✓ | ✓ |
| `year-as-book` (LLM) | | ✓ | ✓ |
| `top-song-quiz` (web only) | | ✓ | ✓ |
| `eras` | | | ✓ |
| `lost-and-found` | | | ✓ |
| `ride-or-die` | | | ✓ |
| `origin-split` | | | ✓ |
| `clock-heatmap` | | | ✓ |
| `seasons` | | | ✓ |
| `streaks` | | | ✓ |
| `obscure-picks` | | | ✓ |
| `mood-energy` | | | ✓ |
| `summary-card` | ✓ | ✓ | ✓ |

`minimal` uses no AI and needs no audio. `wrapped-like` follows the order and pacing of Wrapped 2026. `all-out` turns everything on.

---

## 8. Presets

YAML files in `presets/` (built-in) and `~/.config/rewind/presets/` (user). Validated by pydantic.

```yaml
name: my-wrapped
extends: all-out                 # optional; single inheritance
theme: topo-dark
slides:
  disable: [audio-twin]
  enable: [lost-and-found]
  order: [intro, intro-track, minutes, top-tracks, time-capsule, summary-card]  # optional
  params:
    top-tracks: { count: 5, with_audio: true }
    time-capsule: { granularity: season }   # season | year | quarter
narration:
  captions: llm                  # none | template | llm
  voice: false                   # TTS narrator
video:
  target_length: 90s             # durations are scaled to fit
  fps: 30
  beat_sync: true
  share_safe: false              # true = no copyrighted audio clips (for social media)
web:
  autoplay: false
  quizzes: true
```

- `extends` merge order: built-in base → each `extends` level → this file. Lists use `enable`/`disable` instead of being replaced.
- `rewind presets list|show|validate`.
- The web app has a **preset editor** (toggle slides, reorder by dragging, edit settings, preview live) that saves to YAML.
- **Template captions** (`captions: template`) are fixed text with stats filled in, so presets without an LLM still read well.

---

## 9. Local AI (all optional)

Config:

```yaml
ai:
  device: auto                    # auto | cuda | mps | cpu
  llm:
    provider: openai-compatible   # Ollama, LM Studio, llama.cpp server, mlx_lm.server
    base_url: http://localhost:11434/v1
    model: qwen3:30b              # any local model; smaller default for low-RAM machines
  tts:
    engine: kokoro                # kokoro (ONNX, cross-platform) | none
    voice: default
  audio_analysis:
    engine: librosa+clap          # portable; essentia optional on macOS/Linux
  image:
    engine: diffusers             # diffusers (cuda/mps) | comfyui (HTTP) | mflux (macOS) | none
    model: auto                   # chooses by available VRAM
```

- **LLM**: talk only to an **OpenAI-compatible HTTP endpoint**. This avoids bundling any model runtime and works the same on Metal, CUDA and CPU. Uses: captions, year-as-book title, era names, sound status text. Prompts get **only aggregated stats** (never raw listen rows) and ask for structured JSON output, which is validated and retried once, then falls back to template captions.
- **TTS**: narration per slide → WAV files, mixed under the music clips with ducking.
- **Audio analysis**: per track, BPM and beats (librosa), energy, and CLAP embeddings for mood/era grouping. Runs as a resumable batch job over the matched library tracks. It's well suited to the CUDA laptop: results go into the shared cache, so they can be computed on one machine and rendered on another.
- **Image**: trading card art and abstract backgrounds from album palettes. Never generate pictures of real artists' faces. Use abstract/stylized art based on palette and genre.
- **Remote AI worker (nice to have)**: `rewind ai --worker` exposes the AI stages over HTTP, so the Mac can send audio analysis or image generation to the NVIDIA laptop on the local network.

---

## 10. Rendering and the web app

- **Video**: `rewind render --preset X` → Remotion CLI with `stats.json` + media as input props → `out/{year}/rewind-{preset}.mp4`. Hardware encoding where available (VideoToolbox / NVENC) with libx264 as fallback.
- **Also export**: one PNG per slide plus the summary card and trading cards, for sharing.
- **Web**: `rewind serve` starts FastAPI (stats, media, presets) + the Vite app. The story player uses Remotion Player with tap/swipe navigation, real audio, quizzes, preset switcher and preset editor.
- **Static export**: `rewind export-web` → a static folder that can be hosted anywhere (e.g. next to Navidrome).
- **Themes**: at least `topo-dark` (contour-line style, sound-reactive), `mono` (for minimal) and `palette` (colors from the year's top album art).

---

## 11. CLI summary

```
rewind init                     # writes config.yaml + .env template
rewind ingest [--api] [--export PATH]
rewind enrich
rewind doctor                   # coverage, origin split, match rates, warnings
rewind stats --year 2026
rewind ai [--only captions,tts,analysis,images] [--worker]
rewind render --preset all-out [--year 2026] [--share-safe]
rewind serve
rewind export-web
rewind build --preset wrapped-like     # runs everything
rewind presets list|show|validate
```

---

## 12. Milestones

1. **Data**: config, both ListenBrainz importers, DuckDB store, dedup, origin classification, `doctor`. Synthetic fixtures + tests.
2. **Enrichment**: MusicBrainz, Cover Art Archive, Navidrome matching and clip extraction.
3. **Stats**: all non-AI stat families, schema, generated TS types. Check the numbers against ListenBrainz's own stats.
4. **Slides v1**: `minimal` preset end to end: web player + MP4.
5. **Presets**: YAML system, `extends`, then `wrapped-like` and `all-out` with template captions.
6. **Audio**: clips in slides, beat sync, `share_safe`.
7. **AI**: device module, LLM captions, TTS, audio analysis, image generation, remote worker.
8. **Polish**: preset editor, themes, static export, CI on all three platforms.

Each milestone ends with something that can be run and a short demo command in the README.

---

## 13. Open questions (decide during the build)

- Exact ListenBrainz export format and current endpoint details: check them against the docs during milestone 1.
- How reliably origin can be classified from `additional_info` for the imported Spotify history vs. live scrobbles: check with `doctor` on real data.
- Default LLM size for 64 GB vs. smaller machines.
- Whether CLAP embeddings alone give good era groups, or whether genre tags need more weight.
