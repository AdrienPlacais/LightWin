"""Define the configuration of the ``[design_space]`` table."""

import logging

logger = logging.getLogger(__name__)
from typing import Annotated, Any, Literal, Self

from pydantic import Discriminator, Tag, model_validator

from lightwin.config.base import Table, TomlFile
from lightwin.util.typing import CONSTRAINTS_T, DESIGN_SPACES_T, VARIABLES_T

_USER_DEFINED = ("UserDefined", "user_defined")


class _DesignSpaceBase(Table):
    """Entries common to all design spaces."""

    design_space_preset: DESIGN_SPACES_T = "SyncPhaseAmplitude"
    """What are the variables and constraints."""

    variable_names: tuple[VARIABLES_T, ...] | None = None
    """Variables, used only with the ``UserDefined`` preset."""

    constraint_names: tuple[CONSTRAINTS_T, ...] | None = None
    """Constraints, used only with the ``UserDefined`` preset."""

    @model_validator(mode="after")
    def _check_preset(self) -> Self:
        if self.design_space_preset in _USER_DEFINED:
            raise ValueError(
                "UserDefined design spaces are under implementation."
            )
        for name in ("variable_names", "constraint_names"):
            if getattr(self, name) is not None:
                logger.warning(
                    f"{name} was given but is ignored as "
                    "design_space_preset is not 'UserDefined'."
                )
        return self


class DesignSpaceCalculated(_DesignSpaceBase):
    """Limits calculated from the nominal settings."""

    from_file: Literal[False] = False
    """If variable limits/constraints should be taken from a file."""

    max_increase_sync_phase_in_percent: float = 40.0
    r"""Max relative increase of :math:`\phi_s` wrt nominal in %."""

    max_absolute_sync_phase_in_deg: float | None = None
    r"""Max absolute :math:`\phi_s` in :unit:`deg`."""

    min_absolute_sync_phase_in_deg: float | None = None
    r"""Min absolute :math:`\phi_s` in :unit:`deg`."""

    max_decrease_k_e_in_percent: float = 30.0
    """Max decrease of :math:`k_e` wrt nominal in %."""

    max_increase_k_e_in_percent: float = 30.0
    """Max increase of :math:`k_e` wrt nominal in %."""

    maximum_k_e_is_calculated_wrt_maximum_k_e_of_section: bool | None = None
    """If max :math:`k_e` is the same for all cavities of the section."""


class DesignSpaceFromFile(_DesignSpaceBase):
    """Limits and constraints read from ``CSV`` files."""

    from_file: Literal[True]
    """If variable limits/constraints should be taken from a file."""

    variables_filepath: TomlFile
    """Path to the ``CSV`` holding variables."""

    constraints_filepath: TomlFile | None = None
    """Path to the ``CSV`` holding constraints."""


def from_file_tag(data: Any) -> str:
    """Select the design space configuration from the ``from_file`` key."""
    from_file = (
        data.get("from_file", False)
        if isinstance(data, dict)
        else data.from_file
    )
    return "file" if from_file else "calculated"


DesignSpaceConfig = Annotated[
    Annotated[DesignSpaceCalculated, Tag("calculated")]
    | Annotated[DesignSpaceFromFile, Tag("file")],
    Discriminator(from_file_tag),
]
