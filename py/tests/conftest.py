from pathlib import Path

import pytest

from rewind.config.settings import Config
from rewind.store.db import Store
from rewind.store.origin import OriginClassifier


@pytest.fixture
def cfg(tmp_path: Path) -> Config:
    return Config(data_dir=tmp_path / "data", out_dir=tmp_path / "out")


@pytest.fixture
def store(cfg):
    s = Store(cfg.db_path)
    yield s
    s.close()


@pytest.fixture
def classifier(cfg):
    return OriginClassifier(cfg.origin_rules)


def listen(ts: int, artist="Artist", track="Track", album="Album", **ai) -> dict:
    return {"listened_at": ts, "track_metadata": {"artist_name": artist, "track_name": track,
                                                  "release_name": album, "additional_info": ai}}
