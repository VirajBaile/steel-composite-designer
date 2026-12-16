"""Two app windows share one WebView2 cookie store, and cookies are per host, not per port. Each window must keep
its own key so the first does not silently lose Save and Run once a second opens (QA v0.13.10)."""
import json
import tempfile
import urllib.request
from http.cookiejar import CookieJar

from scd.app.server import App, start


def _opener():
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))


def test_two_windows_on_one_cookie_store_both_keep_working():
    a, b = App(key="ka", data_dir=tempfile.mkdtemp()), App(key="kb", data_dir=tempfile.mkdtemp())
    sa, sb = start(a), start(b)
    try:
        op = _opener()                                            # one shared cookie jar, like WebView2
        op.open(f"http://127.0.0.1:{a.port}/?k=ka").read()
        op.open(f"http://127.0.0.1:{b.port}/?k=kb").read()       # second window opens later
        for app in (a, b):
            r = op.open(f"http://127.0.0.1:{app.port}/api/meta")
            assert r.status == 200 and json.loads(r.read())
    finally:
        sa.shutdown(); sb.shutdown()
