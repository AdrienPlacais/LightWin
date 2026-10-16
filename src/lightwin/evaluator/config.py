"""Define the configuration of the ``[evaluators]`` table."""

from typing import Any

from lightwin.config.base import Table


class EvaluatorsConfig(Table):
    """Configuration of the ``[evaluators]`` table."""

    beam_calc_post: list[str] | None = None
    """The names of the evaluators."""
    simulation_output: list[dict[str, Any]] | None = None
    """Keyword arguments for the :class:`.SimulationOutputEvaluator`."""
