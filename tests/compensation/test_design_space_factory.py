"""Test the creation of the design space factory from its configuration."""

from pathlib import Path

import pytest

from lightwin.optimisation.design_space.factory import (
    RelPhaseAmplitude,
    get_design_space_factory,
)
from lightwin.optimisation.design_space_config import (
    DesignSpaceCalculated,
    DesignSpaceFromFile,
)

pytestmark = pytest.mark.smoke


def test_preset_selects_the_factory() -> None:
    """Check that the preset gives the class, with its variables."""
    config = DesignSpaceCalculated(design_space_preset="rel_phase_amplitude")
    factory = get_design_space_factory(config)
    assert isinstance(factory, RelPhaseAmplitude)
    assert factory.variables_names == ("phi_0_rel", "k_e")


def test_only_the_limits_are_kept_for_the_limit_calculators() -> None:
    """Check that preset and file entries do not reach the calculators."""
    config = DesignSpaceCalculated(max_increase_k_e_in_percent=50.0)
    factory = get_design_space_factory(config)
    assert factory.limits_from_design_space_kw == {
        "max_increase_sync_phase_in_percent": 40.0,
        "max_decrease_k_e_in_percent": 30.0,
        "max_increase_k_e_in_percent": 50.0,
    }


def test_files_are_used_when_asked(tmp_path: Path) -> None:
    """Check that ``from_file`` switches the creation method."""
    variables = tmp_path / "variables.csv"
    variables.touch()
    config = DesignSpaceFromFile(from_file=True, variables_filepath=variables)
    factory = get_design_space_factory(config)
    assert factory.variables_filepath == variables
    assert factory.limits_from_design_space_kw == {}
    assert factory.create == factory._create_from_file
