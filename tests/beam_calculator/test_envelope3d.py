"""Test the :class:`.Envelope3D` solver.

.. todo::
    Test emittance, envelopes, cavity phase definitions.

"""

import logging

import pytest

from lightwin.beam_calculation.beam_calculator import BeamCalculator
from lightwin.beam_calculation.simulation_output.simulation_output import (
    SimulationOutput,
)
from lightwin.config import config_manager
from lightwin.config.full_config import Config
from lightwin.constants import example_config
from lightwin.core.accelerator.accelerator import Accelerator
from lightwin.ui.workflow_setup import set_up_accelerators, set_up_solvers
from tests.pytest_helpers.simulation_output import wrap_approx

# Arguments are: reference_phase_policy, n_steps_per_cell
params = [
    pytest.param(
        ("phi_0_rel", 40),
        marks=pytest.mark.smoke,
        id="Envelope3D relative phase",
    ),
    pytest.param(
        ("phi_0_abs", 40),
        marks=pytest.mark.smoke,
        id="Envelope3D absolute phase",
    ),
    pytest.param(
        ("phi_s", 40),
        marks=pytest.mark.smoke,
        id="Envelope3D synchronous phase",
    ),
    pytest.param(
        ("as_in_original_dat", 40),
        marks=pytest.mark.smoke,
        id="Envelope3D different phases, matching original ``DAT``",
    ),
]


@pytest.fixture(scope="class", params=params)
def config(
    request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory
) -> Config:
    """Set the configuration, common to all solvers."""
    out_folder = tmp_path_factory.mktemp("tmp")
    reference_phase_policy, n_steps_per_cell = request.param

    config_keys = {
        "files": "files",
        "beam_calculator": "generic_envelope3d",
        "beam": "beam",
    }
    override = {
        "files": {"project_folder": out_folder},
        "beam_calculator": {
            "tool": "Envelope3D",
            "reference_phase_policy": reference_phase_policy,
            "n_steps_per_cell": n_steps_per_cell,
        },
    }
    return config_manager.load_config(
        example_config, config_keys, warn_mismatch=True, override=override
    )


@pytest.fixture(scope="class")
def solver(config: Config) -> BeamCalculator:
    """Instantiate the solver with the proper parameters."""
    return set_up_solvers(
        config.files,
        config.beam,
        config.beam_calculator,
        config.beam_calculator_post,
        reset_factory=True,
    )[0]


@pytest.fixture(scope="class")
def accelerator(solver: BeamCalculator, config: Config) -> Accelerator:
    """Create ref linac, linac we will break, compute ref simulation_output."""
    solvers = (solver,)
    accelerators, _ = set_up_accelerators(config, solvers)
    adapted = [sublist[0] for sublist in accelerators.values()]
    solver.compute(adapted[0])
    return adapted[0]


@pytest.fixture(scope="class")
def simulation_output(
    solver: BeamCalculator, accelerator: Accelerator
) -> SimulationOutput:
    """Init and use a solver to propagate beam in an example accelerator."""
    my_simulation_output = solver.compute(accelerator)
    return my_simulation_output


@pytest.mark.envelope3d
class TestSolver3D:
    """Gater all the tests in a single class.

    Note that, in absence of failure, the ``reference_phase_policy`` should not
    have any influence.

    """

    def test_w_kin(self, simulation_output: SimulationOutput) -> None:
        """Check the beam energy at the exit of the linac."""
        assert wrap_approx("w_kin", simulation_output)

    def test_phi_abs(self, simulation_output: SimulationOutput) -> None:
        """Check the beam phase at the exit of the linac."""
        assert wrap_approx("phi_abs", simulation_output)

    def test_phi_s(self, simulation_output: SimulationOutput) -> None:
        """Check the synchronous phase of the cavity 142."""
        assert wrap_approx("phi_s", simulation_output, abs=1e-2, elt="FM142")

    def test_v_cav(self, simulation_output: SimulationOutput) -> None:
        """Check the accelerating voltage of the cavity 142."""
        assert wrap_approx(
            "v_cav_mv", simulation_output, abs=1e-3, elt="FM142"
        )

    def test_r_xx(self, simulation_output: SimulationOutput) -> None:
        """Verify that final xx transfer matrix is correct."""
        assert wrap_approx("r_xx", simulation_output, abs=5e-1)

    def test_r_yy(self, simulation_output: SimulationOutput) -> None:
        """Verify that final yy transfer matrix is correct."""
        assert wrap_approx("r_yy", simulation_output, abs=5e-1)

    def test_r_zdelta(self, simulation_output: SimulationOutput) -> None:
        """Verify that longitudinal transfer matrix is correct."""
        assert wrap_approx("r_zdelta", simulation_output, abs=5e-3)


@pytest.mark.envelope3d
def test_deprecated_flag_phi_abs_false(
    tmp_path_factory: pytest.TempPathFactory, caplog: pytest.LogCaptureFixture
) -> None:
    """Check that the ``flag_phi_abs`` is considered, but warning is raised."""
    out_folder = tmp_path_factory.mktemp("tmp")
    config_keys = {
        "files": "files",
        "beam_calculator": "generic_envelope3d",
        "beam": "beam",
    }
    override = {
        "files": {"project_folder": out_folder},
        "beam_calculator": {
            "reference_phase_policy": "phi_0_abs",
            "flag_phi_abs": False,
        },
    }
    expected = [
        (
            "The `flag_phi_abs` option is deprecated. Overriding "
            "`reference_phase_policy`: phi_0_abs -> phi_0_rel"
        )
    ]
    caplog.set_level(logging.WARNING)
    my_config = config_manager.process_config(
        example_config, config_keys, override=override
    )
    warnings = [
        record.getMessage()
        for record in caplog.records
        if record.levelno == logging.WARNING
    ]
    assert warnings == expected
    assert (
        my_config["beam_calculator"]["reference_phase_policy"] == "phi_0_rel"
    )


@pytest.mark.envelope3d
def test_deprecated_flag_phi_abs_true(
    tmp_path_factory: pytest.TempPathFactory, caplog: pytest.LogCaptureFixture
) -> None:
    """Check that the ``flag_phi_abs`` is considered, but warning is raised."""
    out_folder = tmp_path_factory.mktemp("tmp")
    config_keys = {
        "files": "files",
        "beam_calculator": "generic_envelope3d",
        "beam": "beam",
    }
    override = {
        "files": {"project_folder": out_folder},
        "beam_calculator": {
            "reference_phase_policy": "phi_s",
            "flag_phi_abs": True,
        },
    }
    expected = [
        (
            "The `flag_phi_abs` option is deprecated. Overriding "
            "`reference_phase_policy`: phi_s -> phi_0_abs"
        )
    ]
    caplog.set_level(logging.WARNING)
    my_config = config_manager.process_config(
        example_config, config_keys, override=override
    )
    warnings = [
        record.getMessage()
        for record in caplog.records
        if record.levelno == logging.WARNING
    ]
    assert warnings == expected
    assert (
        my_config["beam_calculator"]["reference_phase_policy"] == "phi_0_abs"
    )
