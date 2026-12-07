#!/usr/bin/env python3
"""Define an utility function to compare two |BC|.

.. todo::
    Allow for undetermined number of BeamCalculator in the config, and update
    here.

"""

import logging

from lightwin.ui.workflow_setup import set_up_solvers

logger = logging.getLogger(__name__)
from collections.abc import Collection
from pathlib import Path

import lightwin.config.config_manager as con
from lightwin.beam_calculation.simulation_output.simulation_output import (
    SimulationOutput,
)
from lightwin.core.elements.element import Element
from lightwin.scripts.scripts_shorthands import compute_beams
from lightwin.util.typing import GETTABLE_SIMULATION_OUTPUT_T
from lightwin.visualization import plot


def output_comparison(
    sim_1: SimulationOutput,
    sim_2: SimulationOutput,
    element: Element | str,
    qty: GETTABLE_SIMULATION_OUTPUT_T,
    single_value: bool,
    **kwargs,
) -> str:
    """Compare two simulation outputs.

    Parameters
    ----------
    sim_1, sim_2 :
        Objects to compate.
    element :
        Element at which look for ``qty``.
    qty :
        Quantity that will be compared.
    single_value :
        True if a single value is expected, False if it is an array.
    kwargs :
        Additional keyword aguments passed to :meth:`.SimulationOutput.get`.

    Returns
    -------
        Holds requested information.

    """
    kwargs = {"to_deg": True, "elt": element}

    if single_value:
        msg = f"""
        Comparing {qty} in {element}.
        1: {sim_1.get(qty, **kwargs)}
        2: {sim_2.get(qty, **kwargs)}
        """
        return msg

    msg = f"""
    Comparing {qty} in {element}.
    0: {sim_1.get(qty, **kwargs)[0]} to {sim_1.get(qty, **kwargs)[-1]}
    1: {sim_2.get(qty, **kwargs)[0]} to {sim_2.get(qty, **kwargs)[-1]}
    """
    return msg


def compare_beam_calculators(
    toml_filepath: Path,
    toml_keys: dict[str, str],
    tests: Collection[dict[str, str | bool | Element]],
) -> None:
    """Compute beam with two beam calculators and compare them.

    Parameters
    ----------
    toml_filepath :
        Path to the configuration file.
    toml_keys :
        Keys in the configuration file.
    tests :
        kwargs for the :func:`output_comparison`.

    """
    configuration = con.load_config(toml_filepath, toml_keys)
    beam_calculators = set_up_solvers(
        configuration.files,
        configuration.beam,
        configuration.beam_calculator,
        configuration.beam_calculator_post,
    )

    accelerators, simulation_outputs = compute_beams(
        beam_calculators, configuration
    )

    kwargs = {"save_fig": True, "clean_fig": True}
    _ = plot.factory(accelerators, configuration.plots.to_legacy(), **kwargs)

    for test in tests:
        msg = output_comparison(
            simulation_outputs[0], simulation_outputs[1], **test
        )
        logger.info(msg)


if __name__ == "__main__":
    this_file_path = Path(__file__)
    toml_filepath = this_file_path.parents[1] / "data/example/lightwin.toml"
    toml_keys = {
        "files": "files",
        "plots": "plots_minimal",
        "beam_calculator": "generic_envelope1d",
        "beam_calculator_post": "generic_tracewin",
        "beam": "beam",
    }
    tests = (
        {"element": "FM4", "qty": "phi_abs", "single_value": False},
        {"element": "FM4", "qty": "w_kin", "single_value": False},
        {"element": "FM4", "qty": "phi_s", "single_value": True},
    )
    compare_beam_calculators(toml_filepath, toml_keys, tests)
