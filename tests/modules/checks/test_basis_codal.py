"""Viraj 2026-12-16: the basis of every ULS flexure and shear check cites one or more codal provisions."""
import re

import pytest

from scd.modules.checks.runner import run_checks
from scd.project.model import Project

CODE = re.compile(r"\b(IRC:\s?(?:SP:)?\d+|IS \d+|EN \d{4})")
CLAUSE = re.compile(r"\b(cl\.|clause|Annex|Table|Fig\.|Note)", re.I)


@pytest.mark.parametrize("module", ["uls_flexure", "uls_shear"])
def test_every_basis_cites_a_code_clause(module):
    res = run_checks(Project.default()).results[module]
    for loc, recs in res.items():
        for r in recs:
            assert r.basis, (module, loc, r.key)
            assert CODE.search(r.basis) and CLAUSE.search(r.basis), (module, loc, r.key, r.basis)
