"""Define the configuration of the ``[beam]`` table."""

import logging

logger = logging.getLogger(__name__)
from typing import Annotated, Any, Self

import numpy as np
from numpy.typing import NDArray
from pydantic import (
    BeforeValidator,
    ConfigDict,
    Field,
    computed_field,
    model_validator,
)

from lightwin.config.base import Table
from lightwin.constants import c


def _as_sigma(value: Any) -> NDArray[np.float64]:
    """Convert the list of lists given by the user to a ``(6, 6)`` array."""
    sigma = np.asarray(value, dtype=float)
    if sigma.shape != (6, 6):
        raise ValueError(f"Expected shape (6, 6), got {sigma.shape}.")
    return sigma


Sigma = Annotated[NDArray[np.float64], BeforeValidator(_as_sigma)]


class BeamConfig(Table):
    """Configuration of the ``[beam]`` table.

    The first six fields are set by the user. The properties that follow are
    calculated from them.

    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    e_mev: float
    """Energy of particle at entrance in :unit:`MeV`."""

    e_rest_mev: float = Field(gt=0)
    """Rest energy of particle in :unit:`MeV`."""

    f_bunch_mhz: float
    """Beam bunch frequency in :unit:`MHz`."""

    q_adim: float
    """Adimensioned charge of particle."""

    sigma: Sigma = Field(default_factory=lambda: np.zeros((6, 6)))
    r"""Input :math:`\sigma` beam matrix in :unit:`m`; :unit:`rad`.

    Must be a list of lists of floats that can be transformed to a 6*6 matrix.

    """

    i_milli_a: float = 0.0
    """Beam current in :unit:`mA`, not used by any solver.

    Envelope solvers do not model space-charge, and the current in TraceWin
    solver is controlled by the ``current1`` key.

    """

    @model_validator(mode="after")
    def _warn_if_current(self) -> Self:
        if self.i_milli_a > 1e-10:
            logger.warning(
                f"You asked a non-null beam current {self.i_milli_a = }mA. "
                "You should ensure that the desired BeamCalculator supports "
                "space-charge."
            )
        return self

    def keys(self) -> list[str]:
        """Give the names of the entries, for ``**beam``.

        Temporary mapping view for the code that is not ported yet.

        """
        cls = type(self)
        return [*cls.model_fields, *cls.model_computed_fields]

    def __getitem__(self, key: str) -> Any:
        """Give an entry by name. Temporary, see :meth:`keys`."""
        cls = type(self)
        if (
            key not in cls.model_fields
            and key not in cls.model_computed_fields
        ):
            raise KeyError(key)
        return getattr(self, key)

    @computed_field
    @property
    def inv_e_rest_mev(self) -> float:
        """Inverse of rest mass in :unit:`MeV`."""
        return 1.0 / self.e_rest_mev

    @computed_field
    @property
    def gamma_init(self) -> float:
        r"""Initial Lorentz :math:`\gamma` factor."""
        return 1.0 + self.e_mev / self.e_rest_mev

    @computed_field
    @property
    def omega_0_bunch(self) -> float:
        """Bunch pulsation in :unit:`rad/s`."""
        return 2e6 * np.pi * self.f_bunch_mhz

    @computed_field
    @property
    def lambda_bunch(self) -> float:
        """Bunch wavelength in :unit:`m`."""
        return c / self.f_bunch_mhz

    @computed_field
    @property
    def q_over_m(self) -> float:
        """Adimensioned charge over rest mass in :unit:`MeV`."""
        return self.q_adim * self.inv_e_rest_mev

    @computed_field
    @property
    def m_over_q(self) -> float:
        """Rest mass in :unit:`MeV` over adimensioned charge."""
        return self.e_rest_mev / self.q_adim
