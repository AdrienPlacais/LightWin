"""Test the configuration of the ``[plots]`` table."""

import copy
from typing import Any

import pytest
from pydantic import ValidationError

pytestmark = pytest.mark.smoke

from lightwin.config.table_spec import TableConfSpec
from lightwin.visualization.config import PlotsConfig
from lightwin.visualization.plot import (
    PLOT_PRESETS,
    _separate_plot_presets_from_plot_modificators,
)
from lightwin.visualization.specs import PLOTS_CONFIG


@pytest.fixture
def plots_toml() -> dict[str, Any]:
    """Give a ``[plots]`` table, as read from a ``TOML``."""
    return {
        "acceptance": True,
        "add_objectives": True,
        "cav": True,
        "emittance": True,
        "energy": True,
        "envelopes": True,
        "phase": True,
        "transfer_matrices": True,
        "twiss": True,
    }


def test_parity_with_legacy_specs(plots_toml: dict[str, Any]) -> None:
    """Check that new and old paths give the same keys and values."""
    legacy = copy.deepcopy(plots_toml)
    table = TableConfSpec("plots", "plots", PLOTS_CONFIG)
    assert table.prepare(legacy)

    new = PlotsConfig.model_validate(plots_toml).to_legacy()

    assert legacy.keys() <= new.keys()
    for key, value in legacy.items():
        assert new[key] == value, key


def test_fields_match_plot_presets() -> None:
    """Check that every preset can be selected, and nothing else."""
    fields = set(PlotsConfig.model_fields) - {"add_objectives", "kwargs"}
    assert fields == set(PLOT_PRESETS)


def test_everything_is_off_by_default() -> None:
    """Check that an empty table plots nothing."""
    presets, _ = _separate_plot_presets_from_plot_modificators(
        PlotsConfig().to_legacy()
    )
    assert not any(presets.values())


def test_legacy_dict_is_understood_by_the_plot_factory() -> None:
    """Check that presets and modificators are properly separated."""
    legacy = PlotsConfig(energy=True, kwargs={"lw": 2}).to_legacy()
    presets, modificators = _separate_plot_presets_from_plot_modificators(
        legacy
    )
    assert [k for k, v in presets.items() if v] == ["energy"]
    assert modificators == {"add_objectives": False, "kwargs": {"lw": 2}}


def test_unset_kwargs_is_not_in_legacy_dict() -> None:
    """Check that ``kwargs`` only reaches the dict when it was given."""
    assert "kwargs" not in PlotsConfig().to_legacy()


def test_unknown_plot_is_rejected() -> None:
    """Check that a key without a matching plot is rejected."""
    with pytest.raises(ValidationError):
        PlotsConfig.model_validate({"foo": True})


def test_non_boolean_plot_flag_is_rejected() -> None:
    """Check that a plot flag must be a boolean."""
    with pytest.raises(ValidationError):
        PlotsConfig.model_validate({"energy": "yes please"})
