import shutil
import subprocess
from datetime import date

import numpy as np
import pytest

from rewind.ingest.listenbrainz_export import iter_export
from rewind.media.beats import SR, analyze_clips, detect, detect_numpy
from rewind.media.bed import BPM, synth, write_bed
from rewind.stats.engine import compute_stats
from rewind.store.dedup import run_dedup
from rewind.synthetic import fake_enrichment, generate, write_export_zip

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")


def click_track(bpm: float, seconds: float = 20, offset: float = 0.25) -> np.ndarray:
    t = np.arange(int(seconds * SR)) / SR
    y = 0.1 * np.sin(2 * np.pi * 220 * t)
    beat = 60 / bpm
    for b in np.arange(offset, seconds, beat):
        i = int(b * SR)
        n = min(len(y) - i, int(0.15 * SR))
        y[i:i + n] += np.sin(2 * np.pi * 60 * t[:n]) * np.exp(-t[:n] / 0.03)
    return y.astype(np.float32)


@pytest.mark.parametrize("bpm", [84, 100, 123, 140])
def test_numpy_beats_find_tempo_and_phase(bpm):
    info = detect_numpy(click_track(bpm))
    assert info.bpm == pytest.approx(bpm, rel=0.01)
    beat = 60 / bpm
    for b in info.beats[2:-2]:
        err = ((b - 0.25) / beat) % 1
        assert min(err, 1 - err) < 0.1  # within a tenth of a beat of a click


def test_bed_is_a_steady_loop(tmp_path):
    audio, beats = synth(bars=4)
    assert audio.shape[1] == 2 and np.abs(audio).max() <= 0.9
    assert beats[1] - beats[0] == pytest.approx(60 / BPM, abs=1e-3)
    mono = audio.mean(axis=1)
    info = detect_numpy(np.interp(np.arange(0, len(mono), 44100 / SR), np.arange(len(mono)), mono).astype(np.float32))
    assert info.bpm == pytest.approx(BPM, rel=0.01)
    meta = write_bed(tmp_path / "bed.wav", bars=4)
    assert (tmp_path / "bed.wav").stat().st_size > 1000 and meta["duration"] == pytest.approx(4 * 4 * 60 / BPM, abs=0.01)


@needs_ffmpeg
def test_clips_get_beats_and_reach_stats(tmp_path, store, cfg, classifier):
    zip_path = write_export_zip(tmp_path / "e.zip", generate(date(2026, 1, 1), date(2026, 6, 30), per_day=8))
    for b in iter_export(zip_path, classifier):
        store.insert(b)
    run_dedup(store, 30)
    fake_enrichment(store, cfg, clips=True)  # synthesized clips with a kick on every beat, then analyze_clips
    rows = store.con.execute("SELECT path, bpm, beats FROM clips").fetchall()
    assert rows and all(bpm and 85 <= bpm <= 145 and len(beats) > 20 for _, bpm, beats in rows)
    assert analyze_clips(store, cfg.media_dir / "clips")["analyzed"] == 0  # resumable: nothing left

    s = compute_stats(store, cfg, year=2026)
    top = s.tops.tracks[0]
    assert top.clip and top.clip in s.clips
    assert s.clips[top.clip].duration == cfg.navidrome.clip_seconds and s.clips[top.clip].beats == sorted(s.clips[top.clip].beats)


@needs_ffmpeg
def test_detect_reads_files(tmp_path):
    f = tmp_path / "c.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                    "aevalsrc='sin(2*PI*55*t)*exp(-25*mod(t,0.5))':s=44100:d=12", str(f)], check=True)
    info = detect(f, "numpy")
    assert info.bpm == pytest.approx(120, rel=0.01) and info.engine == "numpy"
