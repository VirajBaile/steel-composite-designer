"""Section Properties and SLS are locked (Viraj, 2026-12-21: "yeah lets lock it"; slender web to IRC:22-2015
cl. 603.1.3(4), Fig. 4b, Amendment No. 1, July 2017, web at yield). Every section property of the default project
(gross, effective, composite) and every SLS result, limit and verdict are pinned. A change needs Viraj's approval
and a new module version."""
import json
from pathlib import Path

import pytest

from scd.app.session import Session
from scd.core.module import ModuleStatus
from scd.modules.checks import LOCKED_SLS, MODULES
from scd.modules.checks.runner import run_checks
from scd.modules.section_properties import MODULE as SP
from scd.project.model import Project

PIN = Path(__file__).with_name("locked_sp_sls.json")
KEYS = ("A", "I", "ybot", "ytop", "Ztop", "Zbot", "Ze", "Zp", "beta", "Md", "Ztop_deck")


def section_values() -> dict:
    out = {}
    for n, m in Session().state()["moduli"].items():
        out[f"{n}|hole"] = m["hole"][1] if m["hole"] else 0.0
        for st in ("gross", "effective", "long", "short"):
            for k in KEYS:
                v = m[st].get(k)
                if v is not None:
                    out[f"{n}|{st}|{k}"] = v
    return out


def sls_values() -> dict:
    res = run_checks(Project.default()).results
    return {f"{mk}|{loc}|{r.key}": {"result": r.result, "limit": r.limit, "verdict": r.verdict.value}
            for mk in LOCKED_SLS for loc, recs in res[mk].items() for r in recs}


def _pinned():
    return json.loads(PIN.read_text())


def test_modules_are_final():
    st = {m.key: m for m in MODULES}
    assert SP.status is ModuleStatus.FINAL and SP.version == "1.0.0"
    for k in LOCKED_SLS:
        assert st[k].status is ModuleStatus.FINAL and st[k].version == "1.0.0"


def test_defaults_are_amendment1_at_yield():
    p = Project.default()
    assert p.design.web_method == "amd1" and p.design.web_stress == "yield" and p.checks.sls_web == 0


def test_section_properties_unchanged():
    now, pin = section_values(), _pinned()["section_properties"]
    assert sorted(now) == sorted(pin)
    for k, v in pin.items():
        assert now[k] == pytest.approx(v, rel=1e-9, abs=1e-9), k


def test_sls_unchanged():
    now, pin = sls_values(), _pinned()["sls"]
    assert sorted(now) == sorted(pin)
    for k, p in pin.items():
        r = now[k]
        assert (r["result"] is None) == (p["result"] is None), k
        if p["result"] is not None:
            assert r["result"] == pytest.approx(p["result"], rel=1e-9, abs=1e-9), k
        assert (r["limit"] is None) == (p["limit"] is None), k
        if p["limit"] is not None:
            assert r["limit"] == pytest.approx(p["limit"], rel=1e-9, abs=1e-9), k
        assert r["verdict"] == p["verdict"], k
