"""Check the beam entries can be read from the results, as before."""

from pathlib import Path

import pytest

from lightwin.constants import example_config
from lightwin.util.typing import BEAM_KEYS
from tests.pytest_helpers.config import (
    load_test_config,
    make_accelerators,
    make_solver,
)

pytestmark = [pytest.mark.smoke, pytest.mark.envelope1d]

_KEYS = {
    "files": "files",
    "beam": "beam",
    "beam_calculator": "generic_envelope1d",
}


@pytest.mark.parametrize("key", BEAM_KEYS)
def test_simulation_output_gives_the_beam_entries(
    tmp_path: Path, key: str
) -> None:
    """Check that ``SimulationOutput.get`` finds every beam entry."""
    config = load_test_config(
        example_config, _KEYS, tmp_path, beam_calculator={"flag_cython": False}
    )
    solver = make_solver(config)
    accelerator = make_accelerators(config, solver, compute_reference=True)[0]
    simulation_output = accelerator.simulation_outputs[solver.id]
    assert simulation_output.get(key) is not None
