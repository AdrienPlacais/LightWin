"""Test the access to the beam entries from a particle trajectory."""

import numpy as np
import pytest

from lightwin.core.beam_config import BeamConfig
from lightwin.core.particle import ParticleFullTrajectory
from lightwin.util.typing import BEAM_KEYS

pytestmark = pytest.mark.smoke


@pytest.fixture
def beam() -> BeamConfig:
    """Give a beam."""
    return BeamConfig(
        e_mev=20.0, e_rest_mev=938.27203, f_bunch_mhz=100.0, q_adim=1.0
    )


@pytest.fixture
def trajectory(beam: BeamConfig) -> ParticleFullTrajectory:
    """Give a short trajectory."""
    return ParticleFullTrajectory(
        w_kin=[20.0, 21.0], phi_abs=[0.0, 0.1], synchronous=True, beam=beam
    )


@pytest.mark.parametrize("key", BEAM_KEYS)
def test_beam_entries_are_gettable(
    trajectory: ParticleFullTrajectory, beam: BeamConfig, key: str
) -> None:
    """Check that every beam entry can be found with ``get``."""
    assert trajectory.has(key)
    np.testing.assert_array_equal(trajectory.get(key), getattr(beam, key))


def test_trajectory_entries_are_still_gettable(
    trajectory: ParticleFullTrajectory, beam: BeamConfig
) -> None:
    """Check that the other attributes are not shadowed."""
    np.testing.assert_array_equal(trajectory.get("w_kin"), [20.0, 21.0])
    expected = 1.0 + np.array([20.0, 21.0]) / beam.e_rest_mev
    np.testing.assert_allclose(trajectory.get("gamma"), expected)


def test_unknown_entry_is_none(trajectory: ParticleFullTrajectory) -> None:
    """Check that a missing key gives ``None``, not an error."""
    assert not trajectory.has("foo")
    assert trajectory.get("foo") is None
