"""Define objects to store initial state/trajectory of a particle.

- :class:`ParticleInitialState` is just here to save the position and
  energy of a particle at the entrance of the linac. Saved as an |LOE|
  attribute.

- :class:`ParticleFullTrajectory` saves the energy, phase, position of a
  particle along the linac. As a single :class:`ParticleInitialState` can
  lead to several :class:`ParticleFullTrajectory` (according to size of the
  mesh, the solver, etc), :class:`.ParticleFullTrajectory` are stored in |SO|.

"""

from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray

import lightwin.physics.converters as convert
from lightwin.core.beam_config import BeamConfig
from lightwin.tracewin_utils.interface import particle_initial_state_to_command
from lightwin.util.helper import (
    range_vals_object,
    recursive_getter,
    recursive_items,
)
from lightwin.util.typing import BEAM_KEYS, GETTABLE_PARTICLE_T


@dataclass
class ParticleInitialState:
    """Hold the initial energy/phase of a particle, and if it is synchronous.

    It is used for |LOE| attribute.

    """

    w_kin: float
    phi_abs: float
    z_in: float
    synchronous: bool

    @property
    def tracewin_command(self) -> list[str]:
        """Create the energy and phase arguments for TraceWin command."""
        args = (self.w_kin,)
        _tracewin_command = particle_initial_state_to_command(*args)
        return _tracewin_command


@dataclass
class ParticleFullTrajectory:
    r"""Hold the full energy, phase, etc of a particle.

    It is stored in a |SO|.

    Phase is defined as:

    .. math::
        \phi = \omega_{0,\,\mathrm{bunch}} t

    while in :class:`.Field` it is:

    .. math::
        \phi = \omega_{0,\,\mathrm{rf}} t

    """

    w_kin: NDArray | list
    phi_abs: NDArray | list
    synchronous: bool
    beam: BeamConfig

    def __post_init__(self) -> None:
        """Ensure that LightWin has everything it needs, with proper format."""
        if isinstance(self.phi_abs, list):
            self.phi_abs = np.array(self.phi_abs)

        if isinstance(self.w_kin, list):
            self.w_kin = np.array(self.w_kin)

        self.gamma = convert.energy(self.w_kin, "kin to gamma", **self.beam)
        self.beta: NDArray

    def __str__(self) -> str:
        """Show amplitude of phase and energy."""
        out = "\tParticleFullTrajectory:\n"
        out += "\t\t" + range_vals_object(self, "w_kin")
        out += "\t\t" + range_vals_object(self, "phi_abs")
        return out

    @property
    def tracewin_command(self) -> list[str]:
        """Raise an error, this method should be called from InitialPart."""
        raise OSError("This method should not be used from here.")

    def compute_reduced_velocity(self) -> None:
        r"""Compute and store :math:`\beta`."""
        self.beta = convert.energy(self.gamma, "gamma to beta", **self.beam)

    def has(self, key: str) -> bool:
        """Tell if the required attribute is in this class or its subfields."""
        return key in BEAM_KEYS or key in recursive_items(vars(self))

    def get(
        self,
        *keys: GETTABLE_PARTICLE_T,
        to_numpy: bool = True,
        none_to_nan: bool = False,
        to_deg: bool = False,
        **kwargs: Any,
    ) -> Any:
        """Get attributes from this class or its nested attributes.

        Parameters
        ----------
        *keys :
            Names of the desired attributes.
        to_numpy :
            Convert list outputs to NumPy arrays.
        none_to_nan :
            Convert ``None`` values to ``np.nan``.
        to_deg :
            Convert phase attributes (containing "phi") to degrees.
        **kwargs :
            Passed to recursive_getter.

        Returns
        -------
        Any
            A single value if one key is given, or a tuple of values.

        """
        results = []

        for key in keys:
            if key in BEAM_KEYS:
                value = getattr(self.beam, key)
            elif self.has(key):
                value = recursive_getter(key, vars(self), **kwargs)
            else:
                value = None

            if value is None and none_to_nan:
                value = np.nan

            if to_deg and value is not None and "phi" in key:
                value = np.rad2deg(value)

            if to_numpy and isinstance(value, list):
                value = np.array(value)
            elif not to_numpy and isinstance(value, np.ndarray):
                value = value.tolist()

            results.append(value)

        return results[0] if len(results) == 1 else tuple(results)
