"""Test the physics helpers that take the beam configuration."""

import numpy as np
import pytest

from lightwin.constants import c
from lightwin.core.beam_config import BeamConfig
from lightwin.physics import converters
from lightwin.physics.acceptance import compute_acceptances

pytestmark = pytest.mark.smoke


@pytest.fixture
def beam() -> BeamConfig:
    """Give a proton beam."""
    return BeamConfig(
        e_mev=20.0, e_rest_mev=938.27203, f_bunch_mhz=100.0, q_adim=1.0
    )


def test_kin_gamma_round_trip(beam: BeamConfig) -> None:
    """Check that the two energy conversions are inverse."""
    w_kin = np.array([1.0, 20.0, 100.0])
    gamma = converters.energy(w_kin, "kin to gamma", beam)
    np.testing.assert_allclose(gamma, 1.0 + w_kin / beam.e_rest_mev)
    np.testing.assert_allclose(
        converters.energy(gamma, "gamma to kin", beam), w_kin
    )


def test_beta_is_consistent_between_routes(beam: BeamConfig) -> None:
    """Check that ``kin to beta`` and ``gamma to beta`` agree."""
    w_kin = np.array([20.0, 100.0])
    gamma = converters.energy(w_kin, "kin to gamma", beam)
    np.testing.assert_allclose(
        converters.energy(w_kin, "kin to beta", beam),
        converters.energy(gamma, "gamma to beta", beam),
    )


def test_velocity_round_trip_uses_charge_and_mass(beam: BeamConfig) -> None:
    """Check that ``q_over_m`` and ``m_over_q`` are the ones of the beam."""
    w_kin = 20.0
    v = converters.energy(w_kin, "kin to v", beam)
    assert v == pytest.approx(np.sqrt(2e6 * beam.q_over_m * w_kin))
    assert converters.energy(v, "v to kin", beam) == pytest.approx(w_kin)


def test_position_round_trip(beam: BeamConfig) -> None:
    """Check phase and position conversion, with the bunch pulsation."""
    z, beta = np.array([0.0, 0.5, 2.0]), 0.2
    phi = converters.position(z, beta, "z to phi", beam)
    np.testing.assert_allclose(phi, -beam.omega_0_bunch * z / (beta * c))
    np.testing.assert_allclose(
        converters.position(phi, beta, "phi to z", beam), z
    )


def test_emittance_normalisation_round_trip(beam: BeamConfig) -> None:
    """Check that normalising then de-normalising gives the input."""
    eps, gamma, beta = np.array([1.0, 2.0]), 1.02, 0.2
    normalised = converters.emittance(
        eps, "normalize zdelta", gamma, beta, beam
    )
    back = converters.emittance(
        normalised, "de-normalize zdelta", gamma, beta, beam
    )
    np.testing.assert_allclose(back, eps)


def test_twiss_round_trip(beam: BeamConfig) -> None:
    """Check ``z`` to ``zdelta`` and back."""
    twiss = np.array([[0.5, 2.0, 1.0], [0.1, 3.0, 4.0]])
    gamma = np.array([1.02, 1.03])
    forth = converters.twiss(twiss, gamma, "z to zdelta", beam)
    back = converters.twiss(forth, gamma, "zdelta to z", beam)
    np.testing.assert_allclose(back, twiss)


def test_spreading_the_beam_is_an_error(beam: BeamConfig) -> None:
    """Check that a missed call site fails instead of silently working."""
    with pytest.raises(TypeError):
        converters.energy(20.0, "kin to gamma", **beam)  # type: ignore


def test_acceptance_is_nan_outside_the_stable_phases(beam: BeamConfig) -> None:
    """Check the off-limits synchronous phases."""
    phi, energy = compute_acceptances(0.5, 352.2, 20.0, 1.0, 0.5, beam)
    assert np.isnan(phi)
    assert np.isnan(energy)


def test_acceptance_matches_the_formula(beam: BeamConfig) -> None:
    """Check the energy acceptance against the closed form."""
    phi_s, freq, w_kin, v_cav, length = -0.5, 352.2, 20.0, 1.2, 0.4
    gamma = 1.0 + w_kin / beam.e_rest_mev
    beta = np.sqrt(1.0 - gamma**-2)
    factor = (
        beam.q_adim * v_cav * (beta * gamma) ** 3 * beam.e_rest_mev * c
    ) / (np.pi * freq * 1e6 * length)
    expected = np.sqrt(2 * factor * (phi_s * np.cos(phi_s) - np.sin(phi_s)))

    phi_acc, energy_acc = compute_acceptances(
        phi_s, freq, w_kin, v_cav, length, beam
    )
    assert energy_acc == pytest.approx(expected)
    assert phi_acc > 0.0
