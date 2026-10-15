"""Define the configuration entries common to all |BC|."""

import logging

logger = logging.getLogger(__name__)
from typing import Any

from pydantic import model_validator

from lightwin.config.base import Table
from lightwin.util.typing import EXPORT_PHASES_T, REFERENCE_PHASE_POLICY_T

_TOOLS = {
    "envelope1d": "Envelope1D",
    "envelope3d": "Envelope3D",
    "tracewin": "TraceWin",
}


def canonical_tool(value: Any) -> Any:
    """Map the accepted spellings of a tool to its canonical name."""
    if not isinstance(value, str):
        return value
    return _TOOLS.get(value.replace("_", "").lower(), value)


class BeamCalculatorBase(Table):
    """Entries common to all beam calculators."""

    export_phase: EXPORT_PHASES_T = "as_in_settings"
    """Type of phases exported in the final ``DAT`` file."""

    reference_phase_policy: REFERENCE_PHASE_POLICY_T = "phi_0_rel"
    """Controls cavities reference phase.

    With TraceWin solver, prefer sticking with ``'phi_0_rel'``.

    """

    flag_phi_abs: bool | None = None
    """DEPRECATED, prefer ``reference_phase_policy``."""

    @model_validator(mode="before")
    @classmethod
    def _apply_deprecated_flag_phi_abs(cls, data: Any) -> Any:
        """Raise a warning if ``flag_phi_abs`` is provided.

        Consider it even if it is deprecated.

        """
        if not isinstance(data, dict):
            return data
        flag_phi_abs = data.get("flag_phi_abs")
        if flag_phi_abs is None:
            return data
        new = "phi_0_abs" if flag_phi_abs else "phi_0_rel"
        logger.warning(
            "The `flag_phi_abs` option is deprecated. Overriding "
            f"`reference_phase_policy`: {data.get('reference_phase_policy')}"
            f" -> {new}"
        )
        return data | {"reference_phase_policy": new}
