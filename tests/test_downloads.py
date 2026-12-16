"""Check model integrity without a network connection or real weights."""
import hashlib
import io

import pytest

from monitor import prithvi


@pytest.fixture
def model(tmp_path, monkeypatch):
    files = {name: name.encode() for name in (
        "config.json", "prithvi_mae.py", prithvi.SIZES["tiny"][1]
    )}
    pin = {name: hashlib.sha256(value).hexdigest() for name, value in files.items()}
    pin["revision"] = "a" * 40
    monkeypatch.setattr(prithvi, "ROOT", tmp_path)
    monkeypatch.setitem(prithvi.PINS, "tiny", pin)
    calls = []

    def download(request, timeout):
        url = request.full_url
        assert f"/resolve/{pin['revision']}/" in url
        calls.append(url)
        return io.BytesIO(files[url.rsplit("/", 1)[-1]])

    monkeypatch.setattr(prithvi.urllib.request, "urlopen", download)
    return files, calls


def test_verified_cache_is_reused(model):
    files, calls = model
    folder = prithvi.fetch("tiny")
    assert prithvi.fetch("tiny") == folder
    assert len(calls) == len(files)


def test_bad_download_never_replaces_cache(model):
    files, _ = model
    files["prithvi_mae.py"] = b"truncated"
    with pytest.raises(ValueError, match="SHA-256"):
        prithvi.fetch("tiny")
    assert not (prithvi.ROOT / "tiny" / "prithvi_mae.py").exists()


@pytest.mark.parametrize("name", ["config.json", "prithvi_mae.py", prithvi.SIZES["tiny"][1]])
def test_cache_change_stops_loading(model, name):
    folder = prithvi.fetch("tiny")
    (folder / name).write_bytes(b"changed")
    with pytest.raises(ValueError, match="SHA-256"):
        prithvi.load_encoder("tiny")
