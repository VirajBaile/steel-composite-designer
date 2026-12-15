"""Desktop entry point: local server + app window (Edge WebView2 via pywebview), like SOFiSTiK Viewer."""
from __future__ import annotations

import argparse
import os
import sys
import webbrowser

from scd import APP_NAME, __version__

from .server import DATA_DIR, App, start

WEBVIEW_ARGS = "--disable-features=Translate --disable-background-timer-throttling"


def ensure_streams() -> None:
    """Windowed exe: PyInstaller leaves sys.stdout / sys.stderr as None."""
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w")


def _ask(text: str) -> bool:
    if sys.platform == "win32":
        import ctypes
        return ctypes.windll.user32.MessageBoxW(None, text, APP_NAME, 0x4 | 0x30) == 6
    return True


def close_guard(session, ask=None):
    """Window closing handler: with unsaved changes, ask first (Viraj, v0.11.1). Returning False keeps the window open."""
    ask = ask or _ask
    if not getattr(session, "dirty", False):
        return True
    name = session.path.name if getattr(session, "path", None) else "this project"
    return bool(ask(f"You have unsaved changes in {name}.\n\nClose without saving?\n\n"
                    "Choose No to go back, then press Save (Ctrl+S)."))


def main(argv: list[str] | None = None) -> int:
    ensure_streams()
    ap = argparse.ArgumentParser(description=APP_NAME)
    ap.add_argument("file", nargs="?", help=".sbd project to open")
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--browser", action="store_true", help="open in the default browser instead of the app window")
    a = ap.parse_args(argv)

    app = App()
    if a.file and a.file.lower().endswith(".sbd"):
        app.session.open(a.file)
    start(app, a.port)
    url = f"http://127.0.0.1:{app.port}/?k={app.key}"

    if not a.browser:
        try:
            import webview
            os.environ.setdefault("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", WEBVIEW_ARGS)
            store = DATA_DIR / "webview"
            store.mkdir(parents=True, exist_ok=True)
            app.window = webview.create_window(f"{APP_NAME} {__version__}", url, width=1440, height=900,
                                               min_size=(1100, 680), maximized=True, text_select=True)
            app.window.events.closing += lambda: close_guard(app.session)
            webview.start(gui="edgechromium", private_mode=False, storage_path=str(store), debug=False)
            return 0
        except Exception:  # noqa: BLE001 - no WebView2: offer the browser
            if not _ask("The app window needs Microsoft WebView2, which was not found on this PC.\n\n"
                        "Install the \"WebView2 Runtime\" from microsoft.com, or open the app in your browser now?"):
                return 1
    webbrowser.open(url)
    import time
    while True:          # keep the server alive for the browser tab
        time.sleep(3600)


if __name__ == "__main__":
    sys.exit(main())
