# Steel Composite Designer

Desktop design software for steel and steel-composite bridge girders to IRC codes
(IRC:22, IRC:24, IRC:SP:120, IRC:SP:143). Forces come from Midas or SOFiSTiK grillage models.

## Engine modules (QA'd and signed off one at a time)

| # | Module | Folder | Status |
|---|--------|--------|--------|
| 1 | Section Properties | `scd/modules/section_properties` | Draft (in QA with Viraj) |
| 2 | ULS Flexure | - | planned |
| 3 | ULS Shear | - | planned |
| 4 | SLS | - | planned |
| 5 | Fatigue | - | planned |
| 6 | Shear Studs | - | planned |
| 7 | Stiffeners, Welds, Splice, Cross Girder, Bracing, Seismic Stopper | - | planned |

Each module has its own tests and a QA pack (calc-sheet PDF + Excel comparison):
`python tools/make_qa_pack.py qa_pack`. Differences found against the reference Excel are listed in
`docs/known-differences.md`.

## Develop

    python -m venv .venv && .venv\Scripts\activate
    pip install -e .[dev]
    pytest -q
    python -m scd.gui.app

Use the python.org Python (3.11 to 3.14), not Anaconda: Anaconda's MSVC runtime stops PySide6 loading.

## Build the .exe (Windows)

    powershell -ExecutionPolicy Bypass -File packaging\build.ps1
