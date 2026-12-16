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
        assert st[k].status is ModuleStatus.FINAL and st[k].version == "1.0.0"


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
