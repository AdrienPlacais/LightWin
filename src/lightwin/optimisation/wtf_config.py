"""Define the configuration of the ``[wtf]`` table (what to fit)."""

import logging

logger = logging.getLogger(__name__)
from typing import Annotated, Any, Literal

from pydantic import Discriminator, Tag, model_validator

from lightwin.config.base import Table
from lightwin.failures.helper import TIE_POLITICS_T
from lightwin.failures.strategy import AUTOMATIC_STUDY_T
from lightwin.optimisation.algorithms.factory import ALGORITHMS_T
from lightwin.optimisation.objective.factory import OBJECTIVE_PRESETS_T
from lightwin.util.typing import ID_NATURE_T

type Identifier = int | str
type Failed = list[Identifier] | list[list[Identifier]]
type FailedNested = list[list[list[Identifier]]]

_OFFSETTABLE = ("cavity", "element", "lattice", "section")


def _shift(nested: Any, offset: int) -> Any:
    """Subtract ``offset`` from the integers of a nested list."""
    if isinstance(nested, int):
        return nested - offset
    if isinstance(nested, list):
        return [_shift(x, offset) for x in nested]
    return nested


class _WtfCommon(Table):
    """Entries common to all strategies."""

    id_nature: ID_NATURE_T = "element"
    """Nature of the identifiers in ``failed``."""
    index_offset: Literal[0, 1] = 0
    """Index of the first cavity: 0 (Python-style) or 1.

    Applied during validation: the stored ``failed`` and
    ``compensating_manual`` are 0-based, and this entry is reset to ``0``.

    """
    automatic_study: AUTOMATIC_STUDY_T | None = None
    """Generate the list of failed cavities for systematic studies."""
    objective_preset: OBJECTIVE_PRESETS_T = "EnergyMismatch"
    """Objectives for the optimisation algorithm."""
    optimisation_algorithm: ALGORITHMS_T = "downhill_simplex"
    """Name of the optimisation algorithm."""
    optimisation_algorithm_kwargs: dict[str, Any] | None = None
    """Keyword arguments passed to the optimisation algorithm."""
    history_kwargs: dict[str, Any] | None = None
    """Keyword arguments for :class:`.OptimizationHistory`."""

    @model_validator(mode="before")
    @classmethod
    def _apply_index_offset(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        offset = data.get("index_offset", 0)
        if offset == 0:
            return data

        id_nature = data.get("id_nature", "element")
        if id_nature not in _OFFSETTABLE:
            logger.warning(
                f"The configuration key {offset = } was disregarded because "
                f"it makes no sense with {id_nature = }. Index offsetting is "
                f"implemented for {_OFFSETTABLE}."
            )
            return data

        shifted = {
            key: _shift(data[key], offset)
            for key in ("failed", "compensating_manual")
            if data.get(key) is not None
        }
        return data | shifted | {"index_offset": 0}


class _NonManual(_WtfCommon):
    """Entries of the strategies that select the compensating cavities."""

    failed: Failed
    """Failed cavities. A 1D list is allowed for automatic studies."""
    tie_politics: TIE_POLITICS_T | None = None
    """Policy for equidistant elements; ``None``: the strategy decides."""
    shift: int | None = None
    """Shift of the window of compensating cavities.

    Distance increase for downstream elements (``shift < 0``) or upstream
    elements (``shift > 0``).

    """


class KOutOfN(_NonManual):
    """Configuration of the ``"k out of n"`` strategy."""

    strategy: Literal["k out of n"] = "k out of n"
    """How compensating cavities are selected."""
    k: int
    """Number of compensating cavities per failed cavity."""


class LNeighboringLattices(_NonManual):
    """Configuration of the ``"l neighboring lattices"`` strategy."""

    strategy: Literal["l neighboring lattices"]
    """How compensating cavities are selected."""
    l: int
    """Number of compensating lattices per failed cavity."""
    min_number_of_cavities_in_lattice: int | None = None
    """Minimum number of compensating cavities in a lattice.

    A lattice below this number is used anyway, but we also take another one.

    """


class CorrectorAtExit(_NonManual):
    """Configuration of the ``"corrector at exit"`` strategy."""

    strategy: Literal["corrector at exit"]
    """How compensating cavities are selected."""
    n_compensating: int
    """Number of compensating cavities around every failure."""
    n_correctors: int
    """Number of compensating cavities at the exit of the linac."""


class _Global(_WtfCommon):
    """Entries of the strategies that use (almost) all the cavities."""

    failed: Failed
    """Failed cavities. A 1D list is allowed for automatic studies."""


class Global(_Global):
    """Configuration of the ``"global"`` strategy."""

    strategy: Literal["global"]
    """How compensating cavities are selected."""


class GlobalDownstream(_Global):
    """Configuration of the ``"global downstream"`` strategy."""

    strategy: Literal["global downstream"]
    """How compensating cavities are selected."""


class Manual(_WtfCommon):
    """Configuration of the ``"manual"`` strategy."""

    strategy: Literal["manual"]
    """How compensating cavities are selected."""
    failed: FailedNested
    """Failed cavities, as a 3D list."""
    compensating_manual: FailedNested
    """Compensating cavities, as a 3D list.

    The two first lengths must match the ones of ``failed``.

    """


def strategy_tag(data: Any) -> Any:
    """Select the ``wtf`` configuration from the ``strategy`` key."""
    if isinstance(data, dict):
        return data.get("strategy", "k out of n")
    return data.strategy


WtfConfig = Annotated[
    Annotated[KOutOfN, Tag("k out of n")]
    | Annotated[LNeighboringLattices, Tag("l neighboring lattices")]
    | Annotated[CorrectorAtExit, Tag("corrector at exit")]
    | Annotated[Global, Tag("global")]
    | Annotated[GlobalDownstream, Tag("global downstream")]
    | Annotated[Manual, Tag("manual")],
    Discriminator(strategy_tag),
]
