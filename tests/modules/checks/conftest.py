import pytest

from scd.modules.checks.context import build_ctx
from scd.modules.checks.inputs import CheckInputs
from tests.fixtures.pp83_84a_forces import project


@pytest.fixture
def proj():
    return project()


def ctx_for(p, name, inp=None):
    loc = next(l for l in p.forces.locations if l.name == name)
    return build_ctx(loc, p.forces, p.sections[loc.section], p.deck, p.design, inp or CheckInputs())


@pytest.fixture
def end(proj):
    return ctx_for(proj, "End span")


@pytest.fixture
def mid(proj):
    return ctx_for(proj, "Mid span")
