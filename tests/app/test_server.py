import json
import urllib.error
import urllib.request

import pytest

from scd.app.server import App, start


@pytest.fixture
def app(tmp_path):
    a = App(key="k123", data_dir=tmp_path)
    srv = start(a)
    yield a
    srv.shutdown()


def _req(app, path, body=None, key="k123", host=None):
    url = f"http://127.0.0.1:{app.port}{path}"
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(url, data=data, method="POST" if body is not None else "GET")
    if key:
        r.add_header("X-App-Key", key)
    if host:
        r.add_header("Host", host)
    with urllib.request.urlopen(r) as resp:
        return resp.status, resp.read()


def test_api_needs_key(app):
    with pytest.raises(urllib.error.HTTPError) as e:
        _req(app, "/api/state", key=None)
    assert e.value.code == 403


def test_foreign_host_refused(app):
    with pytest.raises(urllib.error.HTTPError) as e:
        _req(app, "/api/state", host="evil.example:80")
    assert e.value.code == 403


def test_state_and_set_design_over_http(app):
    st = json.loads(_req(app, "/api/state")[1])
    d = st["project"]["design"]
    d["slab_t"] = 240
    r = json.loads(_req(app, "/api/set_design", {"design": d, "girder": "inner"})[1])
    assert r["errors"] == [] and app.session.project.deck.t == 240


def test_index_served_with_key_and_ui_files(app):
    code, body = _req(app, "/")
    assert code == 200 and b"<html" in body.lower()
    code, body = _req(app, "/style.css", key=None)
    assert code == 200


def test_path_traversal_refused(app):
    with pytest.raises(urllib.error.HTTPError) as e:
        _req(app, "/../session.py", key=None)
    assert e.value.code == 404


def test_value_errors_come_back_as_messages(app):
    r = json.loads(_req(app, "/api/delete_section", {"name": "End"})[1])
    r = json.loads(_req(app, "/api/delete_section", {"name": "Mid"})[1])
    assert r["ok"] is False and "at least one" in r["error"]


def test_save_remembers_recent(app, tmp_path):
    f = tmp_path / "p.sbd"
    json.loads(_req(app, "/api/save", {"path": str(f)})[1])
    assert json.loads(_req(app, "/api/state")[1])["recent"] == [str(f)]


def test_dialog_unavailable_in_browser(app):
    assert json.loads(_req(app, "/api/dialog", {"kind": "open"})[1]) == {"available": False}
