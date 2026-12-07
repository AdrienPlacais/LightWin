"""Test creation of |BC| from their configuration objects."""

from pathlib import Path

import pytest

from lightwin.beam_calculation.factory import BeamCalculatorsFactory
from lightwin.constants import example_config
from tests.pytest_helpers.config import load_test_config, make_solver

_KEYS = {
    "files": "files",
    "beam": "beam",
    "beam_calculator": "generic_envelope1d",
}


@pytest.mark.envelope1d
def test_same_configuration_reuses_the_beam_calculator(tmp_path: Path) -> None:
    """Check the cache, and that ``force_new`` bypasses it."""
    config = load_test_config(
        example_config, _KEYS, tmp_path, beam_calculator={"flag_cython": False}
    )
    solver = make_solver(config)
    factory = BeamCalculatorsFactory(files=config.files, beam=config.beam)
    assert factory.run(config.beam_calculator) is solver
    assert factory.run(config.beam_calculator, force_new=True) is not solver
