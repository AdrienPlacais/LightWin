"""Gather the configurations of all |BC| in a single type."""

from typing import Annotated, Any

from pydantic import Discriminator, Tag

from lightwin.beam_calculation.base_config import canonical_tool
from lightwin.beam_calculation.envelope_1d.config import Envelope1DConfig
from lightwin.beam_calculation.envelope_3d.config import Envelope3DConfig
from lightwin.beam_calculation.tracewin.config import TraceWinConfig


def tool_tag(value: Any) -> Any:
    """Select the beam calculator configuration from the ``tool`` key."""
    if isinstance(value, dict):
        return canonical_tool(value.get("tool", "Envelope1D"))
    return value.tool


BeamCalculatorConfig = Annotated[
    Annotated[Envelope1DConfig, Tag("Envelope1D")]
    | Annotated[Envelope3DConfig, Tag("Envelope3D")]
    | Annotated[TraceWinConfig, Tag("TraceWin")],
    Discriminator(tool_tag),
]
