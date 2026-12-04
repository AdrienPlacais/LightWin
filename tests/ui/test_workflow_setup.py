"""Test the set-up of the workflow from the configuration models."""

import logging
from pathlib import Path
from typing import Any

import pytest

from lightwin.beam_calculation.envelope_1d.envelope_1d import Envelope1D
from lightwin.config.config_manager import load_config, process_config
from lightwin.config.full_config import Config
from lightwin.ui import workflow_setup
from lightwin.ui.workflow_setup import _WTF, _plot, set_up_solvers

pytestmark = pytest.mark.smoke

_TOML = Path(__file__).parents[2] / "data" / "example" / "lightwin.toml"
_KEYS = {
    "files": "files",
    "beam": "beam",
    "beam_calculator": "envelope1d",
    "wtf": "wtf_systematic_study",
}


def _override(tmp_path: Path) -> dict[str, dict[str, Any]]:
    """Move the outputs to a temporary folder, and avoid Cython."""
    return {
        "files": {"project_folder": tmp_path / "results"},
        "beam_calculator": {"flag_cython": False},
    }


@pytest.fixture
def config(tmp_path: Path) -> Config:
    """Give a validated configuration."""
    return load_config(_TOML, _KEYS, override=_override(tmp_path))


def test_load_config_returns_the_model(config: Config) -> None:
    """Check that the models are given, not dictionaries."""
    assert isinstance(config, Config)
    assert config.beam.e_mev == 20.0


def test_process_config_is_the_legacy_view_of_load_config(
    tmp_path: Path,
) -> None:
    """Check that the bridge gives the dictionaries of the same models."""
    legacy = process_config(_TOML, _KEYS, override=_override(tmp_path))
    config = load_config(_TOML, _KEYS, override=_override(tmp_path))
    assert set(legacy) == set(config.to_legacy())


@pytest.mark.envelope1d
def test_set_up_solvers_from_models(config: Config) -> None:
    """Check that the models are enough to create the beam calculators."""
    beam_calculators = set_up_solvers(
        config.files,
        config.beam,
        config.beam_calculator,
        config.beam_calculator_post,
        reset_factory=True,
    )
    assert len(beam_calculators) == 1
    assert isinstance(beam_calculators[0], Envelope1D)


def test_resolved_wtf_can_be_validated_again() -> None:
    """Check the table written by an automatic study is a valid ``wtf``."""
    resolved = {
        "strategy": "k out of n",
        "id_nature": "name",
        "automatic_study": "single cavity failures",
        "failed": [["FM1"], ["FM2"]],
        "k": 4,
        "index_offset": 0,
    }
    wtf = _WTF.validate_python(resolved)
    assert wtf.failed == [["FM1"], ["FM2"]]


def test_missing_plots_table_skips_the_plots(
    config: Config,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Check that no ``[plots]`` table gives a warning, not an error."""
    called: list[Any] = []
    monkeypatch.setattr(
        workflow_setup.plot, "factory", lambda *a, **k: called.append(a)
    )
    with caplog.at_level(logging.WARNING):
        _plot(config, {})
    assert not called
    assert "skipping plots" in caplog.text


def test_plots_receive_the_legacy_tables(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Check that ``plot.factory`` still gets one dictionary per table."""
    received: dict[str, Any] = {}
    monkeypatch.setattr(
        workflow_setup.plot,
        "factory",
        lambda accelerators, **kwargs: received.update(kwargs),
    )
    config = load_config(
        _TOML, _KEYS | {"plots": "plots_minimal"}, override=_override(tmp_path)
    )
    _plot(config, {}, fault_scenarios=[])
    assert received["plots"]["energy"] is True
    assert received["fault_scenarios"] == []
