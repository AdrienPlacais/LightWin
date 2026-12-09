"""Test the configuration of the ``[design_space]`` table."""

import copy
import logging
from pathlib import Path
from typing import Any

import pytest
from pydantic import TypeAdapter, ValidationError

pytestmark = pytest.mark.smoke

from lightwin.optimisation.design_space_config import (
    DesignSpaceCalculated,
    DesignSpaceConfig,
    DesignSpaceFromFile,
)
from lightwin.optimisation.design_space_specs import (
    DESIGN_SPACE_CONFIGS,
    DesignSpaceConfSpec,
)

ADAPTER = TypeAdapter(DesignSpaceConfig)


def _validate(table: dict[str, Any], folder: Path) -> Any:
    """Validate a table as ``process_config`` will."""
    return ADAPTER.validate_python(table, context={"toml_folder": folder})


def _assert_parity(table: dict[str, Any], folder: Path) -> None:
    """Check that new and old paths give the same values."""
    legacy = copy.deepcopy(table)
    old = DesignSpaceConfSpec(
        "design_space",
        "design_space",
        DESIGN_SPACE_CONFIGS,
        selectkey_n_default=("from_file", True),
    )
    assert old.prepare(legacy, toml_folder=folder)

    new = _validate(table, folder).to_legacy()

    assert new == legacy


@pytest.fixture
def calculated_toml() -> dict[str, Any]:
    """Give a calculated ``[design_space]``, as read from a ``TOML``."""
    return {
        "design_space_preset": "abs_phase_amplitude",
        "from_file": False,
        "max_absolute_sync_phase_in_deg": 0.0,
        "max_decrease_k_e_in_percent": 20.0,
        "max_increase_k_e_in_percent": 180.0,
        "max_increase_sync_phase_in_percent": 40.0,
        "maximum_k_e_is_calculated_wrt_maximum_k_e_of_section": True,
        "min_absolute_sync_phase_in_deg": -90.0,
    }


@pytest.fixture
def from_file_toml(tmp_path: Path) -> dict[str, Any]:
    """Give a ``[design_space]`` read from files, as read from a ``TOML``."""
    (tmp_path / "variables.csv").touch()
    (tmp_path / "constraints.csv").touch()
    return {
        "design_space_preset": "abs_phase_amplitude",
        "from_file": True,
        "variables_filepath": "variables.csv",
        "constraints_filepath": "constraints.csv",
    }


def test_calculated_parity(
    calculated_toml: dict[str, Any], tmp_path: Path
) -> None:
    """Check parity with the legacy specs for a calculated design space."""
    _assert_parity(calculated_toml, tmp_path)


def test_from_file_parity(
    from_file_toml: dict[str, Any], tmp_path: Path
) -> None:
    """Check parity with the legacy specs for a design space from files."""
    _assert_parity(from_file_toml, tmp_path)


def test_from_file_selects_the_model(
    from_file_toml: dict[str, Any],
    calculated_toml: dict[str, Any],
    tmp_path: Path,
) -> None:
    """Check that ``from_file`` selects the right model."""
    assert isinstance(_validate(from_file_toml, tmp_path), DesignSpaceFromFile)
    assert isinstance(
        _validate(calculated_toml, tmp_path), DesignSpaceCalculated
    )


def test_from_file_defaults_to_calculated(tmp_path: Path) -> None:
    """Check that a table without ``from_file`` is a calculated one."""
    config = _validate({}, tmp_path)
    assert isinstance(config, DesignSpaceCalculated)
    assert config.from_file is False


def test_variables_filepath_is_mandatory_with_files(tmp_path: Path) -> None:
    """Check that ``variables_filepath`` is needed when ``from_file``."""
    with pytest.raises(ValidationError):
        _validate({"from_file": True}, tmp_path)


def test_missing_variables_file_is_rejected(
    from_file_toml: dict[str, Any], tmp_path: Path
) -> None:
    """Check that a ``CSV`` which does not exist is rejected."""
    from_file_toml["variables_filepath"] = "missing.csv"
    with pytest.raises(ValidationError):
        _validate(from_file_toml, tmp_path)


def test_calculated_keys_are_rejected_with_files(
    from_file_toml: dict[str, Any], tmp_path: Path
) -> None:
    """Check that keys for calculated limits are rejected with files."""
    from_file_toml["max_increase_k_e_in_percent"] = 10.0
    with pytest.raises(ValidationError):
        _validate(from_file_toml, tmp_path)


def test_file_keys_are_rejected_when_calculated(
    calculated_toml: dict[str, Any], tmp_path: Path
) -> None:
    """Check that file paths are rejected for a calculated design space."""
    calculated_toml["variables_filepath"] = "variables.csv"
    with pytest.raises(ValidationError):
        _validate(calculated_toml, tmp_path)


@pytest.mark.parametrize("preset", ["UserDefined", "user_defined"])
def test_user_defined_preset_is_rejected(
    calculated_toml: dict[str, Any], tmp_path: Path, preset: str
) -> None:
    """Check that the unfinished ``UserDefined`` presets are rejected."""
    calculated_toml["design_space_preset"] = preset
    with pytest.raises(ValidationError):
        _validate(calculated_toml, tmp_path)


def test_unknown_preset_is_rejected(
    calculated_toml: dict[str, Any], tmp_path: Path
) -> None:
    """Check that an unknown preset raises a ``ValidationError``."""
    calculated_toml["design_space_preset"] = "foo"
    with pytest.raises(ValidationError):
        _validate(calculated_toml, tmp_path)


def test_names_are_ignored_with_a_warning(
    calculated_toml: dict[str, Any],
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Check that variable names raise a warning with a preset."""
    calculated_toml["variable_names"] = ["k_e", "phi_s"]
    with caplog.at_level(logging.WARNING):
        _validate(calculated_toml, tmp_path)
    assert "variable_names was given but is ignored" in caplog.text


def test_unset_optional_entries_are_not_in_legacy_dict(tmp_path: Path) -> None:
    """Check that entries left to the consumers do not reach the dict."""
    legacy = _validate({}, tmp_path).to_legacy()
    for key in (
        "variable_names",
        "constraint_names",
        "max_absolute_sync_phase_in_deg",
        "min_absolute_sync_phase_in_deg",
        "maximum_k_e_is_calculated_wrt_maximum_k_e_of_section",
    ):
        assert key not in legacy
