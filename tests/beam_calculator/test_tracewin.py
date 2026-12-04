"""Test the :class:`.TraceWin` solver.

.. todo::
    Fix :class:`.TransferMatrix` for this solver, and reintegrate the transfer
    matrix tests.

.. todo::
    Test emittance, envelopes, different cavity phase definitions.

"""

import logging

import pytest

from lightwin.beam_calculation.beam_calculator import BeamCalculator
from lightwin.beam_calculation.simulation_output.simulation_output import (
    SimulationOutput,
)
from lightwin.config.full_config import Config
from lightwin.constants import example_config
from lightwin.core.accelerator.accelerator import Accelerator
from tests.pytest_helpers.config import (
    load_test_config,
    make_accelerators,
    make_solver,
)
from tests.pytest_helpers.simulation_output import wrap_approx

params = [
    pytest.param((0,), id="TraceWin envelope"),
    pytest.param((1,), marks=pytest.mark.slow, id="TraceWin multiparticle"),
]


@pytest.fixture(scope="class", params=params)
def config(
    request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory
) -> Config:
    """Set the configuration, common to all solvers."""
    (partran,) = request.param

    config_keys = {
        "files": "files",
        "beam_calculator": "generic_tracewin",
        "beam": "beam",
    }
    beam_calculator = {"partran": partran}
    return load_test_config(
        example_config,
        config_keys,
        tmp_path_factory.mktemp("tmp"),
        beam_calculator=beam_calculator,
    )


@pytest.fixture(scope="class")
def solver(config: Config) -> BeamCalculator:
    """Instantiate the solver with the proper parameters."""
    return make_solver(config)


@pytest.fixture(scope="class")
def accelerator(solver: BeamCalculator, config: Config) -> Accelerator:
    """Create ref linac, linac we will break, compute ref simulation_output."""
    return make_accelerators(config, solver)[0]


@pytest.fixture(scope="class")
def simulation_output(
    solver: BeamCalculator, accelerator: Accelerator
) -> SimulationOutput:
    """Init and use a solver to propagate beam in an example accelerator."""
    my_simulation_output = solver.compute(accelerator)
    return my_simulation_output


@pytest.mark.tracewin
class TestSolverTraceWin:
    """Gater all the tests in a single class.

    Note that, in absence of failure, the ``reference_phase_policy`` should not
    have any influence.

    """

    def test_w_kin(self, simulation_output: SimulationOutput) -> None:
        """Check the beam energy at the exit of the linac."""
        assert wrap_approx("w_kin", simulation_output, abs=5e-3)

    def test_phi_abs(self, simulation_output: SimulationOutput) -> None:
        """Check the beam phase at the exit of the linac."""
        assert wrap_approx("phi_abs", simulation_output, abs=5e0)

    def test_phi_s(self, simulation_output: SimulationOutput) -> None:
        """Check the synchronous phase of the cavity 142."""
        assert wrap_approx("phi_s", simulation_output, elt="FM142")

    def test_v_cav(self, simulation_output: SimulationOutput) -> None:
        """Check the accelerating voltage of the cavity 142."""
        assert wrap_approx("v_cav_mv", simulation_output, elt="FM142")

    @pytest.mark.xfail(
        condition=True,
        reason="TransferMatrix.get bugs w/ TraceWin",
        raises=IndexError,
    )
    def test_r_xx(self, simulation_output: SimulationOutput) -> None:
        """Verify that final xx transfer matrix is correct."""
        assert wrap_approx("r_xx", simulation_output)

    @pytest.mark.xfail(
        condition=True,
        reason="TransferMatrix.get bugs w/ TraceWin",
        raises=IndexError,
    )
    def test_r_yy(self, simulation_output: SimulationOutput) -> None:
        """Verify that final yy transfer matrix is correct."""
        assert wrap_approx("r_yy", simulation_output)

    @pytest.mark.xfail(
        condition=True,
        reason="TransferMatrix.get bugs w/ TraceWin",
        raises=IndexError,
    )
    def test_r_zdelta(self, simulation_output: SimulationOutput) -> None:
        """Verify that final longitudinal transfer matrix is correct."""
        assert wrap_approx("r_zdelta", simulation_output)


@pytest.mark.tracewin
def test_deprecated_flag_phi_abs_false(
    tmp_path_factory: pytest.TempPathFactory, caplog: pytest.LogCaptureFixture
) -> None:
    """Check that the ``flag_phi_abs`` is considered, but warning is raised."""
    config_keys = {
        "files": "files",
        "beam_calculator": "generic_tracewin",
        "beam": "beam",
    }
    beam_calculator = {
        "reference_phase_policy": "phi_0_abs",
        "flag_phi_abs": False,
    }
    expected = [
        (
            "The `flag_phi_abs` option is deprecated. Overriding "
            "`reference_phase_policy`: phi_0_abs -> phi_0_rel"
        )
        # (
        #     "executable: Providing `executable` will override "
        #     "`machine_config_file` settings."
        # ),
    ]
    caplog.set_level(logging.WARNING)
    my_config = load_test_config(
        example_config,
        config_keys,
        tmp_path_factory.mktemp("tmp"),
        warn_mismatch=False,
        beam_calculator=beam_calculator,
    )
    warnings = [
        record.getMessage()
        for record in caplog.records
        if record.levelno == logging.WARNING
    ]
    assert warnings == expected
    assert my_config.beam_calculator.reference_phase_policy == "phi_0_rel"


@pytest.mark.tracewin
def test_deprecated_flag_phi_abs_true(
    tmp_path_factory: pytest.TempPathFactory, caplog: pytest.LogCaptureFixture
) -> None:
    """Check that the ``flag_phi_abs`` is considered, but warning is raised."""
    config_keys = {
        "files": "files",
        "beam_calculator": "generic_tracewin",
        "beam": "beam",
    }
    beam_calculator = {
        "reference_phase_policy": "phi_0_abs",
        "flag_phi_abs": True,
    }
    expected = [
        (
            "The `flag_phi_abs` option is deprecated. Overriding "
            "`reference_phase_policy`: phi_0_abs -> phi_0_abs"
        )
        # (
        #     "executable: Providing `executable` will override "
        #     "`machine_config_file` settings."
        # ),
    ]
    caplog.set_level(logging.WARNING)
    my_config = load_test_config(
        example_config,
        config_keys,
        tmp_path_factory.mktemp("tmp"),
        warn_mismatch=False,
        beam_calculator=beam_calculator,
    )
    warnings = [
        record.getMessage()
        for record in caplog.records
        if record.levelno == logging.WARNING
    ]
    assert warnings == expected
    assert my_config.beam_calculator.reference_phase_policy == "phi_0_abs"
