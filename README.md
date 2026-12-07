# Rewind

**Your year in music, Wrapped-style, from your own server.**

Rewind turns your [ListenBrainz](https://listenbrainz.org) history and your [Navidrome](https://www.navidrome.org) library into a tap-through story with real audio clips, a shareable 1080×1920 video, and image cards. It runs on your own machine and needs no account anywhere except ListenBrainz.

![Four slides from a Rewind story: minutes listened, trading cards, mood and energy, and the summary card](docs/preview.jpg)

<sub>Made with `rewind demo`'s made-up listening history.</sub>

## Features

- **A story you tap through** in the browser, like the real thing: teasers before the big reveals, a countdown to your top song, and each slide waits for you, with progress bars, hold to pause, and a quiz about your top song. The last slide has **Watch again** and **Save card** (a share sheet on phones).
- **A video and PNGs to share**: an MP4 with every slide, one image per slide, and caption-free summary and trading cards. Render both, only the video, or only the pictures.
- **Artist photos** from your Navidrome server or Wikipedia's image library, with album art as the fallback.
- **Your own music under it**: one-minute clips from your library (length configurable), with slide changes cut on the beat. A share-safe mode swaps in a generated backing track instead, so social media won't flag it.
- **26 slides**: top songs, artists, albums and genres, minutes listened, discoveries, eras, streaks, seasons, a listening clock, your own library versus streaming, your listening age, and more. Slides without enough data are skipped.
- **Presets and an editor**: pick slides, order, theme, narration and music in the player, then save it as a preset.
- **Optional local AI**: era names and captions from a local language model, a narrator voice, mood analysis of your music, and abstract card art. All of it runs on your machine.

## Install

**macOS and Linux**

```bash
curl -LsSf https://raw.githubusercontent.com/DD00031/rewind/main/install.sh | sh
```

**Windows** (PowerShell)

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://raw.githubusercontent.com/DD00031/rewind/main/install.ps1 | iex"
```

The installer sets up [uv](https://docs.astral.sh/uv/) if you don't have it, installs Rewind, and asks which optional parts you want. Press Enter to take the default.

| Part | Default | Size | What it's for |
|---|---|---|---|
| ffmpeg and Node.js | yes, if missing | ~250 MB | Audio clips and video rendering. Private copies for Rewind; your system's own are used when present. |
| Better beat detection | yes | ~100 MB | librosa, for tighter cuts on the beat. A built-in tracker is used without it. |
| Narration | no | ~450 MB | A voice (Kokoro) that reads the captions. |
| Local AI | no | 3–10 GB | Mood analysis of your music and generated card art (PyTorch). |
| Ollama and a language model | no | ~5 GB | AI-written captions and era names. |

When everything is installed, it gets the video renderer ready and runs `rewind setup`, which lists what's working. Nothing needs admin rights except Ollama's own installer on Linux. Run the installer again at any time to add parts.

<details>
<summary>Non-interactive install, manual install, updating and uninstalling</summary>

Install without questions:

```bash
curl -LsSf https://raw.githubusercontent.com/DD00031/rewind/main/install.sh | sh -s -- --yes      # the defaults
curl -LsSf https://raw.githubusercontent.com/DD00031/rewind/main/install.sh | sh -s -- --all      # everything
curl -LsSf https://raw.githubusercontent.com/DD00031/rewind/main/install.sh | sh -s -- --minimal  # Rewind only
```

On Windows, set `$env:REWIND_INSTALL = "yes"` (or `all`, `minimal`) before running the installer. To pick parts exactly, set `REWIND_EXTRAS` to a comma-separated list of `video`, `audio`, `tts` and `ai`.

With uv already installed, the same parts are package extras:

```bash
uv tool install "rewind[video,audio] @ git+https://github.com/DD00031/rewind"
rewind setup
```

Use `rewind[all]` for everything.

To update, see [Updating Rewind](#updating-rewind).

To uninstall, run `uv tool uninstall rewind`. Then remove the cache folder (`~/.cache/rewind`, or `%LOCALAPPDATA%\rewind` on Windows), which holds the video renderer and the voice model. AI models live in the Hugging Face cache (`~/.cache/huggingface`).

</details>

## Quick start

Try it with made-up data first:

```bash
rewind demo                          # a fake year of listening, with covers and clips, in ./demo
rewind serve -c demo/config.yaml     # opens the story at http://127.0.0.1:8765
rewind render -c demo/config.yaml    # writes the video and PNGs to demo/out/2026/
```

## Using your own music

**1. Create a config.** In an empty folder:

```bash
rewind init
```

This writes `config.yaml` and `.env`. In `config.yaml`, set your ListenBrainz username and your Navidrome URL and username. In `.env`, set the two secrets:

```bash
LISTENBRAINZ_TOKEN=...      # listenbrainz.org → Settings → User token
NAVIDROME_PASSWORD=...
```

**2. Import your listens.**

```bash
rewind ingest --api
```

The first run fetches your whole history; later runs only fetch new listens. If you have a ListenBrainz export ZIP (from your profile page), you can import it too: `rewind ingest --export listenbrainz_export.zip`. Duplicates are removed either way.

**3. Check the data.**

```bash
rewind doctor
```

This shows listens per month, how they split between Navidrome and streaming services, which clients sent them, and any gaps.

**4. Add details.**

```bash
rewind enrich
```

This matches your listens to your Navidrome library and MusicBrainz for genres, release years and durations. It also fetches cover art and artist photos, and cuts audio clips with beat markers. Everything is cached, and the command picks up where it stopped. MusicBrainz allows one request per second, so a large history takes a while the first time (about an hour per 3,600 different recordings). Run `rewind enrich --only covers,artists,clips` to skip that part.

**5. Make your Rewind.**

```bash
rewind stats --year 2026         # or --all-time
rewind serve                     # watch it in the browser
rewind render --preset wrapped-like
```

`rewind build --preset wrapped-like` runs steps 2 to 5 in one go. It's handy for a yearly cron job.

### Configuration

All settings are in `config.yaml`, and each one is commented. The ones you're most likely to change:

| Setting | Default | |
|---|---|---|
| `timezone` | `Europe/Amsterdam` | Days and hours in the stats use this zone. |
| `navidrome.music_root` | not set | Path to your music folder. When Rewind can read the files there, clips are cut from them directly. That needs "Report Real Path" turned on for the player in Navidrome. Without it, Rewind downloads each track through the Subsonic API and deletes it after cutting the clip. |
| `navidrome.clip_seconds` | `60` | Length of each song clip (10–180 seconds). Change it and run `rewind enrich --only clips,beats` to cut them again. |
| `coverart.artists` | `true` | Fetch artist photos: Navidrome's artist info first (from Last.fm or Spotify if your Navidrome is set up for them), then Wikidata and Wikimedia Commons. Artists without one keep their album art. |
| `dedup.window_seconds` | `30` | Plays of the same track within this window count once. Run `rewind dedup` after changing it. |
| `origin_rules` | built in | Rules for telling Navidrome plays from Spotify and other services. Run `rewind reclassify` after changing them. |
| `ai.llm.model` | `qwen3:8b` | Any model on an OpenAI-compatible server. `qwen3:30b` writes better if you have 32 GB of memory or more. |

## Presets

A preset decides which slides appear, in what order, with which theme, narration and music. Three come built in:

- **`minimal`**: 8 slides. Needs no AI and no audio.
- **`wrapped-like`**: 17 slides, including the top-song quiz, trading cards, your year as a book and your ListenBrainz audio twin.
- **`all-out`**: everything, with AI captions and the narrator.

**Make your own in the player.** Run `rewind serve` and choose **⋯ → Edit preset…**. Turn slides on and off, reorder them, change their settings, and pick a theme, narration and music options. The story updates as you go. **Save** writes `~/.config/rewind/presets/<name>.yaml`. Only the computer running Rewind can save, even when the player is open to your network.

**Or write YAML.** Put a file in `~/.config/rewind/presets/`:

```yaml
name: my-rewind
extends: minimal
theme: palette
slides:
  disable: [top-genres]
  enable: [streaks, clock-heatmap]
  params:
    top-tracks: { count: 10 }
video:
  beat_sync: true
  target_length: 90s
web:
  advance: tap        # tap (default): each slide waits for you; auto: plays through like the video
```

`rewind presets list`, `rewind presets show <name>` and `rewind presets validate` help you check them.

### Themes

Every theme has a moving glow that changes colour from slide to slide, film grain, and the same wide display type.

- **`palette`**: colours taken from your top album covers, so every Rewind looks different.
- **`aurora`**: vivid purples, greens and pinks.
- **`topo-dark`**: teal and amber, with contour lines that ripple outward on every beat.
- **`mono`**: near-black with a single orange accent.
- **`paper`**: light, with soft pastel glows and ink contours.

## Music

In the browser, the story waits on each slide until you tap, and the music keeps playing while you look: the clip planned for a slide carries on into the next one, and when it ends another of your top tracks takes over. Set `web.advance: auto` in a preset (or **Next slide → Automatically** in the editor) to have the player run through on its own, timed like the video. Rendered videos always run through on their own.

Slides about a song (your first song of the year, your top songs, your top artist) play that song's clip. Between them, Rewind keeps the music going with your other top tracks. With `video.beat_sync: true`, every slide change lands on a beat, preferably at the start of a bar.

For social media, render with `--share-safe`. Your own music is left out and a backing track that Rewind generates takes its place. The file is named `rewind-<preset>-share-safe.mp4`.

## Local AI

Rewind is complete without AI. If you installed the AI parts, `rewind ai` adds:

| Stage | What it does |
|---|---|
| `captions` | A language model names your eras, titles your year as a book, and rewrites each slide's caption. |
| `analysis` | Measures the energy and mood of your most-played tracks, for the mood slide and better eras. |
| `tts` | A narrator reads the captions, and the music dips under the voice. |
| `images` | Abstract art for the trading cards and summary card, from cover colours and genre. Never faces. |

```bash
rewind ai                         # every stage you have installed; the rest are skipped with a reason
rewind render --preset all-out
```

The language model only ever sees totals and top lists, never your listen history. Every caption is checked before it's used: one that changes a number or names the wrong artist is replaced by the plain template. Any OpenAI-compatible server works for captions ([Ollama](https://ollama.com), LM Studio, llama.cpp); set it under `ai.llm` in `config.yaml`.

The AI stages run on NVIDIA GPUs (CUDA), on Apple silicon (Metal), or on the CPU. To use a more powerful computer for the AI work, run `rewind ai --worker --host 0.0.0.0` on it and set `ai.remote: http://that-computer:8766` on the other. Set the same `REWIND_WORKER_TOKEN` on both. Only audio excerpts, caption text and image prompts are sent over the network.

## Sharing and hosting

- **Video and images**: `rewind render` writes `rewind-<preset>.mp4` and a `stills-<preset>/` folder with one PNG per slide. The `share/` folder inside it holds the summary card and trading cards.

  | You want | Command |
  |---|---|
  | Video and pictures | `rewind render` |
  | Only the video | `rewind render --no-stills` |
  | Only the pictures (takes seconds) | `rewind render --no-video` |

- **The last card from the player**: at the end of the story, **Save card** downloads the summary card as a 1080×1920 PNG. On a phone it opens the share sheet instead.
- **A website**: `rewind export-web --out site` writes the player and your stats as static files. Put the folder on any web server, for example next to Navidrome. Nothing else needs to run there.
- **On your network**: `rewind serve --host 0.0.0.0` makes the player reachable from other devices. Preset editing stays limited to the computer itself.

## Updating Rewind

```bash
uv tool upgrade rewind
rewind setup
```

Running the installer again does the same thing, and lets you add parts you skipped the first time. `rewind setup` updates the video renderer to match the new version. Your config, presets, listens and media are kept; the database is upgraded automatically the first time a command opens it.

After an update, refresh your Rewind so it uses the new features:

```bash
rewind enrich      # fetches what's new (for example artist photos); everything already cached is skipped
rewind stats --year 2026
```

New settings get their defaults, so your existing `config.yaml` keeps working. To see them, run `rewind init` in an empty folder and compare. If you use a cron job with `rewind build`, it picks up the update on its next run.

## Commands

| Command | |
|---|---|
| `rewind init` | Write `config.yaml` and `.env` in the current folder. |
| `rewind setup` | Check what's installed and prepare the video renderer. Add `--models` to download AI models now. |
| `rewind ingest` | Import listens from the API (`--api`) or an export ZIP (`--export`). |
| `rewind doctor` | Show data coverage, sources and warnings. |
| `rewind enrich` | Add genres, years, cover art, artist photos, clips and beats. Cached; `--only` runs single steps. |
| `rewind stats` | Compute a year (`--year`) or all time (`--all-time`). |
| `rewind ai` | Run the optional AI stages. |
| `rewind serve` | Open the story player. |
| `rewind render` | Make the video and PNGs (`--no-stills` for only the video, `--no-video` for only the PNGs). |
| `rewind export-web` | Write a static copy of the player. |
| `rewind build` | Ingest, enrich, stats and render in one go. |
| `rewind demo` | Generate a fake year to try things with. |
| `rewind presets` | List, show and validate presets. |

Run `rewind <command> --help` for every option. Most commands take `-c path/to/config.yaml`.

## Troubleshooting

- **Something isn't working**: start with `rewind setup`. It checks ffmpeg, Node.js, the video renderer, the voice, the AI models and your language model, and says what's missing.
- **Numbers look too high**: imported Spotify history can be timestamped at the end of a play, while live scrobbles use the start. `rewind doctor` shows the months where both overlap. Raise `dedup.window_seconds`, then run `rewind dedup`.
- **Plays are counted under the wrong source**: the client table in `rewind doctor` shows what your listens contain. Adjust `origin_rules`, then run `rewind reclassify`.
- **A slide is missing**: slides without enough data are skipped. The player's **⋯** menu lists each skipped slide and why.
- **The first render is slow**: the first render downloads the video renderer's browser (~150 MB) unless `rewind setup` already did. Later renders reuse it.

## Privacy

Rewind talks to ListenBrainz (your listens), MusicBrainz, the Cover Art Archive and Wikidata/Wikimedia Commons (public metadata and pictures, looked up by track, release and artist), and your own Navidrome. Your listening data, stats and media stay in the folders you choose. The AI parts run locally, or on your own worker.

## Development

```bash
git clone https://github.com/DD00031/rewind && cd rewind
uv sync && uv run pytest
pnpm -C web install
uv run rewind demo
uv run rewind serve -c demo/config.yaml --no-open & pnpm -C web dev   # player with hot reload on :5173
pnpm -C web studio                                                    # Remotion Studio
```

The Python package (`py/rewind`) collects the data and computes the stats. The web app (`web/`) is the player and the video, built with React and [Remotion](https://www.remotion.dev). They share one contract, `stats.json`:

- If you change the pydantic models in `py/rewind/config/stats_schema.py`, run `uv run rewind schema && pnpm -C web gen:types`.
- If you change the web app, run `pnpm -C web build`. The built player in `py/rewind/web_dist` is committed so installing Rewind never needs Node.

CI runs the tests, the type checks and a demo render on macOS, Linux and Windows, plus the real installers. [SPEC.md](SPEC.md) has the full design.

## License

Rewind is free software under the [GNU General Public License v3.0 or later](LICENSE).

Video rendering uses [Remotion](https://www.remotion.dev), which has its own license: it is free for individuals and small companies; larger companies need a [company license](https://www.remotion.dev/license).
