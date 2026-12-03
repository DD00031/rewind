from rewind.config.settings import OriginRule
from rewind.ingest.parse import parse_listen
from rewind.store.dedup import reclassify, run_dedup
from rewind.store.origin import OriginClassifier

from conftest import listen


def rows(classifier, *listens, source="lb_export"):
    return [parse_listen(l, source, classifier) for l in listens]


def test_origin_defaults(classifier):
    c = classifier.classify
    assert c({"submission_client": "Navidrome", "submission_client_version": "0.53"}) == "navidrome"
    assert c({"music_service": "spotify.com"}) == "spotify"
    assert c({"origin_url": "https://open.spotify.com/track/x"}) == "spotify"
    assert c({"submission_client": "Last.fm Import"}) == "other"
    assert c({}) == "other"


def test_origin_rules_need_all_fields():
    c = OriginClassifier([OriginRule(origin="navidrome", match={"submission_client": "foo", "media_player": "bar"})])
    assert c.classify({"submission_client": "foo"}) == "other"
    assert c.classify({"submission_client": "Foo!", "media_player": "BAR"}) == "navidrome"


def test_dedup_window(store, classifier):
    store.insert(rows(classifier,
        listen(1000, track="A", music_service="spotify.com"),
        listen(1010, track="a ", submission_client="Navidrome"),  # same track (normalized), 10s later
        listen(1025, track="A"),  # 25s after the kept one: duplicate
        listen(1045, track="A"),  # 45s after the kept one: a real repeat even though 20s after the previous
        listen(1005, track="B"),
    ))
    assert run_dedup(store, 30) == 2
    kept = store.con.execute("SELECT epoch(listened_at)::INT FROM listens WHERE NOT is_duplicate ORDER BY 1").fetchall()
    assert [k[0] for k in kept] == [1000, 1005, 1045]
    # Rows are flagged, never deleted, and flags are recomputed from scratch.
    assert store.count() == 5
    assert run_dedup(store, 0) == 0


def test_same_listen_from_api_and_export_is_one_row(store, classifier):
    l = listen(5000, artist="X", track="Y")
    assert store.insert(rows(classifier, l, source="lb_export")) == 1
    assert store.insert(rows(classifier, l, source="lb_api")) == 0


def test_reclassify(store, cfg, classifier):
    store.insert(rows(classifier, listen(1, submission_client="MyPlayer")))
    cfg.origin_rules = [OriginRule(origin="navidrome", match={"submission_client": "myplayer"})]
    assert reclassify(store, cfg) == {"navidrome": 1}


def test_featuring_groups_under_primary_artist(classifier):
    a, b = rows(classifier, listen(1, artist="Band feat. Guest", track="Song"), listen(2, artist="Band", track="Song"))
    assert a.artist_key == b.artist_key == "band" and a.track_key == b.track_key
