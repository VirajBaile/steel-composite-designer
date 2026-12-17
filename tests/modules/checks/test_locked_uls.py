"""ULS flexure and shear are locked (Viraj, 2026-12-16): every result, capacity and verdict of the
default project is pinned. A change here needs Viraj's approval and a new module version."""
import json
from pathlib import Path

import pytest

from scd.core.module import ModuleStatus
from scd.modules.checks import LOCKED, MODULES
from scd.modules.checks.runner import run_checks
from scd.project.model import Project

PINNED = json.loads((Path(__file__).with_name("locked_uls.json")).read_text())


def _now():
    res = run_checks(Project.default()).results
    return {f"{m}|{loc}|{r.key}": r for m in LOCKED for loc, recs in res[m].items() for r in recs}


def test_locked_modules_are_final():
    st = {m.key: m for m in MODULES}
    for k in LOCKED:
        assert st[k].status is ModuleStatus.FINAL
    assert st["uls_flexure"].version == "1.3.0" and st["uls_shear"].version == "1.0.0"   # 1.1.0 LTB load at centroid, 1.2.0 IRC:24 yg sign, 1.3.0 bare-bay LLT (Viraj 2026-12-17)


def test_same_records():
    assert sorted(_now()) == sorted(PINNED)


@pytest.mark.parametrize("key", sorted(PINNED))
def test_result_unchanged(key):
    r, p = _now()[key], PINNED[key]
    assert r.result == pytest.approx(p["result"], rel=1e-9, abs=1e-9)
    assert (r.limit is None) == (p["limit"] is None)
    if p["limit"] is not None:
        assert r.limit == pytest.approx(p["limit"], rel=1e-9)
    assert r.verdict.value == p["verdict"]


def test_cross_girder_has_its_own_c1_c2_c3():
    """Device QA v0.18.0: picking a K = 0.5 case for the main girder must not change the end cross girder."""
    p = Project.default()
    base = {r.key: r.result for r in run_checks(p).results["cross_girder"][next(iter(run_checks(p).results["cross_girder"]))]}
    p.checks.c1, p.checks.c2, p.checks.c3, p.checks.K_LT = 0.712, 0.652, 1.070, 0.5
    res = run_checks(p).results["cross_girder"]
    now = {r.key: r.result for r in res[next(iter(res))]}
    assert now == base
