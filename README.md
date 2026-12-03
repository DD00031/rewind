# Rewind

A self-hosted, Wrapped-style recap of your year in music, built from your ListenBrainz history and your Navidrome library.
You get a tap-through web story with real audio clips, and a 1080×1920 video.
Nothing about you leaves your machine except calls to ListenBrainz, MusicBrainz and the Cover Art Archive.
The full brief is in [SPEC.md](SPEC.md).

## Install

macOS / Linux:

```bash
curl -LsSf https://raw.githubusercontent.com/DD00031/rewind/main/install.sh | sh
```

Windows (PowerShell):

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://raw.githubusercontent.com/DD00031/rewind/main/install.ps1 | iex"
```

If you already have [uv](https://docs.astral.sh/uv/), the same thing is:

```bash
uv tool install git+https://github.com/DD00031/rewind
```

For better beat detection on real music, add the optional `audio` extra (librosa); without it Rewind uses its own numpy beat tracker:

```bash
uv tool install "rewind[audio] @ git+https://github.com/DD00031/rewind"
```

Update with `uv tool upgrade rewind`. The web player is included. Rendering video (`rewind render`) also needs [Node.js](https://nodejs.org) 18 or newer; the first render installs the renderer's packages into a cache folder. Audio clips need `ffmpeg`.

## Try it without your own data

```bash
rewind demo                                   # made-up history, covers and clips in ./demo
rewind serve --config demo/config.yaml        # web story at http://127.0.0.1:8765
rewind render --config demo/config.yaml       # demo/out/2026/rewind-minimal.mp4 + one PNG per slide + share cards
rewind render --config demo/config.yaml --no-video   # just the PNGs, in seconds
rewind render --config demo/config.yaml --preset wrapped-like --share-safe   # no copyrighted audio
```

## Use it with your data

```bash
rewind init                                   # writes config.yaml and .env in the current folder
# edit config.yaml (ListenBrainz user, Navidrome URL/user), put LISTENBRAINZ_TOKEN and NAVIDROME_PASSWORD in .env
rewind ingest --export ~/Downloads/listenbrainz_export.zip   # optional: the export ZIP from your LB profile
rewind ingest --api                           # full backfill the first time, then only new listens
rewind doctor                                 # coverage per month, Spotify/Navidrome split, match rates
rewind enrich                                 # Navidrome matching, MusicBrainz, cover art, clips, beats (cached; re-runnable)
rewind stats --year 2026                      # out/2026/stats.json (+ media)
rewind stats --all-time                       # out/all-time/stats.json
rewind serve                                  # the web story
rewind render --preset minimal                # the video
rewind export-web                             # static files in out/site to host next to Navidrome
```

`rewind build --preset minimal` runs ingest → enrich → stats → render in one go.

MusicBrainz allows one request per second, so the first `rewind enrich` on a big history takes a while: about an hour per 3,600 distinct recordings. It goes most-played first, caches every answer on disk, and picks up where it stopped. `rewind enrich --only covers,clips` skips the slow part.

If `doctor` puts listens under the wrong origin, edit `origin_rules` in `config.yaml` and run `rewind reclassify`.
If the dedup window is wrong for your data, change `dedup.window_seconds` and run `rewind dedup`.

For audio clips, Rewind reads files straight from `navidrome.music_root` when Navidrome reports real file paths (the "Report Real Path" player setting); otherwise it downloads the track through the Subsonic API, cuts 30 s, and deletes the download.

## Music and beat sync

Slides with a song of their own (your first song of the year, your top songs, your top artist) play its 30-second clip. The other slides keep the music going with your other top tracks, so the story is never silent (`video.music_bed: false` turns that off). With `video.beat_sync: true` (on in `wrapped-like` and `all-out`), every slide change lands on a beat of the song that's playing, preferably the start of a bar, and the background pulses with the beat.

Beats come from `rewind enrich`, which analyses each clip once (`--only beats` to redo just that step).

`rewind render --share-safe` (or `video.share_safe: true`) leaves your music out entirely and uses a backing loop Rewind generates itself, so the video can go on social media without copyright claims. The file is named `rewind-<preset>-share-safe.mp4`.

## Local AI (optional)

Everything works without AI. With it, `rewind ai` adds four things, all on your own machine:

| Stage | What it does | Needs |
|---|---|---|
| `captions` | An LLM names your eras, titles your year-as-a-book, explains your sound status and rewrites each slide's caption | Any OpenAI-compatible server: [Ollama](https://ollama.com), LM Studio, llama.cpp, `mlx_lm.server` |
| `analysis` | Energy, mood and tempo of your most played tracks, for the `mood-energy` slide and better eras | Nothing extra (numpy); CLAP with the `ai` extra |
| `tts` | A narrator reads the captions; the music ducks under the voice | `tts` extra (Kokoro; ~340 MB of model files on first use) |
| `images` | Abstract art for the trading cards and summary card, from cover colours and genre. Never faces. | `ai` extra (diffusers), or ComfyUI, or `mflux` on a Mac |

```bash
ollama pull qwen3:8b                                  # or qwen3:30b with 32 GB+ of memory
rewind ai --only captions                             # then: rewind render --preset all-out
uv tool install "rewind[tts,ai] @ git+https://github.com/DD00031/rewind"   # narration, CLAP, images
rewind ai                                             # every stage that's available; others skip with a reason
```

Set the model and engines under `ai:` in `config.yaml`. The LLM only sees aggregated numbers (top artists, genres, totals), never your listen history. Captions are checked before use: a line that changes a number or names the wrong artist falls back to its template. AI results are tied to the numbers they describe, so re-running `rewind stats` keeps them until your data changes.

`all-out` uses LLM captions and the narrator; for other presets set `narration: {captions: llm, voice: true}` in your own preset.

**Two machines**: run `rewind ai --worker --host 0.0.0.0` on the one with the GPU (set the same `REWIND_WORKER_TOKEN` on both), and `ai: {remote: http://that-machine:8766}` on the other. Analysis, narration and images then run there; only 30-second audio excerpts, caption text and image prompts cross the network.

## Presets

The quickest way to make your own is the editor in the player: `rewind serve`, then **⋯ → Edit preset…** (or open `http://127.0.0.1:8765/?edit`). Turn slides on and off, reorder them, change their settings, the theme, narration and music; the story re-times as you go. **Save** writes `~/.config/rewind/presets/<name>.yaml` (saving is only allowed from the machine itself, even with `--host 0.0.0.0`); a static export offers **Download YAML** instead. Saving under a built-in's name overrides it for you, and **Delete** brings the built-in back.

```bash
rewind presets list
rewind presets show all-out
rewind presets validate
```

Built-ins: `minimal` (8 slides, works with no AI and no audio), `wrapped-like` (17 slides, including a top-song quiz in the web player, trading cards, your year as a book and your ListenBrainz audio twin) and `all-out` (everything: eras, lost & found, ride or die, own library vs streaming, listening clock, seasons, streaks, obscure picks). Slides whose data is missing are skipped and listed in the player's menu. Every slide has a one-line template caption; `video.target_length` (e.g. `90s`, `2m`) stretches or squeezes the video's pacing towards that length. Your own presets go in `~/.config/rewind/presets/*.yaml`:

```yaml
name: my-rewind
extends: minimal
theme: palette            # mono | topo-dark | paper | palette (colours from your top album covers)
slides:
  disable: [top-genres]
  params:
    top-tracks: { count: 10 }
video:
  share_safe: true        # no copyrighted audio in the video
```

## Themes

`mono` (black and off-white), `topo-dark` (contour lines that ripple outward on every beat of the music), `paper` (light, ink contours) and `palette` (built from your top album covers). Pick one per preset, or try them from the player's menu.

## Sharing

Every `rewind render` also writes `stills-<preset>/`: one PNG per slide plus `share/summary-card.png` and `share/trading-cards.png`, caption-free cards made even when the preset leaves those slides out. `--no-video` makes only the PNGs. `rewind export-web --out site` writes the whole player with your stats as static files: put the folder on any web server (next to Navidrome, say), no Python needed there.

## Status

Every milestone is done. Each has a short demo, all runnable after `rewind demo`:

| Milestone | Try it |
|---|---|
| 1. Data: ListenBrainz API + export, DuckDB store, dedup, origin split | `rewind doctor -c demo/config.yaml` |
| 2. Enrichment: MusicBrainz, Cover Art Archive, Navidrome matching, clips, palettes | `rewind enrich -c demo/config.yaml --only covers,clips` (with a real config) |
| 3. Stats: all non-AI families, JSON Schema, generated TS types | `rewind stats -c demo/config.yaml --year 2026` |
| 4. Slides v1: `minimal` as web player and MP4 | `rewind serve -c demo/config.yaml` |
| 5. Presets: `wrapped-like` and `all-out`, template captions, pacing | `rewind render -c demo/config.yaml --preset wrapped-like` |
| 6. Audio: clips under every slide, beat-synced cuts, `share_safe` | `rewind render -c demo/config.yaml --preset all-out --share-safe` |
| 7. Local AI: LLM captions/eras/book, audio analysis + `mood-energy`, TTS with ducking, card art, remote worker | `rewind ai -c demo/config.yaml` |
| 8. Preset editor, themes, share PNGs, static export, CI on macOS/Linux/Windows | `rewind serve -c demo/config.yaml` then **⋯ → Edit preset…**; `rewind export-web -c demo/config.yaml` |

## Development

```bash
git clone https://github.com/DD00031/rewind && cd rewind
uv sync && uv run pytest
pnpm -C web install
uv run rewind serve --config demo/config.yaml --no-open & pnpm -C web dev   # player with hot reload on :5173
pnpm -C web studio                            # Remotion Studio with sample data
```

The contract between Python and TypeScript is `stats.json`. Change the pydantic models in `py/rewind/config/stats_schema.py`, then run `uv run rewind schema && pnpm -C web gen:types`; CI fails if the generated files are stale. After changing the web app, run `pnpm -C web build`: the built player in `py/rewind/web_dist` is committed so the one-line install needs no Node.

Video rendering uses [Remotion](https://www.remotion.dev), which is free for individuals and small companies; larger companies need a [company license](https://www.remotion.dev/license).

## Things to check against your real data

- Imported Spotify history may use the end of playback as its timestamp while live scrobbles use the start, so the two can be a full track length apart. If `doctor` shows double counting in months where both were active, widen `dedup.window_seconds`.
- The default origin rules match `music_service`/`submission_client`/`media_player`/`origin_url`/`spotify_id`. The client table in `doctor` shows what your listens really contain.
- Sound-status thresholds and the listening-age formula are first guesses (`py/rewind/stats/sound_status.py`, `listening_age.py`).
