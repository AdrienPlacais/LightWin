"""Test the configuration of the ``[beam]`` table."""

import copy
import logging
from typing import Any

import numpy as np
import pytest
from pydantic import ValidationError

pytestmark = pytest.mark.smoke
from lightwin.core.beam_config import BeamConfig
from lightwin.core.beam_specs import BEAM_CONFIG, BeamTableConfSpec
from lightwin.util.typing import BEAM_KEYS


@pytest.fixture
def beam_toml() -> dict[str, Any]:
    """Give a ``[beam]`` table, as it is read from a ``TOML``."""
    return {
        "e_mev": 20.0,
        "e_rest_mev": 938.27203,
        "f_bunch_mhz": 100.0,
        "i_milli_a": 0.0,
        "q_adim": 1.0,
        "sigma": (np.eye(6) * 1e-6).tolist(),
    }


def test_parity_with_legacy_specs(beam_toml: dict[str, Any]) -> None:
    """Check that new and old paths give the same keys and values."""
    legacy = copy.deepcopy(beam_toml)
    table = BeamTableConfSpec("beam", "beam", BEAM_CONFIG)
    assert table.prepare(legacy)

    new = BeamConfig.model_validate(beam_toml).to_legacy()

    assert new.keys() == legacy.keys()
    for key, value in legacy.items():
        np.testing.assert_allclose(new[key], value, err_msg=key)


def test_legacy_keys_match_beam_keys(beam_toml: dict[str, Any]) -> None:
    """Check that ``to_legacy`` holds the keys the solvers expect."""
    legacy = BeamConfig.model_validate(beam_toml).to_legacy()
    assert set(legacy) == set(BEAM_KEYS)


def test_mapping_view_matches_legacy_dict(beam_toml: dict[str, Any]) -> None:
    """Check that ``**beam`` and ``beam[key]`` give the old dictionary."""
    beam = BeamConfig.model_validate(beam_toml)
    legacy = beam.to_legacy()

    assert set(beam.keys()) == set(legacy)
    unpacked = {**beam}
    for key, value in legacy.items():
        np.testing.assert_array_equal(unpacked[key], value, err_msg=key)
        np.testing.assert_array_equal(beam[key], value, err_msg=key)


def test_unknown_entry_raises_key_error(beam_toml: dict[str, Any]) -> None:
    """Check that the view behaves like a dictionary for a wrong key."""
    with pytest.raises(KeyError):
        BeamConfig.model_validate(beam_toml)["foo"]


def test_sigma_is_converted_to_array(beam_toml: dict[str, Any]) -> None:
    """Check that the list of lists becomes a ``(6, 6)`` array."""
    beam = BeamConfig.model_validate(beam_toml)
    assert isinstance(beam.sigma, np.ndarray)
    assert beam.sigma.shape == (6, 6)


def test_wrong_sigma_shape_is_rejected(beam_toml: dict[str, Any]) -> None:
    """Check that a matrix which is not ``(6, 6)`` is rejected."""
    beam_toml["sigma"] = [[0.0] * 5 for _ in range(5)]
    with pytest.raises(ValidationError):
        BeamConfig.model_validate(beam_toml)


def test_sigma_and_current_have_defaults(beam_toml: dict[str, Any]) -> None:
    """Check that ``sigma`` and ``i_milli_a`` can be omitted."""
    del beam_toml["sigma"], beam_toml["i_milli_a"]
    beam = BeamConfig.model_validate(beam_toml)
    assert not beam.sigma.any()
    assert beam.i_milli_a == 0.0


@pytest.mark.parametrize(
    "key", ["e_mev", "e_rest_mev", "f_bunch_mhz", "q_adim"]
)
def test_physical_inputs_are_mandatory(
    beam_toml: dict[str, Any], key: str
) -> None:
    """Check that the entries without a sensible default are required."""
    del beam_toml[key]
    with pytest.raises(ValidationError):
        BeamConfig.model_validate(beam_toml)


def test_null_rest_energy_is_rejected(beam_toml: dict[str, Any]) -> None:
    """Check that ``e_rest_mev = 0`` is rejected instead of dividing by 0."""
    beam_toml["e_rest_mev"] = 0.0
    with pytest.raises(ValidationError):
        BeamConfig.model_validate(beam_toml)


def test_derived_keys_cannot_be_given(beam_toml: dict[str, Any]) -> None:
    """Check that calculated properties are not accepted as inputs."""
    beam_toml["gamma_init"] = 1.0
    with pytest.raises(ValidationError):
        BeamConfig.model_validate(beam_toml)


def test_non_null_current_logs_a_warning(
    beam_toml: dict[str, Any], caplog: pytest.LogCaptureFixture
) -> None:
    """Check that a non-null current raises a warning."""
    beam_toml["i_milli_a"] = 5.0
    with caplog.at_level(logging.WARNING):
        BeamConfig.model_validate(beam_toml)
    assert "non-null beam current" in caplog.text
