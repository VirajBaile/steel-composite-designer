"""Local web server for the app window: static UI from scd/ui and a JSON API over Session.

Only 127.0.0.1/localhost callers holding the per-session key may use /api (the window gets it as a cookie).
"""
from __future__ import annotations

import hmac
import json
import os
import secrets
import sys
import threading
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .session import Session

UI_DIR = Path(__file__).resolve().parents[1] / "ui"
DATA_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "SteelCompositeDesigner"
MIME = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png",
        ".ico": "image/x-icon", ".json": "application/json"}

# POST /api/<name>: Session methods the window may call, with their argument names.
CALLS = {"set_info": ("info",), "set_design": ("design", "girder"), "set_section": ("name", "girder"),
         "add_section": ("name", "copy_from"), "rename_section": ("old", "new"), "delete_section": ("name",),
         "run": (), "new": (), "open": ("path",), "open_example": (), "save": ("path",),
         "export_pdf": ("path",), "set_forces": ("forces",), "fill_placeholder_forces": (), "set_checks": ("checks",), "set_layout": ("layout",), "sync_layout": (), "apply_option": ("module", "location", "option"), "apply_all_options": ("module", "location", "ids"), "forces_template": ("path",),
         "forces_import": ("path",)}


class App:
    """Shared state of one running app."""

    def __init__(self, key: str | None = None, data_dir: Path = DATA_DIR):
        self.session = Session()
        self.key = key or secrets.token_urlsafe(24)
        self.lock = threading.Lock()
        self.window = None          # pywebview window, when running as the desktop app
        self.port = 0
        self.data_dir = Path(data_dir)

    # recent files
    def recent(self) -> list[str]:
        try:
            files = json.loads((self.data_dir / "recent.json").read_text(encoding="utf-8"))
            return [f for f in files if isinstance(f, str) and Path(f).is_file()][:8]
        except (OSError, ValueError):
            return []

    def remember(self, path: str) -> None:
        files = [path] + [f for f in self.recent() if f != path]
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            (self.data_dir / "recent.json").write_text(json.dumps(files[:8]), encoding="utf-8")
        except OSError:
            pass

    # IRC code side window
    def settings(self) -> dict:
        try:
            d = json.loads((self.data_dir / "settings.json").read_text(encoding="utf-8"))
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def codes_dir(self) -> Path | None:
        from scd.knowledge.codes import default_dir
        p = self.settings().get("codes_dir") or os.environ.get("SCD_CODES")
        if p and Path(p).is_dir():
            return Path(p)
        return default_dir([Path(sys.executable).parent, Path(__file__).resolve().parent, Path.cwd()])

    def set_codes_dir(self, path) -> dict:
        if not path:                         # empty: back to the folder found next to the app
            st = self.settings()
            st.pop("codes_dir", None)
        else:
            if not Path(path).is_dir():
                return {"ok": False, "error": f"Folder not found: {path}"}
            st = dict(self.settings(), codes_dir=str(path))
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            (self.data_dir / "settings.json").write_text(json.dumps(st), encoding="utf-8")
        except OSError as e:
            return {"ok": False, "error": str(e)}
        return {"ok": True, "codes_dir": str(self.codes_dir() or "")}

    def clause(self, cite: str) -> dict:
        from scd.knowledge.codes import clause_info, find_pdf
        out = clause_info(cite)
        folder = self.codes_dir()
        out["codes_dir"] = str(folder or "")
        for it in out["items"]:
            f = find_pdf(it["prefix"], folder)
            it["pdf"] = f.name if f else ""
        return out

    def code_pdf(self, prefix: str) -> Path | None:
        from scd.knowledge.codes import find_pdf
        return find_pdf(prefix, self.codes_dir())

    def dialog(self, kind: str, suggested: str = "") -> dict:
        """Native open/save dialog through the app window. In a browser there is none: the page asks for a path."""
        if self.window is None:
            return {"available": False}
        import webview
        types = {"pdf": ("PDF report (*.pdf)",), "xlsx": ("Excel workbook (*.xlsx)",),
                 "xlsx_open": ("Excel workbook (*.xlsx)",)}.get(kind, ("Steel Composite Designer project (*.sbd)",))
        fd = getattr(webview, "FileDialog", None)           # pywebview 6; older versions use constants
        if kind == "folder":
            mode = fd.FOLDER if fd is not None else webview.FOLDER_DIALOG
            res = self.window.create_file_dialog(mode)
            return {"available": True, "path": (res if isinstance(res, str) else res[0]) if res else None}
        if fd is not None:
            mode = fd.OPEN if kind in ("open", "xlsx_open") else fd.SAVE
        else:
            mode = webview.OPEN_DIALOG if kind in ("open", "xlsx_open") else webview.SAVE_DIALOG
        res = self.window.create_file_dialog(mode, save_filename=suggested, file_types=types)
        if not res:
            return {"available": True, "path": None}
        return {"available": True, "path": res if isinstance(res, str) else res[0]}

    def call(self, name: str, body: dict) -> dict:
        with self.lock:
            if name == "dialog":
                return self.dialog(body.get("kind", "open"), body.get("suggested", ""))
            if name == "recent":
                return {"recent": self.recent()}
            if name == "clause":
                return self.clause(body.get("cite", ""))
            if name == "set_codes_dir":
                return self.set_codes_dir(body.get("path"))
            if name not in CALLS:
                raise KeyError(name)
            args = [body.get(a) for a in CALLS[name]]
            try:
                out = getattr(self.session, name)(*args)
            except ValueError as e:
                return {"ok": False, "error": str(e)}
            if name in ("open", "save") and out.get("ok"):
                self.remember(out.get("path") or str(self.session.path))
            return out


def host_ok(host: str | None, port: int) -> bool:
    return (host or "").lower() in (f"127.0.0.1:{port}", f"localhost:{port}")


def key_from(headers, port: int = 0) -> str:
    k = headers.get("X-App-Key") or ""
    if not k and headers.get("Cookie"):
        c = SimpleCookie()
        try:
            c.load(headers.get("Cookie"))
        except Exception:
            return ""
        name = f"sk{port}"                       # one cookie per window: cookies are per host, not per port
        k = c[name].value if name in c else ""
    return k


def make_handler(app: App):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body, ctype="application/json"):
            if isinstance(body, (dict, list)):
                body = json.dumps(body).encode("utf-8")
            elif isinstance(body, str):
                body = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _gate(self, path: str) -> bool:
            ok = host_ok(self.headers.get("Host"), app.port)
            if ok and path.startswith("/api/"):
                ok = hmac.compare_digest(key_from(self.headers, app.port), app.key)
            if not ok:
                self._send(403, {"error": "Open this page from SteelCompositeDesigner.exe"})
            return ok

        def do_GET(self):
            u = urlparse(self.path)
            p = u.path
            if not self._gate(p):
                return
            if p in ("/", ""):
                k = (parse_qs(u.query).get("k") or [""])[0]
                if k and hmac.compare_digest(k, app.key):      # first load: key -> cookie, clean address
                    self.send_response(302)
                    self.send_header("Set-Cookie", f"sk{app.port}={app.key}; HttpOnly; SameSite=Strict; Path=/")
                    self.send_header("Location", "/")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                if not hmac.compare_digest(key_from(self.headers, app.port), app.key):
                    return self._send(403, "<h3>Open this page from SteelCompositeDesigner.exe</h3>",
                                      "text/html; charset=utf-8")
                p = "/index.html"
            try:
                if p == "/api/meta":
                    return self._send(200, app.session.meta())
                if p.startswith("/api/codepdf/"):
                    f = app.code_pdf(p.rsplit("/", 1)[1])
                    if not f:
                        return self._send(404, {"error": "This code's PDF is not in the codes folder"})
                    return self._send(200, f.read_bytes(), "application/pdf")
                if p == "/api/state":
                    with app.lock:
                        st = app.session.state()
                    st["recent"] = app.recent()
                    return self._send(200, st)
                f = (UI_DIR / p.lstrip("/")).resolve()
                if UI_DIR.resolve() not in f.parents or not f.is_file():
                    return self._send(404, {"error": "not found"})
                self._send(200, f.read_bytes(), MIME.get(f.suffix, "application/octet-stream"))
            except Exception as e:  # noqa: BLE001 - report, never kill the server
                self._send(500, {"error": str(e)})

        def do_POST(self):
            p = urlparse(self.path).path
            if not self._gate(p):
                return
            if not p.startswith("/api/"):
                return self._send(404, {"error": "not found"})
            try:
                n = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(n) or b"{}")
                self._send(200, app.call(p[len("/api/"):], body))
            except KeyError:
                self._send(404, {"error": "unknown call"})
            except Exception as e:  # noqa: BLE001
                self._send(500, {"error": str(e)})
    return Handler


def start(app: App, port: int = 0) -> ThreadingHTTPServer:
    class Server(ThreadingHTTPServer):
        daemon_threads = True
        allow_reuse_address = os.name != "nt"
    srv = Server(("127.0.0.1", port), make_handler(app))
    app.port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv
