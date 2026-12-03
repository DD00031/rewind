import json
from datetime import date

import pytest
from fastapi.testclient import TestClient

from rewind.config import presets as P
from rewind.ingest.listenbrainz_export import iter_export
from rewind.server import create_app
from rewind.stats.engine import compute_stats, write_stats
from rewind.store.dedup import run_dedup
from rewind.synthetic import fake_enrichment, generate, write_export_zip


def write(dir_, name, body):
    (dir_ / f"{name}.yaml").write_text(body)


def test_builtin_presets_resolve():
    files = P.find_files()
    assert {"minimal", "wrapped-like", "all-out"} <= set(files)
    minimal = P.resolve("minimal", files)
    assert [s.id for s in minimal.slides][0] == "intro" and minimal.theme == "mono"
    all_out = P.resolve("all-out", files)
    ids = [s.id for s in all_out.slides]
    assert ids[-1] == "summary-card" and "lost-and-found" in ids and all_out.chain == ["wrapped-like", "all-out"]
    assert minimal.web.advance == "tap"  # the web player waits for a tap unless a preset says auto


def test_extends_enable_disable_params(tmp_path):
    write(tmp_path, "base", "name: base\ntheme: mono\nslides:\n  order: [intro, a, b, summary-card]\n"
                            "  params:\n    a: {count: 5, x: 1}\nvideo: {fps: 30}\n")
    write(tmp_path, "mine", "name: mine\nextends: base\nslides:\n  disable: [b]\n  enable: [c]\n"
                            "  params:\n    a: {count: 3}\nvideo: {share_safe: true}\n")
    files = {p.stem: p for p in tmp_path.glob("*.yaml")}
    p = P.resolve("mine", files)
    assert [s.id for s in p.slides] == ["intro", "a", "c", "summary-card"]
    assert p.slides[1].params == {"count": 3, "x": 1}
    assert p.theme == "mono" and p.video.fps == 30 and p.video.share_safe


def test_preset_errors(tmp_path):
    write(tmp_path, "a", "name: a\nextends: b\n")
    write(tmp_path, "b", "name: b\nextends: a\n")
    write(tmp_path, "c", "name: c\nslides: {bogus: 1}\n")
    files = {p.stem: p for p in tmp_path.glob("*.yaml")}
    with pytest.raises(P.PresetError, match="loop"):
        P.resolve("a", files)
    with pytest.raises(P.PresetError, match="bogus"):
        P.resolve("c", files)
    with pytest.raises(P.PresetError, match="unknown preset"):
        P.resolve("nope", files)


def test_server_serves_data_and_blocks_traversal(tmp_path, store, cfg, classifier):
    zip_path = write_export_zip(tmp_path / "e.zip", generate(date(2025, 6, 1), date(2026, 3, 1), per_day=5))
    for b in iter_export(zip_path, classifier):
        store.insert(b)
    run_dedup(store, 30)
    fake_enrichment(store, cfg, clips=False)
    s = compute_stats(store, cfg, year=2026)
    write_stats(s, cfg.out_dir, cfg.media_dir)
    (cfg.out_dir / "secret.txt").write_text("no")

    c = TestClient(create_app(cfg.out_dir))
    idx = c.get("/data/index.json").json()
    assert idx["labels"] == ["2026"] and idx["default_preset"] == "minimal"
    assert c.get("/data/2026/stats.json").json()["meta"]["label"] == "2026"
    assert c.get("/data/presets/minimal.json").json()["slides"][0]["id"] == "intro"
    cover = s.tops.tracks[0].cover
    assert cover and c.get(f"/data/2026/{cover}").status_code == 200
    assert c.get("/data/2026/../secret.txt").status_code == 404
    assert c.get("/data/2026/%2e%2e/secret.txt").status_code == 404
    assert c.get("/data/presets/nope.json").status_code == 404


def test_target_seconds():
    def t(v):
        p = P.resolve("minimal")
        p.video.target_length = v
        return P.target_seconds(p)

    assert (t("90s"), t("2m"), t("1m30s"), t("75"), t(None)) == (90, 120, 90, 75, None)


def test_wrapped_like_order_and_captions():
    p = P.resolve("wrapped-like", P.find_files())
    ids = [s.id for s in p.slides]
    assert ids[0] == "intro" and ids[-1] == "summary-card" and "top-song-quiz" in ids
    allout = P.resolve("all-out", P.find_files())
    assert ids == [i for i in (s.id for s in allout.slides) if i in ids]
    assert allout.slides[-1].id == "summary-card"


def test_editor_saves_and_deletes_user_presets(tmp_path, monkeypatch):
    monkeypatch.setattr(P, "user_dir", lambda: tmp_path / "presets")
    local = TestClient(create_app(tmp_path / "out"), client=("127.0.0.1", 5000))
    remote = TestClient(create_app(tmp_path / "out"), client=("192.168.1.20", 5000))
    assert local.get("/data/index.json").json()["editable"] is True
    assert remote.get("/data/index.json").json()["editable"] is False

    body = local.get("/data/presets/wrapped-like.json").json()
    body["slides"] = [s for s in body["slides"] if s["id"] != "intro-track"][::-1]
    body["slides"][0]["params"] = {"hello": 1}
    body["theme"] = "palette"
    body["video"]["beat_sync"] = True
    assert remote.put("/api/presets/mine", json=body).status_code == 403
    r = local.put("/api/presets/mine", json=body)
    assert r.status_code == 200, r.text
    saved = r.json()
    assert [s["id"] for s in saved["slides"]] == [s["id"] for s in body["slides"]]
    assert saved["theme"] == "palette" and saved["video"]["beat_sync"] and saved["slides"][0]["params"] == {"hello": 1}
    assert "mine" in local.get("/data/index.json").json()["user_presets"]
    text = (tmp_path / "presets" / "mine.yaml").read_text()
    assert "extends" not in text and P.read_file(tmp_path / "presets" / "mine.yaml").name == "mine"

    assert local.put("/api/presets/Bad Name", json=body).status_code == 400
    assert local.put("/api/presets/x", json={**body, "slides": []}).status_code == 400
    assert local.put("/api/presets/x", json={**body, "slides": body["slides"][:1] * 2}).status_code == 400

    # Saving under a built-in's name shadows it; deleting brings the built-in back.
    assert local.put("/api/presets/minimal", json=body).json()["theme"] == "palette"
    assert local.delete("/api/presets/minimal").json() == {"deleted": "minimal", "still_known": True}
    assert local.get("/data/presets/minimal.json").json()["theme"] != "palette"
    assert local.delete("/api/presets/wrapped-like").status_code == 404
    assert local.delete("/api/presets/mine").status_code == 200
    assert local.get("/data/presets/mine.json").status_code == 404
