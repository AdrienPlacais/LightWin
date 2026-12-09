"""Test that every table of the example shipped with LightWin is valid."""

import copy
from pathlib import Path

import pytest

from lightwin.config.config_manager import _load_toml, _process_toml
from lightwin.config.full_config import Config
from lightwin.constants import example_config

pytestmark = pytest.mark.smoke

_TOML = Path(example_config)
_RAW = _load_toml(_TOML)

#: Tables that every configuration needs.
_BASE = {
    "files": "files",
    "beam": "beam",
    "beam_calculator": "generic_envelope1d",
}

#: One case per table of the example. Keys are LightWin entries.
CASES = {
    "beam": {"beam": "beam"},
    "files": {"files": "files"},
    "envelope1d": {"beam_calculator": "generic_envelope1d"},
    "envelope3d": {"beam_calculator": "generic_envelope3d"},
    "tracewin": {"beam_calculator": "generic_tracewin"},
    "plots": {"plots": "plots_minimal"},
    "evaluators": {"evaluators": "evaluators"},
    "design_space_from_file": {"design_space": "design_space_from_file"},
    "design_space_calculated": {"design_space": "generic_design_space"},
    "design_space_to_generate_files": {
        "design_space": "design_space_to_generate_files"
    },
    "fit_phi_s_design_space": {"design_space": "fit_phi_s_design_space"},
    "design_space_tiny": {"design_space": "tiny_design_space"},
    "wtf_k_out_of_n": {"wtf": "generic_wtf"},
    "wtf_l_neighboring_lattices": {"wtf": "wtf_l_neighboring_lattices"},
    "wtf_manual": {"wtf": "wtf_manual"},
    "save_wtf": {"wtf": "save_wtf"},
}
_MARKS = {"tracewin": pytest.mark.tracewin}


@pytest.mark.parametrize(
    "keys",
    [
        pytest.param(keys, id=name, marks=_MARKS.get(name, ()))
        for name, keys in CASES.items()
    ],
)
def test_table_validates(keys: dict[str, str]) -> None:
    """Check that a table of the example matches the configuration models."""
    tables = _process_toml(
        copy.deepcopy(_RAW), _BASE | keys, warn_mismatch=False, override=None
    )
    config = Config.model_validate(
        tables, context={"toml_folder": _TOML.parent}
    )
    for entry in keys:
        assert getattr(config, entry) is not None


def test_every_table_of_the_example_is_tested() -> None:
    """Check that a table added to the example is not forgotten."""
    tested = set(_BASE.values()) | {
        table for keys in CASES.values() for table in keys.values()
    }
    assert set(_RAW) <= tested, sorted(set(_RAW) - tested)
