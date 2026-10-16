"""Gather in a single object all the parameters for LW to run."""

from typing import Any

from lightwin.beam_calculation.config import BeamCalculatorConfig
from lightwin.config.base import Table
from lightwin.core.beam_config import BeamConfig
from lightwin.core.files_config import FilesConfig
from lightwin.evaluator.config import EvaluatorsConfig
from lightwin.optimisation.design_space_config import DesignSpaceConfig
from lightwin.optimisation.wtf_config import WtfConfig
from lightwin.visualization.config import PlotsConfig


class SimplestConfig(Table):
    """Configuration of a run without optimisation."""

    files: FilesConfig
    """Input and output paths, logging."""
    beam: BeamConfig
    """Initial beam properties."""
    beam_calculator: BeamCalculatorConfig
    """First beam calculator, used for optimisation."""


class Config(SimplestConfig):
    """Full configuration."""

    beam_calculator_post: BeamCalculatorConfig | None = None
    """Second beam calculator, for a more thorough final calculation."""
    plots: PlotsConfig | None = None
    """Plots to produce."""
    evaluators: EvaluatorsConfig | None = None
    """Quality checks on the simulation outputs."""
    design_space: DesignSpaceConfig | None = None
    """Variables and constraints of the optimisation."""
    wtf: WtfConfig | None = None
    """What to fail and fit."""

    def to_legacy(self) -> dict[str, dict[str, Any]]:
        """Dump as the old ``ConfigKw``: one dictionary per table.

        Absent tables are not in the output, so ``"wtf" in config`` keeps
        working. To remove with the bridge.

        """
        return {
            name: table.to_legacy()
            for name in type(self).model_fields
            if (table := getattr(self, name)) is not None
        }
