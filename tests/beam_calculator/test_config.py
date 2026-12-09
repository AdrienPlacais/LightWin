"""Test the configuration of the beam calculators."""

import copy
import socket
from pathlib import Path
from typing import Any, get_args

import pytest
from pydantic import TypeAdapter, ValidationError

pytestmark = pytest.mark.smoke

from lightwin.beam_calculation.config import BeamCalculatorConfig
from lightwin.beam_calculation.cy_envelope_1d.envelope_1d import CyEnvelope1D
from lightwin.beam_calculation.cy_envelope_1d.util import CY_ENVELOPE1D_METHODS
from lightwin.beam_calculation.envelope_1d.config import Envelope1DConfig
from lightwin.beam_calculation.envelope_1d.envelope_1d import Envelope1D
from lightwin.beam_calculation.envelope_1d.util import (
    ENVELOPE1D_METHODS,
    ENVELOPE1D_METHODS_T,
)
from lightwin.beam_calculation.envelope_3d.config import Envelope3DConfig
from lightwin.beam_calculation.factory import _get_beam_calculator
from lightwin.beam_calculation.specs import (
    BEAM_CALCULATOR_MONKEY_PATCHES,
    BEAM_CALCULATORS_CONFIGS,
)
from lightwin.beam_calculation.tracewin.cli_config import TraceWinCli
from lightwin.beam_calculation.tracewin.config import TraceWinConfig
from lightwin.beam_calculation.tracewin.specs import _PURE_TRACEWIN_CONFIG
from lightwin.config.table_spec import TableConfSpec

ADAPTER = TypeAdapter(BeamCalculatorConfig)


def _validate(table: dict[str, Any], folder: Path) -> Any:
    """Validate a table as ``process_config`` will."""
    return ADAPTER.validate_python(table, context={"toml_folder": folder})


def _assert_parity(table: dict[str, Any], folder: Path) -> None:
    """Check that new and old paths give the same values."""
    legacy = copy.deepcopy(table)
    old = TableConfSpec(
        "beam_calculator",
        "beam_calculator",
        BEAM_CALCULATORS_CONFIGS,
        selectkey_n_default=("tool", "Envelope1D"),
        monkey_patches=BEAM_CALCULATOR_MONKEY_PATCHES,
    )
    assert old.prepare(legacy, toml_folder=folder)

    new = _validate(table, folder).to_legacy()

    assert legacy.keys() <= new.keys()
    for key, value in legacy.items():
        assert new[key] == value, key


# =============================================================================
# Envelope 1D
# =============================================================================
@pytest.fixture
def envelope1d_toml() -> dict[str, Any]:
    """Give an ``Envelope1D`` table, as read from a ``TOML``."""
    return {
        "tool": "Envelope1D",
        "export_phase": "phi_0_abs",
        "flag_cython": True,
        "method": "RK4",
        "n_steps_per_cell": 40,
        "reference_phase_policy": "phi_0_rel",
    }


@pytest.mark.envelope1d
def test_envelope1d_parity(
    envelope1d_toml: dict[str, Any], tmp_path: Path
) -> None:
    """Check parity with the legacy specs for ``Envelope1D``."""
    _assert_parity(envelope1d_toml, tmp_path)


def test_envelope1d_methods_literal_matches_tuple() -> None:
    """Check that ``ENVELOPE1D_METHODS_T`` lists ``ENVELOPE1D_METHODS``."""
    assert set(get_args(ENVELOPE1D_METHODS_T)) == set(ENVELOPE1D_METHODS)


# =============================================================================
# CyEnvelope 1D
# =============================================================================
def test_cython_methods_match_python_methods() -> None:
    """Check that ``flag_cython`` does not restrict the integration method."""
    assert set(CY_ENVELOPE1D_METHODS) == set(ENVELOPE1D_METHODS)


def test_envelope1d_cython_flag_selects_cython_class(tmp_path: Path) -> None:
    """Check that ``flag_cython`` still selects ``CyEnvelope1D``."""
    kwargs = _validate(
        {"tool": "Envelope1D", "flag_cython": True}, tmp_path
    ).to_legacy()
    assert _get_beam_calculator(**kwargs) is CyEnvelope1D
    kwargs["flag_cython"] = False
    assert _get_beam_calculator(**kwargs) is Envelope1D


# =============================================================================
# Envelope 3D
# =============================================================================
def test_envelope3d_parity(tmp_path: Path) -> None:
    """Check parity with the legacy specs for ``Envelope3D``."""
    table = {
        "tool": "Envelope3D",
        "n_steps_per_cell": 40,
        "reference_phase_policy": "phi_0_abs",
    }
    _assert_parity(table, tmp_path)


def test_envelope3d_rejects_cython(tmp_path: Path) -> None:
    """Check that Cython cannot be asked for ``Envelope3D``."""
    with pytest.raises(ValidationError):
        _validate({"tool": "Envelope3D", "flag_cython": True}, tmp_path)


# =============================================================================
# TraceWin
# =============================================================================
@pytest.fixture
def tracewin_toml(tmp_path: Path) -> dict[str, Any]:
    """Give a ``TraceWin`` table, as read from a ``TOML``."""
    (tmp_path / "example.ini").touch()
    (tmp_path / "TraceWin").touch()
    return {
        "tool": "TraceWin",
        "export_phase": "phi_0_abs",
        "executable": "TraceWin",
        "hide": True,
        "ini_path": "example.ini",
        "partran": 0,
        "reference_phase_policy": "phi_0_rel",
    }


def test_tracewin_parity(
    tracewin_toml: dict[str, Any], tmp_path: Path
) -> None:
    """Check parity with the legacy specs for ``TraceWin``."""
    _assert_parity(tracewin_toml, tmp_path)


def test_tracewin_cli_fields_match_legacy_specs() -> None:
    """Check that no TraceWin argument was lost, but ``upgrade``."""
    legacy = {spec.key for spec in _PURE_TRACEWIN_CONFIG} - {"upgrade"}
    assert set(TraceWinCli.model_fields) == legacy


def test_tracewin_base_kwargs_hold_only_given_arguments(
    tracewin_toml: dict[str, Any], tmp_path: Path
) -> None:
    """Check that ``base_kwargs`` holds the CLI arguments that were set."""
    legacy = _validate(tracewin_toml, tmp_path).to_legacy()
    assert legacy["base_kwargs"] == {"hide": True, "partran": 0}
    assert "machine_config_file" not in legacy
    assert "simulation_type" not in legacy


def test_tracewin_executable_is_read_from_machine_config(
    tracewin_toml: dict[str, Any], tmp_path: Path
) -> None:
    """Check that the executable is found from the host name."""
    del tracewin_toml["executable"]
    executable = tmp_path / "TraceWin"
    (tmp_path / "machine_config.toml").write_text(
        f'["{socket.gethostname()}"]\nnoX11_full = "{executable.as_posix()}"\n'
    )
    tracewin_toml["machine_config_file"] = "machine_config.toml"
    config = _validate(tracewin_toml, tmp_path)
    assert config.executable == executable.resolve()


def test_tracewin_needs_an_executable_or_a_machine_config(
    tracewin_toml: dict[str, Any], tmp_path: Path
) -> None:
    """Check that one of the two ways to find TraceWin is required."""
    del tracewin_toml["executable"]
    with pytest.raises(ValidationError):
        _validate(tracewin_toml, tmp_path)


def test_tracewin_empty_executable_is_rejected(
    tracewin_toml: dict[str, Any], tmp_path: Path
) -> None:
    """Check that a machine config entry that is not a file is rejected."""
    del tracewin_toml["executable"]
    (tmp_path / "machine_config.toml").write_text(
        f'["{socket.gethostname()}"]\nnoX11_full = ""\n'
    )
    tracewin_toml["machine_config_file"] = "machine_config.toml"
    with pytest.raises(ValidationError):
        _validate(tracewin_toml, tmp_path)


@pytest.mark.parametrize(
    ("key", "value"),
    [("input_dist_type", 6), ("long_dist_mask", 8), ("upgrade", "now")],
)
def test_tracewin_invalid_arguments_are_rejected(
    tracewin_toml: dict[str, Any], tmp_path: Path, key: str, value: Any
) -> None:
    """Check range constraints and the removal of ``upgrade``."""
    with pytest.raises(ValidationError):
        _validate(tracewin_toml | {key: value}, tmp_path)


# =============================================================================
# Combined
# =============================================================================
@pytest.mark.parametrize(
    ("tool", "expected"),
    [
        pytest.param("Envelope1D", Envelope1DConfig, id="envelope1d"),
        pytest.param(
            "envelope_1d",
            Envelope1DConfig,
            id="envelope1d_underscore",
            marks=pytest.mark.envelope1d,
        ),
        pytest.param(
            "Envelope_3D",
            Envelope3DConfig,
            id="envelope3d_underscore",
            marks=pytest.mark.envelope3d,
        ),
        pytest.param(
            "envelope3d",
            Envelope3DConfig,
            id="envelope3d",
            marks=pytest.mark.envelope3d,
        ),
        pytest.param(
            "tracewin",
            TraceWinConfig,
            id="tracewin",
            marks=pytest.mark.tracewin,
        ),
    ],
)
def test_tool_spellings_select_the_model(
    tool: str, expected: type, tracewin_toml: dict[str, Any], tmp_path: Path
) -> None:
    """Check that every accepted spelling selects the right model."""
    table = tracewin_toml | {"tool": tool}
    if expected is not TraceWinConfig:
        table = {"tool": tool}
    assert isinstance(_validate(table, tmp_path), expected)


def test_tool_defaults_to_envelope1d(tmp_path: Path) -> None:
    """Check that a table without ``tool`` is an ``Envelope1D``."""
    config = _validate({}, tmp_path)
    assert isinstance(config, Envelope1DConfig)
    assert config.tool == "Envelope1D"


def test_unknown_tool_is_rejected(tmp_path: Path) -> None:
    """Check that an unknown tool raises a ``ValidationError``."""
    with pytest.raises(ValidationError):
        _validate({"tool": "Foo"}, tmp_path)


def test_envelope_settings_have_defaults(tmp_path: Path) -> None:
    """Check that ``method`` and ``n_steps_per_cell`` can be omitted."""
    config = _validate({"tool": "Envelope1D"}, tmp_path)
    assert config.method == "RK4"
    assert config.n_steps_per_cell == 40


def test_deprecated_flag_overrides_reference_phase_policy(
    envelope1d_toml: dict[str, Any], tmp_path: Path
) -> None:
    """Check that ``flag_phi_abs`` overrides ``reference_phase_policy``."""
    envelope1d_toml["flag_phi_abs"] = True
    config = _validate(envelope1d_toml, tmp_path)
    assert config.reference_phase_policy == "phi_0_abs"
