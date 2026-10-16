"""Define the configuration of the ``[plots]`` table."""

from typing import Any

from lightwin.config.base import Table


class PlotsConfig(Table):
    """Configuration of the ``[plots]`` table."""

    add_objectives: bool = False
    """Add objectives position to plots?"""
    acceptance: bool = False
    """Plot acceptances?"""
    cav: bool = False
    """Plot cavity parameters?"""
    emittance: bool = False
    """Plot evolution of emittance?"""
    energy: bool = False
    """Plot evolution of kinetic energy?"""
    envelopes: bool = False
    """Plot envelopes?"""
    mismatch_factor: bool = False
    """Plot mismatch factor?"""
    phase: bool = False
    """Plot evolution of absolute phase?"""
    transfer_matrices: bool = False
    """Plot transfer matrix components?"""
    twiss: bool = False
    """Plot Twiss parameters?"""
    kwargs: dict[str, Any] | None = None
    """Keyword arguments passed to |axplot|."""
