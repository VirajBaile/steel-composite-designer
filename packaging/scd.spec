# PyInstaller spec: one-folder windowed build of Steel Composite Designer.
# Build from the repo root:  pyinstaller packaging/scd.spec --noconfirm
from pathlib import Path

root = Path(SPECPATH).parent

a = Analysis(
    [str(root / "packaging" / "launch.py")],
    pathex=[str(root)],
    datas=[(str(root / "tests" / "fixtures" / "pp83_84a.sbd"), "examples")],
    hiddenimports=["matplotlib.backends.backend_qtagg", "matplotlib.backends.backend_agg"],
    excludes=["tkinter", "PyQt5", "PyQt6", "IPython", "pytest"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="SteelCompositeDesigner",
          console=False, icon=None)
coll = COLLECT(exe, a.binaries, a.datas, name="SteelCompositeDesigner")
