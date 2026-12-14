# Stage 1: I-Girder Skeleton Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Windows .exe in which an engineer enters a composite plate I-girder (end and mid sections, deck, materials), sees a live cross-section sketch, gets section properties for every stage and IRC:24 classification (with the IRC:22 Fig. 4b effective web for slender webs), saves the project, and prints a PDF of design data and section properties that matches sheet 3A of *Design Note for Superstructure PP83-PP84-A.xlsm*.

**Architecture:** Pure-Python calc engine (`scd.core`, `scd.section`, `scd.codes.irc`) that knows nothing about the GUI; every calculation returns `CalcRecord`s (clause, formula, substituted values, result, verdict) which feed the GUI tables and the PDF alike. PySide6 GUI on top; project saved as JSON (`.sbd`); PDF via ReportLab; sketch via matplotlib (one figure function used by both GUI and report).

**Tech Stack:** Python 3.11, PySide6, matplotlib, ReportLab, pytest, pytest-qt, PyInstaller (one-folder build on Windows).

**Spec:** Claude Doc "Steel bridge design software: phase 1 design" — https://claude.ai/artifact/Pa833wzScTFubJfGmX7daL (delivery stage 1).

## Global Constraints

- Internal units: N and mm everywhere in the engine; GUI shows mm / kN / kNm; conversions only at the GUI and import boundaries.
- Steel per IS 2062:2011; concrete per IRC:112; classification per IRC:24-2010 Table 2 (cl. 503.7); composite rules per IRC:22 with IRC:SP:120 as the worked-method reference.
- Every check verdict is computed from its numbers (`utilisation <= 1.0` → OK). No verdict text is ever typed by hand.
- Engine modules must not import PySide6.
- Report template fields (logo, client, project, title block, header/footer) are placeholders in stage 1.
- Repository root on the device: `C:\Viraj\PROJECTS\Steel Composite Designer\SCD\`. Development happens in a cloud git repo and is mirrored there at the end of each task; the .exe is built on the device.
- Product name in UI and report: "Steel Composite Designer". File extension `.sbd`, schema version `1`.

## Review Focus

1. **Plate thickness on a band edge** (t = 20 or 40 mm): IS 2062 strength must take the lower band for t ≥ 20 (E350: t < 20 → 350, 20 ≤ t ≤ 40 → 330, t > 40 → 320). Test in Task 1.
2. **Stacked flange plates**: fy for a flange made of several plates uses their combined thickness (Excel: 2 × 25 → 320 MPa). Test in Task 1.
3. **Blank or zero inputs in the GUI** (web thickness 0, no deck): must show a field error, never crash or divide by zero. Tests in Tasks 2 and 8.
4. **Reopening an older or hand-edited `.sbd`**: unknown keys ignored, missing optional keys defaulted, wrong schema version refused with a readable message. Test in Task 6.
5. **Web that is not slender**: no hole is applied and the "revised" properties equal the original ones. Test in Task 4.

## Known differences from the Excel (to confirm with Viraj, not silently copied)

- Excel classifies flange outstands with the **Rolled** limits (9.4ε/10.5ε/15.7ε). Plate girders are welded; IRC:24 Table 2 gives 8.4ε/9.4ε/13.6ε. The app defaults to **Welded**, with a per-section option.
- Excel's outstand widths are inconsistent: top (600 − 25)/2 = 287.5, mid bottom (800 − 75)/2 = 362.5, end bottom 412.5. The app uses b = (b_f − t_w)/2 (IRC:24 cl. 503.7.3 b), e.g. (600 − 20)/2 = 290.
- Excel ignores the 75 mm deck sheet in composite properties (slab sits on the top flange). The app has a `haunch` input defaulting to 0 to match.

## File Structure

```
SCD/
  pyproject.toml
  scd/
    __init__.py                 version
    core/units.py               mm/kN conversions
    core/records.py             CalcRecord, Verdict
    materials/is2062.py         grades table, fy(), fu()
    section/igirder.py          Plate, IGirder, Deck dataclasses + validation
    section/properties.py       Rect, SectionProps, rect_props()
    section/stages.py           steel_props(), composite_props()
    codes/irc/classification.py IRC:24 Table 2
    codes/irc/effective_web.py  IRC:22 Fig. 4b hole
    codes/irc/section_calcs.py  run_section_calcs() -> SectionReport
    project/model.py            Project dataclass
    project/io.py               save/load .sbd
    report/sketch.py            section_figure()
    report/pdf.py               build_pdf()
    gui/main_window.py, gui/section_form.py, gui/results_view.py, gui/app.py
  tests/  (mirrors scd/), tests/fixtures/pp83_84a.py
  packaging/scd.spec, packaging/build.ps1
```

---

### Task 1: Scaffold, units, records, IS 2062 materials

**Files:** Create `pyproject.toml`, `scd/__init__.py`, `scd/core/units.py`, `scd/core/records.py`, `scd/materials/is2062.py`; Test `tests/materials/test_is2062.py`, `tests/core/test_records.py`.

**Interfaces — Produces:**
- `fy(grade: str, t: float) -> float` (MPa), `fu(grade: str) -> float`, `epsilon(fy: float) -> float = sqrt(250/fy)`.
- `class Verdict(Enum): OK, NOT_OK, INFO`.
- `@dataclass CalcRecord(key: str, title: str, clause: str, formula: str, values: dict[str, tuple[float, str]], result: float, unit: str, limit: float | None = None, verdict: Verdict = Verdict.INFO)` with property `utilisation -> float | None` (result/limit) and `@classmethod check(...)` that sets verdict from `result <= limit`.

Grade table (fu; fy for t < 20 / 20–40 / > 40): E250 410; 250/240/230 · E275 430; 275/265/255 · E300 440; 300/290/280 · E350 490; 350/330/320 · E410 540; 410/390/380 · E450 570; 450/430/420.

- [ ] Step 1: tests

```python
def test_fy_bands():
    assert fy("E350", 19.9) == 350
    assert fy("E350", 20) == 330 and fy("E350", 40) == 330
    assert fy("E350", 50) == 320          # stacked 2x25 flange
def test_epsilon(): assert epsilon(330) == pytest.approx(0.8703882797784892)
def test_unknown_grade(): pytest.raises(ValueError, fy, "E999", 10)
def test_check_verdict():
    r = CalcRecord.check(key="x", title="t", clause="c", formula="f", values={}, result=11.6, unit="", limit=11.84)
    assert r.verdict is Verdict.OK and r.utilisation == pytest.approx(11.6/11.84)
```
- [ ] Step 2: run `pytest tests -q` → FAIL (imports).
- [ ] Step 3: implement. `pyproject.toml` declares deps: PySide6>=6.6, matplotlib>=3.8, reportlab>=4.0; dev: pytest, pytest-qt, pyinstaller.
- [ ] Step 4: `pytest tests -q` → PASS.
- [ ] Step 5: commit `scaffold, units, calc records, IS 2062 grades`.

### Task 2: I-girder geometry and plate-section properties

**Files:** Create `scd/section/igirder.py`, `scd/section/properties.py`, `scd/section/stages.py` (steel part); Test `tests/section/test_steel_props.py`, `tests/fixtures/pp83_84a.py`.

**Interfaces — Produces:**
- `@dataclass Plate(b: float, t: float)`.
- `@dataclass IGirder(top: list[Plate], web_d: float, web_t: float, bottom: list[Plate], grade: str = "E350", flange_type: str = "welded")`; lists ordered from the web outward; `depth` property; `validate() -> list[str]` (empty = valid; messages for any dimension ≤ 0 or empty top/bottom).
- `@dataclass Rect(name: str, b: float, h: float, yc: float)` (yc from bottom of steel).
- `@dataclass SectionProps(A, I, yna, depth_steel, ybot, ytop_girder, Zbot, Ztop_girder, ytop_deck: float | None = None, Ztop_deck: float | None = None)`; all mm-based.
- `rect_props(rects: list[Rect], depth_steel: float, deck_top: float | None = None) -> SectionProps`.
- `steel_rects(g: IGirder, web_hole: tuple[float, float] | None = None) -> list[Rect]` — hole = (start below top of web, length); splits web into `bw1`, `bw2`.
- `steel_props(g, web_hole=None) -> SectionProps`.

Fixture `pp83_84a.py`: `MID = IGirder(top=[Plate(600,25)], web_d=2275, web_t=20, bottom=[Plate(800,25), Plate(750,25)])`, `END = IGirder(top=[Plate(600,25)], web_d=2275, web_t=20, bottom=[Plate(800,25)])`. Task 3 adds `DECK = Deck(b_eff=2250, t=200)` and `M_LONG, M_SHORT = 15, 7.5`.

- [ ] Step 1: tests (sheet 3A rows 116–148)

```python
def test_mid_steel():
    p = steel_props(MID)
    assert p.A == pytest.approx(99250)
    assert p.I == pytest.approx(84024962249.42, rel=1e-9)
    assert p.ybot == pytest.approx(907.5881612, rel=1e-9)
    assert p.Ztop_girder == pytest.approx(58253100.81, rel=1e-9)
    assert p.Zbot == pytest.approx(92580496.13, rel=1e-9)
def test_end_steel():
    p = steel_props(END)
    assert p.A == pytest.approx(80500); assert p.I == pytest.approx(68212975229.48, rel=1e-9)
def test_invalid_web(): assert steel_props_errors(IGirder([Plate(600,25)], 2275, 0, [Plate(800,25)]))
```
(`steel_props_errors` = `g.validate()`; `steel_props` raises `ValueError` on an invalid girder.)
- [ ] Step 2: run → FAIL. Step 3: implement (parallel-axis sum). Step 4: PASS. Step 5: commit `plate I-girder steel section properties`.

### Task 3: Composite transformed section (long and short term)

**Files:** Modify `scd/section/stages.py`, `scd/section/igirder.py`; Test `tests/section/test_composite_props.py`.

**Interfaces — Produces:** `@dataclass Deck(b_eff: float, t: float, haunch: float = 0.0, fck: float = 45, Ecm: float = 34000)`; `composite_props(g: IGirder, deck: Deck, m: float, web_hole=None) -> SectionProps` — slab as a Rect of width `b_eff/m`, thickness `t`, centred at `depth + haunch + t/2`; `ytop_deck`, `Ztop_deck` measured to the top of the slab (Ztop_deck is in steel units, i.e. not divided by m, matching the Excel).

- [ ] Step 1: tests (sheet 3A rows 192–202 and 279–289, metres → mm)

```python
def test_mid_long_term():
    p = composite_props(MID, DECK, 15)
    assert p.A == pytest.approx(129250); assert p.I == pytest.approx(0.13893018135980822e12, rel=1e-9)
    assert p.ybot == pytest.approx(1265.594777562863, rel=1e-9)
    assert p.Zbot == pytest.approx(0.10977461650667047e9, rel=1e-9)
    assert p.Ztop_girder == pytest.approx(0.12811648126110164e9, rel=1e-9)
    assert p.Ztop_deck == pytest.approx(0.10816693901025298e9, rel=1e-9)
def test_mid_short_term():
    p = composite_props(MID, DECK, 7.5)
    assert p.A == pytest.approx(159250); assert p.I == pytest.approx(0.17318665229673605e12, rel=1e-9)
    assert p.Zbot == pytest.approx(0.11633285178991193e9, rel=1e-9)
def test_end_long_term():
    assert composite_props(END, DECK, 15).I == pytest.approx(0.10449124728978135e12, rel=1e-9)
```
- [ ] Steps 2–5 as usual; commit `composite transformed section properties`.

### Task 4: IRC:24 classification and IRC:22 Fig. 4b effective web

**Files:** Create `scd/codes/irc/classification.py`, `scd/codes/irc/effective_web.py`; Test `tests/codes/irc/test_classification.py`, `tests/codes/irc/test_effective_web.py`.

**Interfaces — Produces:**
- `class SectionClass(IntEnum): PLASTIC=1, COMPACT=2, SEMI_COMPACT=3, SLENDER=4`.
- `classify_outstand(b: float, t: float, fy: float, flange_type: str) -> tuple[SectionClass, CalcRecord]` — limits rolled 9.4ε/10.5ε/15.7ε, welded 8.4ε/9.4ε/13.6ε; `b = (b_f − t_w)/2` computed by the caller.
- `classify_web(d: float, tw: float, fy: float) -> tuple[SectionClass, CalcRecord]` — NA at mid-depth limits 84ε/105ε/126ε (Table 2, cl. 503.7).
- `classify_section(g: IGirder, composite: bool) -> tuple[SectionClass, list[CalcRecord]]` — worst of top flange, web (bottom flange in tension shown as INFO); when `composite=True` the top flange is Class 1 (IRC:22 note: restrained by shear connectors per 606.9), recorded with that clause.
- `effective_web_hole(g: IGirder, ytop_steel: float) -> tuple[float, float] | None` — `None` unless web is slender; else `excess = d − 126ε·tw`, `dc = ytop_steel − excess − t_topflange_total`, returns `(0.4·dc, excess)`; `ytop_steel` is the steel-only distance from NA to top of steel.

- [ ] Step 1: tests

```python
def test_web_slender_pp83():           # sheet 3A row 365
    c, r = classify_web(2275, 20, 330); assert c is SectionClass.SLENDER and r.result == pytest.approx(113.75)
def test_top_flange_welded():           # (600-20)/2 / 25 = 11.6 < 13.6ε = 11.837
    c, _ = classify_outstand(290, 25, 330, "welded"); assert c is SectionClass.SEMI_COMPACT
def test_hole_pp83_mid():               # rows 403-409
    s, L = effective_web_hole(MID, ytop_steel=1442.411838790932)
    assert L == pytest.approx(81.62153495820679); assert s == pytest.approx(534.3161215330902)
def test_hole_sp120_example():          # IRC:SP:120 p.95: d=1700, limit 1316, yt=1030.3, tf=20
    ...  # build a girder with tw, fy giving 126ε·tw = 1316; assert s ≈ 250.5 (abs=0.1)
def test_no_hole_when_not_slender():
    g = IGirder([Plate(600,25)], 1500, 20, [Plate(800,25)]); assert effective_web_hole(g, 800) is None
def test_revised_mid_steel():           # rows 450-458
    p = steel_props(MID, web_hole=(534.3161215330902, 81.62153495820679))
    assert p.A == pytest.approx(97617.56930083586); assert p.I == pytest.approx(82846571029.43802, rel=1e-9)
def test_revised_mid_composite():       # summary rows 724-731
    h = (534.3161215330902, 81.62153495820679)
    assert composite_props(MID, DECK, 15, h).I == pytest.approx(0.1385415312312786e12, rel=1e-9)
    assert composite_props(MID, DECK, 7.5, h).Ztop_deck == pytest.approx(0.16266464949089668e9, rel=1e-9)
```
For the SP:120 case pick `tw=12`, `fy` such that `126·sqrt(250/fy)·12 = 1316` (fy ≈ 330.0); assert with `abs=0.5`.
- [ ] Steps 2–5; commit `IRC:24 classification and IRC:22 effective web`.

### Task 5: Section calculation runner

**Files:** Create `scd/codes/irc/section_calcs.py`; Test `tests/codes/irc/test_section_calcs.py`.

**Interfaces — Consumes:** Tasks 2–4. **Produces:**
- `@dataclass StageProps(name: str, props: SectionProps)`; names exactly `"Steel only"`, `"Composite m=7.5"`, `"Composite m=15"` (m taken from inputs, label formatted with `:g`).
- `@dataclass SectionReport(label: str, girder: IGirder, cls: SectionClass, hole: tuple|None, original: list[StageProps], revised: list[StageProps], records: list[CalcRecord])`.
- `run_section_calcs(label: str, g: IGirder, deck: Deck, m_short: float, m_long: float) -> SectionReport` — order: steel props → classification (steel and composite) → hole from steel-only `ytop_girder` → revised props for the three stages (identical to original when no hole).

- [ ] Step 1: tests — PP83 mid: `cls is SLENDER` before revision, revised web class SEMI_COMPACT; `revised[0].props.A ≈ 97617.569`; END: `revised[2].props.Zbot ≈ 0.0720225578233356e9` (rel 1e-9); non-slender girder → `revised == original`.
- [ ] Steps 2–5; commit `section calc runner`.

### Task 6: Project model and `.sbd` files

**Files:** Create `scd/project/model.py`, `scd/project/io.py`; Test `tests/project/test_io.py`.

**Interfaces — Produces:**
- `@dataclass ProjectInfo(client="", project="", structure="", designed_by="", checked_by="", logo_path="")`.
- `@dataclass Project(info: ProjectInfo, sections: dict[str, IGirder], deck: Deck, m_short=7.5, m_long=15.0, span_eff: float = 0.0, girder_spacing: float = 0.0)`; default sections `{"End": ..., "Mid": ...}`.
- `save(p: Project, path: Path) -> None`, `load(path: Path) -> Project` — JSON `{"schema": 1, "app": "Steel Composite Designer", ...}`; raises `ProjectFileError` (message names the file and problem) on bad JSON or `schema != 1`; ignores unknown keys; fills missing optional keys with defaults.

- [ ] Step 1: tests — round trip of the PP83 fixture equals original; unknown key ignored; missing `info` → defaults; `schema: 2` → `ProjectFileError` with "newer version" in message.
- [ ] Steps 2–5; commit `project model and .sbd save/load`.

### Task 7: Section sketch

**Files:** Create `scd/report/sketch.py`; Test `tests/report/test_sketch.py`.

**Interfaces — Produces:** `section_figure(g: IGirder, deck: Deck | None = None, hole: tuple|None = None, dims: bool = True) -> matplotlib.figure.Figure` — to-scale plates (light grey), slab (hatched), ineffective web hatched red, dimension labels "600 x 25" etc.; Agg backend only, no pyplot state.

- [ ] Step 1: test — figure for MID has one patch per plate + slab (5 patches) and texts containing "600 x 25", "2275 x 20", "750 x 25"; renders to PNG bytes without error.
- [ ] Steps 2–5; commit `cross-section sketch`.

### Task 8: PDF report

**Files:** Create `scd/report/pdf.py`; Test `tests/report/test_pdf.py`.

**Interfaces — Consumes:** `Project`, `SectionReport`, `section_figure`. **Produces:** `build_pdf(p: Project, reports: list[SectionReport], path: Path) -> None`.

Layout (A4 portrait, ReportLab platypus): cover page with placeholder title block (`ProjectInfo` fields; logo if path exists, else a grey "LOGO" box); contents; 1 Design Data (geometry, deck, materials incl. fy per element with thickness band); 2 Section Properties per section — sketch, original and revised tables in the Excel summary layout (rows: A, I, ybot, ytop girder, ytop deck, Zbot, Ztop girder, Ztop deck; columns Steel only / m=7.5 / m=15; units mm², mm⁴, mm, mm³); 3 Classification — one block per `CalcRecord`: clause, formula, substituted values, result vs limit, verdict in bold green OK / red NOT OK; header with project name, footer "Steel Composite Designer vX.Y.Z — page n of N".

- [ ] Step 1: test — PDF for PP83 fixture is created, has ≥ 4 pages, and its text (via `pypdf`, dev dependency) contains "IRC:24-2010 Table 2", "Semi-Compact", "97617" (revised A, formatted with thousands separator → assert on "97,618"); missing logo path does not raise.
- [ ] Steps 2–5; commit `PDF report: design data, section properties, classification`.

### Task 9: GUI

**Files:** Create `scd/gui/app.py`, `scd/gui/main_window.py`, `scd/gui/section_form.py`, `scd/gui/results_view.py`; Test `tests/gui/test_main_window.py` (pytest-qt).

**Interfaces — Consumes:** everything above. **Produces:** `main() -> int` entry point (console script `scd`).

Behaviour:
- Left tree: Project info · Sections (End, Mid; add/rename/delete) · Deck & materials · Results.
- Section form: table of plates (top flanges, web, bottom flanges; add/remove plate rows), grade combo (E250…E450), flange type combo (Welded default / Rolled); live sketch (`FigureCanvasQTAgg` + `section_figure`) refreshes on every valid edit; invalid fields turn red with the `validate()` message in the status bar and the sketch keeps the last valid state.
- Results view: tabs per section with the original/revised property tables and classification rows coloured by verdict; "Run" button (F5) calls `run_section_calcs` for each section.
- File menu: New, Open (.sbd), Save, Save As, Export PDF…, recent files (5). Title bar shows file name and `*` when unsaved; closing with unsaved changes asks.
- Units shown in column headers; engine values converted only here.

- [ ] Step 1: tests — window opens with default project; editing web thickness to `0` shows an error and does not raise; loading the PP83 fixture and pressing Run fills Mid results with revised A "97,618 mm²"; Export PDF writes a file to `tmp_path`.
- [ ] Steps 2–5; commit `PySide6 GUI for sections, results, files, PDF export`.

### Task 10: Windows packaging and PP83-PP84-A acceptance

**Files:** Create `packaging/scd.spec`, `packaging/build.ps1`, `tests/acceptance/test_pp83_84a.py`, `docs/known-differences.md` (the three items above).

**Interfaces — Produces:** `dist\SteelCompositeDesigner\SteelCompositeDesigner.exe` (one-folder, windowed, app icon placeholder), version from `scd.__version__` = `0.1.0`.

- [ ] Step 1: acceptance test — loads `tests/fixtures/pp83_84a.sbd`, runs both sections, compares every number in sheet 3A summary rows 724–731 (revised, both sections, three stages) at `rel=1e-6`.
- [ ] Step 2: `pytest -q` → all PASS in the cloud repo.
- [ ] Step 3: mirror the repo to `C:\Viraj\PROJECTS\Steel Composite Designer\SCD\`; on the device (Remote Control session) create a venv, `pip install -e .[dev]`, run `pytest -q`, then `packaging\build.ps1`.
- [ ] Step 4: smoke test on the device: launch the .exe, open `pp83_84a.sbd`, Run, Export PDF; the PDF opens and shows the revised Mid A = 97,618 mm².
- [ ] Step 5: commit `Windows build and PP83-PP84-A acceptance`; tag `v0.1.0`.
