"""Test the configuration object gathering all the tables."""

import copy
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from pydantic import ValidationError

from lightwin.config.config_manager import (
    _load_toml,
    _process_toml,
    process_config,
)
from lightwin.config.full_config import Config, SimplestConfig
from lightwin.config.full_specs import ConfSpec

pytestmark = pytest.mark.smoke

_TOML = Path(__file__).parents[2] / "data" / "example" / "lightwin.toml"
_FOLDER = _TOML.parent
_RAW = _load_toml(_TOML)

#: Mandatory tables, always loaded.
_BASE = {"files": "files", "beam": "beam", "beam_calculator": "envelope1d"}
_TOOLS = ("envelope1d", "envelope3d", "tracewin")
_WTF = [name for name in _RAW if name.startswith("wtf_")]
_DESIGN_SPACES = [name for name in _RAW if name.startswith("design_space_")]


def _tables(config_keys: dict[str, str]) -> dict[str, dict[str, Any]]:
    """Pick tables of the example ``TOML``, copied to avoid side effects."""
    tables = _process_toml(
        copy.deepcopy(_RAW), config_keys, warn_mismatch=False, override=None
    )
    if "tracewin" in config_keys.values():
        # The executable found in the machine config depends on the host
        for table in tables.values():
            if table.get("tool") == "TraceWin":
                table["executable"] = sys.executable
    return tables


def _validate(config_keys: dict[str, str]) -> Config:
    """Validate a selection of tables, as ``process_config`` will."""
    return Config.model_validate(
        _tables(config_keys), context={"toml_folder": _FOLDER}
    )


@pytest.mark.parametrize("tool", _TOOLS)
def test_every_beam_calculator_validates(tool: str) -> None:
    """Check that each beam calculator table of the example is valid."""
    config = _validate(_BASE | {"beam_calculator": tool})
    assert config.beam_calculator.tool.lower() == tool


@pytest.mark.parametrize("name", _WTF)
def test_every_wtf_table_validates(name: str) -> None:
    """Check that each ``wtf`` table of the example is valid."""
    config = _validate(_BASE | {"wtf": name})
    assert config.wtf is not None


@pytest.mark.parametrize("name", _DESIGN_SPACES)
def test_every_design_space_validates(name: str) -> None:
    """Check each design space; ``UserDefined`` must be rejected."""
    keys = _BASE | {"design_space": name}
    if name == "design_space_user_defined":
        with pytest.raises(ValidationError):
            _validate(keys)
        return
    assert _validate(keys).design_space is not None


@pytest.mark.parametrize("name", ["plots_minimal", "evaluators"])
def test_plots_and_evaluators_validate(name: str) -> None:
    """Check the remaining tables of the example."""
    attribute = "plots" if name.startswith("plots") else "evaluators"
    config = _validate(_BASE | {attribute: name})
    assert getattr(config, attribute) is not None


def test_second_beam_calculator_is_optional_and_selected_by_tool() -> None:
    """Check that ``beam_calculator_post`` is its own selection."""
    config = _validate(_BASE | {"beam_calculator_post": "tracewin"})
    assert config.beam_calculator.tool == "Envelope1D"
    assert config.beam_calculator_post is not None
    assert config.beam_calculator_post.tool == "TraceWin"


def test_simplest_config_needs_only_three_tables() -> None:
    """Check that optional tables are not required."""
    tables = _tables(_BASE)
    config = SimplestConfig.model_validate(
        tables, context={"toml_folder": _FOLDER}
    )
    assert config.beam.e_mev == tables["beam"]["e_mev"]


@pytest.mark.parametrize("missing", ["files", "beam", "beam_calculator"])
def test_mandatory_tables(missing: str) -> None:
    """Check that the three tables of a simple run are required."""
    tables = _tables(_BASE)
    del tables[missing]
    with pytest.raises(ValidationError):
        Config.model_validate(tables, context={"toml_folder": _FOLDER})


def test_unknown_table_is_rejected() -> None:
    """Check that a table without a matching field is rejected."""
    tables = _tables(_BASE) | {"foo": {}}
    with pytest.raises(ValidationError):
        Config.model_validate(tables, context={"toml_folder": _FOLDER})


def test_errors_of_all_tables_are_reported_together() -> None:
    """Check that one exception lists the errors of several tables."""
    tables = _tables(_BASE)
    tables["beam"]["e_rest_mev"] = 0.0
    tables["files"]["dat_file"] = "missing.dat"
    with pytest.raises(ValidationError) as error:
        Config.model_validate(tables, context={"toml_folder": _FOLDER})
    assert error.value.error_count() >= 2


def test_to_legacy_has_one_dict_per_loaded_table() -> None:
    """Check that absent tables are absent from the legacy dictionary."""
    legacy = _validate(_BASE | {"wtf": "wtf_generic"}).to_legacy()
    assert set(legacy) == {"files", "beam", "beam_calculator", "wtf"}
    assert "plots" not in legacy


def test_config_is_frozen() -> None:
    """Check that tables cannot be replaced after creation."""
    config = _validate(_BASE)
    with pytest.raises(ValidationError):
        config.beam = config.beam


def _assert_same(new: Any, old: Any, where: str) -> None:
    """Compare a value of the new path with the one of the old path."""
    if isinstance(old, np.ndarray):
        np.testing.assert_allclose(new, old, err_msg=where)
    elif isinstance(old, dict):
        assert old.keys() <= new.keys(), where
        for key, value in old.items():
            _assert_same(new[key], value, f"{where}.{key}")
    else:
        assert new == old, where


def test_parity_with_legacy_process_config(tmp_path: Path) -> None:
    """Check that the models give the same dictionaries as the old path."""
    config_keys = _BASE | {
        "wtf": "wtf_generic",
        "design_space": "design_space_generic",
        "plots": "plots_minimal",
        "evaluators": "evaluators",
    }
    override = {"files": {"project_folder": tmp_path / "results"}}

    legacy = process_config(
        _TOML, config_keys, override=override, conf_specs_t=ConfSpec
    )

    tables = _process_toml(
        copy.deepcopy(_RAW),
        config_keys,
        warn_mismatch=False,
        override=override,
    )
    new = Config.model_validate(
        tables, context={"toml_folder": _FOLDER}
    ).to_legacy()

    assert set(new) == set(legacy)
    for name, table in legacy.items():
        _assert_same(new[name], table, name)
