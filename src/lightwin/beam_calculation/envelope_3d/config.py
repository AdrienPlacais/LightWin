"""Define the configuration of :class:`.Envelope3D`."""

from typing import Annotated, Literal

from pydantic import BeforeValidator

from lightwin.beam_calculation.base_config import (
    BeamCalculatorBase,
    canonical_tool,
)
from lightwin.beam_calculation.envelope_3d.util import ENVELOPE3D_METHODS_T


class Envelope3DConfig(BeamCalculatorBase):
    """Configuration of :class:`.Envelope3D`."""

    tool: Annotated[Literal["Envelope3D"], BeforeValidator(canonical_tool)] = (
        "Envelope3D"
    )
    """Name of the tool."""

    flag_cython: Literal[False] = False
    """Not implemented yet."""

    method: ENVELOPE3D_METHODS_T = "RK4"
    """Integration method."""

    n_steps_per_cell: int = 40
    """Number of integrating steps per cavity cell.

    Recommended: 40.

    """
