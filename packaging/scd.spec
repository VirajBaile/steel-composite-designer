# PyInstaller spec: one-folder windowed build of Steel Composite Designer.
# Build from the repo root:  pyinstaller packaging/scd.spec --noconfirm
# The window is Edge WebView2 (pywebview), as in SOFiSTiK Viewer. The UI is plain HTML/CSS/JS in scd/ui.
from pathlib import Path

root = Path(SPECPATH).parent

a = Analysis(
    [str(root / "packaging" / "launch.py")],
    pathex=[str(root)],
    datas=[(str(root / "scd" / "ui"), "scd/ui"), (str(root / "scd" / "examples"), "scd/examples"),
           (str(root / "scd" / "report" / "assets"), "scd/report/assets"),
           (str(root / "scd" / "knowledge" / "data"), "scd/knowledge/data"),
           (str(root / "scd" / "knowledge" / "viewer.html"), "scd/knowledge")],
    hiddenimports=["webview", "webview.platforms.edgechromium", "webview.platforms.winforms", "clr",
                   "matplotlib.backends.backend_agg"],
    excludes=["tkinter", "PyQt5", "PyQt6", "PySide6", "IPython", "pytest", "playwright"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="SteelCompositeDesigner",
          console=False, icon=str(root / "packaging" / "scd.ico"))
coll = COLLECT(exe, a.binaries, a.datas, name="SteelCompositeDesigner")
