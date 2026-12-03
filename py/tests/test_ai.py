import json
import wave
from datetime import date

import httpx
import numpy as np
import pytest

from rewind.ai import device, results
from rewind.ai.audio_analysis import SR, from_wav, numpy_features, to_wav
from rewind.ai.image import ImageJob, colour_name, generate, jobs_for, prompt_for
from rewind.ai.llm import LLM, LLMError
from rewind.ai.narrative import StoryOut, write_captions, write_story
from rewind.ai.tts import narrate
from rewind.config.settings import LLMConfig
from rewind.ingest.listenbrainz_export import iter_export
from rewind.stats.engine import compute_stats, write_stats
from rewind.store.dedup import run_dedup
from rewind.synthetic import fake_enrichment, generate as gen_listens, write_export_zip


@pytest.fixture
def year_stats(tmp_path, store, cfg, classifier):
    zip_path = write_export_zip(tmp_path / "e.zip", gen_listens(date(2025, 6, 1), date(2026, 12, 31), per_day=6))
    for b in iter_export(zip_path, classifier):
        store.insert(b)
    run_dedup(store, 30)
    fake_enrichment(store, cfg, clips=False)
    return compute_stats(store, cfg, year=2026)


# -- device -------------------------------------------------------------------

def test_device_selection_is_central_and_safe():
    d = device.select("auto")
    assert d.kind in ("cuda", "mps", "cpu")
    assert d.onnx_providers()[-1] == "CPUExecutionProvider"
    assert device.select("cpu").kind == "cpu"


# -- LLM client ---------------------------------------------------------------

class FakeServer:
    """An OpenAI-compatible /chat/completions that replays canned answers and records requests."""

    def __init__(self, answers, reject=()):
        self.answers, self.reject, self.requests = list(answers), set(reject), []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "test-model"}]})
        body = json.loads(request.content)
        self.requests.append(body)
        if "reasoning_effort" in body and "reasoning" in self.reject:
            return httpx.Response(400, json={"error": "unknown parameter reasoning_effort"})
        fmt = (body.get("response_format") or {}).get("type", "none")
        if fmt in self.reject:
            return httpx.Response(400, json={"error": f"{fmt} not supported"})
        return httpx.Response(200, json={"choices": [{"message": {"content": self.answers.pop(0)}}]})


def llm_with(server: FakeServer) -> LLM:
    return LLM(LLMConfig(model="test-model"), http=httpx.Client(transport=httpx.MockTransport(server)))


def test_llm_falls_back_on_formats_and_retries_invalid_json():
    story = {"eras": ["A", "B"], "book": {"title": "T", "subtitle": "S"}, "sound_status": "x"}
    server = FakeServer(["<think>hmm</think> not json", "```json\n" + json.dumps(story) + "\n```"],
                        reject={"json_schema", "reasoning"})
    llm = llm_with(server)
    assert llm.available() == (True, "test-model at http://localhost:11434/v1")
    out = llm.chat_json("sys", "user", StoryOut)
    assert out.eras == ["A", "B"]
    sent = server.requests
    assert sent[0]["response_format"]["type"] == "json_schema" and sent[0]["reasoning_effort"] == "none"
    assert sent[-1]["response_format"]["type"] == "json_object" and "reasoning_effort" not in sent[-1]
    assert sent[-1]["messages"][-1]["content"].startswith("That wasn't valid")


def test_llm_gives_up_after_two_bad_answers():
    with pytest.raises(LLMError):
        llm_with(FakeServer(["nope", "still nope"])).chat_json("s", "u", StoryOut)


def test_model_missing_is_reported():
    llm = LLM(LLMConfig(model="other"), http=httpx.Client(transport=httpx.MockTransport(FakeServer([]))))
    ok, msg = llm.available()
    assert not ok and "test-model" in msg


# -- narrative ----------------------------------------------------------------

def test_captions_keep_only_honest_rewrites(year_stats):
    s = year_stats
    top = s.tops.tracks[0]
    other = s.tops.artists[1].artist
    templates = {
        "minutes": "573 hours of music. That's a lot of listening.",
        "top-tracks": f"“{top.track}” was the one you came back to most: {top.plays} times.",
        "intro": "This was your 2026 in music.",
        "discoveries": "3 artists were new to you this year.",
        "trading-cards": "Your top three, collected.",
    }
    answers = [
        "573 hours: music basically had a part-time job with you.",        # ok
        f"You played “{top.track}” more than {top.plays} times.",           # vague number -> retry
        f"“{top.track}” was your constant: {top.plays} plays.",              # ok on retry
        "This was your 2026 in music.",                                     # same as template -> retry
        "This was your 2026 in music, again.",                              # ok enough (different)
        "You found 7 new artists this year.",                               # wrong number -> retry
        "You found 12 new artists.",                                        # wrong again -> template
        f"Your top three, led by {other}.",                                 # names an artist not on the slide
        "Three favourites, safely in your binder.",                         # ok
    ]
    llm = llm_with(FakeServer([json.dumps({"text": a}) for a in answers]))
    caps = write_captions(llm, s, templates)
    assert caps["minutes"].startswith("573 hours")
    assert caps["top-tracks"] == f"“{top.track}” was your constant: {top.plays} plays."
    assert "discoveries" not in caps  # fell back to its template
    assert caps["trading-cards"] == "Three favourites, safely in your binder."
    assert caps["intro"] == "This was your 2026 in music, again."


def test_story_and_results_roundtrip(year_stats, store, cfg):
    s = year_stats
    n = len(s.eras)
    names = [f"Era {i}" for i in range(n)]
    answer = {"eras": names, "book": {"title": "The Long Loop", "subtitle": "A year on repeat"},
              "sound_status": "You stuck with what you love."}
    story = write_story(llm_with(FakeServer([json.dumps(answer)])), s)
    results.save(store, s, "story", story, "test-model")
    results.save(store, s, "captions", {"intro": "Hello, 2026."}, "test-model")

    again = compute_stats(store, cfg, year=2026)  # stats keep the AI text while the numbers match
    assert [e.name for e in again.eras] == names and all(e.name_source == "llm" for e in again.eras)
    assert again.book.title == "The Long Loop" and again.book.chapters == names and again.book.source == "llm"
    assert again.sound_status.text == "You stuck with what you love."
    assert again.ai.captions == {"intro": "Hello, 2026."} and again.ai.model == "test-model"

    # different numbers -> the text is stale and not attached
    store.con.execute("UPDATE ai_results SET fingerprint = 'old'")
    assert compute_stats(store, cfg, year=2026).ai is None


def test_wrong_era_count_is_ignored(year_stats):
    answer = {"eras": ["only one"], "book": {"title": "T", "subtitle": "S"}, "sound_status": "x"}
    story = write_story(llm_with(FakeServer([json.dumps(answer)])), year_stats)
    assert story["eras"] == []


# -- audio analysis -----------------------------------------------------------

def tone(freqs, seconds=8.0, bpm=None, loud=0.3):
    t = np.arange(int(seconds * SR)) / SR
    y = sum(np.sin(2 * np.pi * f * t) for f in freqs) / len(freqs) * loud
    if bpm:
        beat = 60 / bpm
        y = y + 0.6 * np.sin(2 * np.pi * 60 * t) * np.exp(-(t % beat) / 0.04)
    return y.astype(np.float32)


def test_numpy_features_tell_loud_fast_from_quiet_slow_and_major_from_minor():
    c_major = [261.6, 329.6, 392.0]
    c_minor = [261.6, 311.1, 392.0]
    loud = numpy_features(tone(c_major, bpm=150, loud=0.4))
    quiet = numpy_features(tone(c_major, bpm=75, loud=0.02))
    assert loud.energy > quiet.energy + 0.2
    assert loud.engine == "numpy" and 0 <= loud.valence <= 1
    assert numpy_features(tone(c_major)).mode == "major"
    assert numpy_features(tone(c_minor)).mode == "minor"


def test_wav_roundtrip():
    y = tone([440.0], seconds=1)
    back, sr = from_wav(to_wav(y))
    assert sr == SR and np.allclose(back, y, atol=1e-3)


def test_mood_energy_from_features(year_stats):
    m = year_stats.mood_energy
    assert m and m.engine == "synthetic" and m.coverage == 1.0
    assert len(m.months) == 12 and all(0 <= x.energy <= 1 for x in m.months)
    assert m.peak_energy_month in {x.month for x in m.months}
    assert m.most_energetic and m.calmest


# -- TTS, images --------------------------------------------------------------

def test_narrate_writes_and_reuses_wavs(tmp_path):
    calls = []

    def synth(text):
        calls.append(text)
        return np.zeros(24000, dtype=np.float32), 24000

    lines = {"intro": "Hello there.", "minutes": "Lots of minutes."}
    out = narrate(lines, tmp_path / "voice", "media/voice/2026", synth)
    assert set(out) == set(lines) and out["intro"]["src"].startswith("media/voice/2026/intro-")
    assert out["intro"]["duration"] == pytest.approx(1.1, abs=0.01)  # 1 s + 2 x 50 ms padding
    with wave.open(str(tmp_path / "voice" / out["intro"]["src"].split("/")[-1])) as w:
        assert w.getframerate() == 24000
    narrate(lines, tmp_path / "voice", "media/voice/2026", synth)
    assert len(calls) == 2  # unchanged lines aren't synthesized again


def test_image_prompts_are_abstract_and_files_cached(year_stats, tmp_path):
    jobs = jobs_for(year_stats, 3)
    assert [j.key for j in jobs][-1] == "background" and len(jobs) == 4
    names = {a.artist.lower() for a in year_stats.tops.artists[:10]}
    for j in jobs:
        assert not any(n in j.prompt.lower() for n in names)  # never the artist in the prompt
    assert colour_name("#ff0000") == "red" and "teal" in prompt_for(["#1e9696"], "jazz")
    made = []

    def make(job: ImageJob) -> bytes:
        made.append(job.key)
        return b"\x89PNG fake"

    art = generate(jobs, make, tmp_path / "art", "media/art/2026")
    generate(jobs, make, tmp_path / "art", "media/art/2026")
    assert len(made) == 4 and art["background"].startswith("media/art/2026/background-")


def test_ai_media_is_copied_with_stats(year_stats, store, cfg, tmp_path):
    voice_dir = cfg.media_dir / "voice" / "2026"
    voice = narrate({"intro": "Hi."}, voice_dir, "media/voice/2026", lambda t: (np.zeros(2400, np.float32), 24000))
    results.save(store, year_stats, "voice", voice)
    s = compute_stats(store, cfg, year=2026)
    path = write_stats(s, cfg.out_dir, cfg.media_dir)
    assert (path.parent / s.ai.voice["intro"].src).is_file()


# -- worker -------------------------------------------------------------------

def test_worker_analyzes_for_a_remote_client(cfg, monkeypatch):
    from fastapi.testclient import TestClient

    from rewind.ai.worker import TOKEN_ENV, RemoteWorker, create_app

    cfg.ai.audio_analysis.engine = "numpy"
    monkeypatch.setenv(TOKEN_ENV, "s3cret")
    client = TestClient(create_app(cfg, log=lambda m: None))
    assert client.get("/info").status_code == 401
    remote = RemoteWorker("http://testserver", http=client)
    remote.http.headers["Authorization"] = "Bearer s3cret"
    assert remote.info()["analysis_engine"] == "numpy"
    f = remote.analyze(tone([261.6, 329.6, 392.0], bpm=120))
    assert f.engine == "numpy" and f.bpm == pytest.approx(120, rel=0.03)
