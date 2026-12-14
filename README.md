# Steel Composite Designer

Desktop design software for steel and steel-composite bridge girders to IRC codes
(IRC:22, IRC:24, IRC:SP:120, IRC:SP:143). Forces come from Midas or SOFiSTiK grillage models.

## Engine modules (QA'd and signed off one at a time)

| # | Module | Folder | Status |
|---|--------|--------|--------|
| 1 | Design Data (geometry, deck, materials, IRC:22 effective width) | `scd/modules/design_data` | Draft (in QA with Viraj) |
| 2 | Section Properties and classification | `scd/modules/section_properties` | Draft (in QA with Viraj) |
| 3 | ULS Flexure | - | planned |
| 4 | ULS Shear | - | planned |
| 5 | SLS | - | planned |
| 6 | Fatigue | - | planned |
| 7 | Shear Studs | - | planned |
| 8 | Stiffeners, Welds, Splice, Cross Girder, Bracing, Seismic Stopper | - | planned |

Each module has its own tests and a QA pack (calc-sheet PDF + Excel comparison):
`python tools/make_qa_pack.py qa_pack`. Differences found against the reference Excel are listed in
`docs/known-differences.md`.

## Develop

    python -m venv .venv && .venv\Scripts\activate
    pip install -e .[dev]
    pytest -q
    python -m scd.app.main            # app window (Edge WebView2)
    python -m scd.app.main --browser  # same UI in your browser

Use the python.org Python (3.11 to 3.14), not Anaconda. The window is Edge WebView2 through pywebview, the same as SOFiSTiK Viewer.

## Build the .exe (Windows)

    powershell -ExecutionPolicy Bypass -File packaging\build.ps1
