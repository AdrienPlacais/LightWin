"""Build configuration objects shared by the different tests."""

from pathlib import Path
from typing import Any

from lightwin.beam_calculation.beam_calculator import BeamCalculator
from lightwin.config.config_manager import load_config
from lightwin.config.full_config import Config
from lightwin.core.accelerator.accelerator import Accelerator
from lightwin.failures.fault_scenario import (
    FaultScenario,
    fault_scenario_factory,
)
from lightwin.ui.workflow_setup import set_up_accelerators, set_up_solvers


def load_test_config(
    path: Path,
    keys: dict[str, str],
    out_folder: Path,
    warn_mismatch: bool = True,
    **override: dict[str, Any],
) -> Config:
    """Load a configuration, with output to ``out_folder``.

    ``override`` maps table names to entries to override. The ``files`` entry
    will be merged with ``project_folder`` instead of replaced.

    """
    files = {"project_folder": out_folder} | override.pop("files", {})
    return load_config(
        path,
        keys,
        warn_mismatch=warn_mismatch,
        override={"files": files, **override},
    )


def make_solver(config: Config) -> BeamCalculator:
    """Create the first beam calculator, with a fresh factory."""
    return set_up_solvers(
        config.files,
        config.beam,
        config.beam_calculator,
        config.beam_calculator_post,
        reset_factory=True,
    )[0]


def make_accelerators(
    config: Config, solver: BeamCalculator, compute_reference: bool = False
) -> list[Accelerator]:
    """Create reference and broken accelerators, compute the reference."""
    accelerators, _ = set_up_accelerators(config, (solver,))
    adapted = [sublist[0] for sublist in accelerators.values()]
    if compute_reference:
        solver.compute(adapted[0])
    return adapted


def make_fault_scenario(
    config: Config, accelerators: list[Accelerator], solver: BeamCalculator
) -> FaultScenario:
    """Create the first fault scenario of the configuration."""
    assert config.wtf is not None
    assert config.design_space is not None
    return fault_scenario_factory(
        accelerators,
        solver,
        config.wtf.to_legacy(),
        config.design_space.to_legacy(),
    )[0]
