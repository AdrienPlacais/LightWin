"""Test the expansion of the ``wtf`` table for automatic studies."""

from types import SimpleNamespace

import pytest

from lightwin.failures.strategy import determine_cavities
from lightwin.optimisation.wtf_config import KOutOfN

pytestmark = pytest.mark.smoke


def _cavity(name: str) -> SimpleNamespace:
    """Make a stand-in for a retunable cavity."""
    return SimpleNamespace(name=name, can_be_retuned=True)


@pytest.fixture
def elts() -> SimpleNamespace:
    """Make a stand-in linac with two cryomodules."""
    lattices = [
        [_cavity("FM1"), _cavity("FM2")],
        [_cavity("FM3"), _cavity("FM4")],
    ]
    return SimpleNamespace(
        take=lambda failed, id_nature: lattices, by_lattice=lattices
    )


def _wtf(**kwargs) -> KOutOfN:
    """Give a validated ``wtf`` table."""
    return KOutOfN.model_validate(
        {"id_nature": "lattice", "failed": [1], "k": 2} | kwargs
    )


def test_no_automatic_study_changes_nothing(elts: SimpleNamespace) -> None:
    """Check that the table is returned as is."""
    wtf = _wtf(failed=[[1], [2]])
    n_scenarios, updated = determine_cavities(elts, wtf)
    assert n_scenarios == 2
    assert updated == wtf


def test_single_cavity_failures(elts: SimpleNamespace) -> None:
    """Check that each cavity becomes its own scenario, by name."""
    wtf = _wtf(automatic_study="single cavity failures")
    n_scenarios, updated = determine_cavities(elts, wtf)
    assert n_scenarios == 4
    assert updated.failed == [["FM1"], ["FM2"], ["FM3"], ["FM4"]]
    assert updated.id_nature == "name"


def test_cryomodule_failures(elts: SimpleNamespace) -> None:
    """Check that each cryomodule becomes its own scenario."""
    wtf = _wtf(automatic_study="cryomodule failures")
    n_scenarios, updated = determine_cavities(elts, wtf)
    assert n_scenarios == 2
    assert updated.failed == [["FM1", "FM2"], ["FM3", "FM4"]]


def test_original_table_is_not_modified(elts: SimpleNamespace) -> None:
    """Check that the automatic study returns a copy of ``wtf``."""
    wtf = _wtf(automatic_study="single cavity failures")
    determine_cavities(elts, wtf)
    assert wtf.failed == [1]
