"""Define the configuration of :class:`.Envelope1D`."""

from typing import Annotated, Literal

from pydantic import BeforeValidator

from lightwin.beam_calculation.base_config import (
    BeamCalculatorBase,
    canonical_tool,
)
from lightwin.beam_calculation.envelope_1d.util import ENVELOPE1D_METHODS_T


class Envelope1DConfig(BeamCalculatorBase):
    """Configuration of :class:`.Envelope1D`."""

    tool: Annotated[Literal["Envelope1D"], BeforeValidator(canonical_tool)] = (
        "Envelope1D"
    )
    """Name of the tool."""

    flag_cython: bool = False
    """If we should use the Cython implementation (faster)."""

    method: ENVELOPE1D_METHODS_T = "RK4"
    """Integration method."""

    n_steps_per_cell: int = 40
    """Number of integrating steps per cavity cell.

    Recommended values are 40 for RK4 and 20 for leapfrog.

    """
