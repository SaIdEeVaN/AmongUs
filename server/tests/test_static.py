"""The portal's static files: the in-browser test runtime is big, so it is served as WebAssembly, cached for good and compressed once."""
import gzip

from fastapi.testclient import TestClient

from conftest import PACK

from amongus import api  # noqa: E402
from amongus.main import create_app  # noqa: E402


def make_client(tmp_path, monkeypatch):
    dist = tmp_path / "ui"
    (dist / "runtime" / "v1").mkdir(parents=True)
    (dist / "assets").mkdir()
    (dist / "index.html").write_text("<html>portal</html>")
    (dist / "runtime" / "v1" / "engine.wasm").write_bytes(b"\0asm\1\0\0\0" + bytes(range(256)) * 400)
    (dist / "runtime" / "v1" / "stdlib.zip").write_bytes(b"PK" + b"0" * 5000)
    (dist / "runtime" / "v1" / "loader.mjs").write_text("export const x = 1;\n" * 200)
    (dist / "art.webp").write_bytes(b"RIFF" + b"x" * 4000)
    monkeypatch.setenv("AMONGUS_UI", str(dist))
    app = create_app(data_dir=tmp_path / "data", pack_dir=PACK, demo=True, lite=True, start_loops=False)
    return TestClient(app), dist, app


def test_the_runtime_is_served_as_wasm_and_cached_forever(tmp_path, monkeypatch):
    client, dist, app = make_client(tmp_path, monkeypatch)
    plain = client.get("/runtime/v1/engine.wasm", headers={"Accept-Encoding": "identity"})
    assert plain.headers["content-type"] == "application/wasm"
    assert "immutable" in plain.headers["cache-control"] and "max-age=31536000" in plain.headers["cache-control"]
    assert plain.headers["vary"] == "Accept-Encoding" and "content-encoding" not in plain.headers
    assert plain.content == (dist / "runtime" / "v1" / "engine.wasm").read_bytes()
    assert client.get("/runtime/v1/loader.mjs").headers["content-type"].startswith("text/javascript")
    assert "immutable" not in client.get("/art.webp").headers["cache-control"]  # replaceable artwork is cached for a day only
    app.state.game.pool.shutdown(wait=False, cancel_futures=True)


def test_large_text_and_wasm_are_gzipped_once_and_already_compressed_files_never(tmp_path, monkeypatch):
    client, dist, app = make_client(tmp_path, monkeypatch)
    original = (dist / "runtime" / "v1" / "engine.wasm").read_bytes()
    calls = []
    real = gzip.compress
    monkeypatch.setattr(api.gzip, "compress", lambda data, **kw: calls.append(len(data)) or real(data, **kw))
    first = client.get("/runtime/v1/engine.wasm", headers={"Accept-Encoding": "gzip"})
    again = client.get("/runtime/v1/engine.wasm", headers={"Accept-Encoding": "gzip, br"})
    assert first.headers["content-encoding"] == "gzip" and first.content == original == again.content
    assert int(first.headers["content-length"]) < len(original) // 2
    assert len(calls) == 1  # 70 laptops, one compression
    assert "content-encoding" not in client.get("/runtime/v1/stdlib.zip", headers={"Accept-Encoding": "gzip"}).headers
    assert "content-encoding" not in client.get("/art.webp", headers={"Accept-Encoding": "gzip"}).headers
    (dist / "runtime" / "v1" / "loader.mjs").write_text("export const y = 2;\n" * 300)  # a rebuilt file is never served from the old cache
    assert b"y = 2" in client.get("/runtime/v1/loader.mjs", headers={"Accept-Encoding": "gzip"}).content
    app.state.game.pool.shutdown(wait=False, cancel_futures=True)
    assert gzip.decompress(api._compressed(dist / "runtime" / "v1" / "loader.mjs")).startswith(b"export const y")


def test_unknown_paths_still_fall_back_to_the_portal_and_the_api_stays_json(tmp_path, monkeypatch):
    client, _dist, app = make_client(tmp_path, monkeypatch)
    assert client.get("/mission").text == "<html>portal</html>"
    assert client.get("/api/nothing-here").status_code == 404
    app.state.game.pool.shutdown(wait=False, cancel_futures=True)
