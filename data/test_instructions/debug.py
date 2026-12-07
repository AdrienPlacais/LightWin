#!/usr/bin/env python3
"""Define a generic compensation workflow."""

from pathlib import Path

from lightwin.beam_calculation.beam_calculator import BeamCalculator
from lightwin.beam_calculation.simulation_output.simulation_output import (
    SimulationOutput,
)
from lightwin.config import config_manager
from lightwin.config.full_config import Config
from lightwin.core.accelerator.accelerator import Accelerator
from lightwin.ui.workflow_setup import set_up


def _set_up(config: Config) -> tuple[BeamCalculator, Accelerator]:
    """Set up everything."""
    beam_calculators, accelerators, _, _ = set_up(config)
    return beam_calculators[0], accelerators[0][0]


def main(config: Config) -> tuple[SimulationOutput, Accelerator]:
    """Set up the various faults and fix it."""
    beam_calculator, accelerator = _set_up(config)
    simulation_output = beam_calculator.compute(accelerator)
    return simulation_output, accelerator


if __name__ == "__main__":
    toml_filepath = Path("test_instructions.toml")
    toml_keys = {
        "files": "files",
        "beam_calculator": "generic_envelope1d",
        "beam": "beam",
    }
    override = {"files": {"dat_file": "superpose_map.dat"}}
    config = config_manager.process_config(
        toml_filepath, toml_keys, override=override
    )
    config = config_manager.load_config(
        toml_filepath, toml_keys, override=override
    )
    simulation_output, accelerator = main(config)
    x = simulation_output.transfer_matrix.individual
    y = simulation_output.transfer_matrix.cumulated
