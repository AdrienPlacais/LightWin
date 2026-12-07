"""Define several helper functions.

.. todo::
    Should they be in a module somewhere?

"""

from collections.abc import Collection

from lightwin.beam_calculation.beam_calculator import BeamCalculator
from lightwin.beam_calculation.simulation_output.simulation_output import (
    SimulationOutput,
)
from lightwin.config.full_config import Config
from lightwin.core.accelerator.accelerator import Accelerator
from lightwin.ui.workflow_setup import set_up_accelerators


def compute_beam(
    beam_calculator: BeamCalculator, config: Config
) -> tuple[dict[int, list[Accelerator]], SimulationOutput]:
    """Create the |A| and compute beam in it.

    Parameters
    ----------
    beam_calculator :
        Solver to use.
    config :
        Full validated configuration.

    Returns
    -------
        An accelerator with its |SO|.

    """
    accelerator, _ = set_up_accelerators(config, (beam_calculator,))
    simulation_output = beam_calculator.compute(accelerator[0][0])
    return accelerator, simulation_output


def compute_beams(
    beam_calculators: Collection[BeamCalculator], config: Config
) -> tuple[dict[int, list[Accelerator]], list[SimulationOutput]]:
    """Propagate beam with all |BC|."""
    accelerators, _ = set_up_accelerators(config, tuple(beam_calculators))
    simulation_outputs = [
        bc.compute(accel)
        for bc, accel in zip(beam_calculators, accelerators[0], strict=True)
    ]
    return accelerators, simulation_outputs
