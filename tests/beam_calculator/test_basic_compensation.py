"""Test that all :class:`.BeamCalculator` can be used for compensation.

The :class:`.DesignSpace` is tiny and centered around solutions that are known
to work.

"""

import pytest

from lightwin.beam_calculation.beam_calculator import BeamCalculator
from lightwin.beam_calculation.simulation_output.simulation_output import (
    SimulationOutput,
)
from lightwin.config.config_manager import load_config
from lightwin.config.full_config import Config
from lightwin.constants import example_config
from lightwin.core.accelerator.accelerator import Accelerator
from lightwin.failures.fault_scenario import (
    FaultScenario,
    fault_scenario_factory,
)
from lightwin.ui.workflow_setup import set_up_accelerators, set_up_solvers
from tests.pytest_helpers.simulation_output import wrap_approx

# Arguments are:
# ``beam_calculator``, ``reference_phase_policy``, ``flag_cython``, ``export_phase``
params = [
    pytest.param(
        ("generic_envelope1d", "phi_0_abs", False, "as_in_settings"),
        marks=(pytest.mark.smoke, pytest.mark.envelope1d),
        id="Compensation with Envelope1D",
    ),
    pytest.param(
        ("generic_envelope1d", "phi_0_abs", True, "as_in_settings"),
        marks=(pytest.mark.envelope1d, pytest.mark.cython),
        id="Compensation with Envelope1D (Cython)",
    ),
    pytest.param(
        ("generic_envelope3d", "phi_0_abs", False, "as_in_settings"),
        marks=(pytest.mark.smoke, pytest.mark.envelope3d),
        id="Compensation with Envelope3D",
    ),
    pytest.param(
        ("generic_tracewin", "phi_0_rel", None, "as_in_settings"),
        marks=(pytest.mark.smoke, pytest.mark.slow, pytest.mark.tracewin),
        id="Compensation with TraceWin",
    ),
]


@pytest.fixture(scope="class", params=params)
def config(
    request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory
) -> Config:
    """Set the configuration."""
    out_folder = tmp_path_factory.mktemp("tmp")
    solver_key, reference_phase_policy, flag_cython, export_phase = (
        request.param
    )

    config_keys = {
        "files": "files",
        "beam_calculator": solver_key,
        "beam": "beam",
        "wtf": "generic_wtf",
        "design_space": "tiny_design_space",
    }
    override = {
        "files": {"project_folder": out_folder},
        # Trick to not set the flags when they are None (for TW)
        "beam_calculator": {
            k: v
            for k, v in {
                "reference_phase_policy": reference_phase_policy,
                "flag_cython": flag_cython,
                "export_phase": export_phase,
            }.items()
            if v is not None
        },
    }
    return load_config(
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
def accelerators(solver: BeamCalculator, config: Config) -> list[Accelerator]:
    """Create ref linac, linac we will break, compute ref simulation_output."""
    solvers = (solver,)
    accelerators, _ = set_up_accelerators(config, solvers)
    adapted = [sublist[0] for sublist in accelerators.values()]
    solver.compute(adapted[0])
    return adapted


@pytest.fixture(scope="class")
def fault_scenario(
    accelerators: list[Accelerator], solver: BeamCalculator, config: Config
) -> FaultScenario:
    """Create the fault(s) to fix."""
    assert config.wtf is not None
    assert config.design_space is not None
    factory = fault_scenario_factory
    fault_scenario = factory(
        accelerators,
        solver,
        config.wtf.to_legacy(),
        config.design_space.to_legacy(),
    )[0]
    return fault_scenario


@pytest.fixture(scope="class")
def simulation_outputs(
    solver: BeamCalculator,
    accelerators: list[Accelerator],
    fault_scenario: FaultScenario,
) -> tuple[SimulationOutput, SimulationOutput]:
    """Get ref simulation output, fix fault, compute fix simulation output."""
    ref_simulation_output = next(
        iter(accelerators[0].simulation_outputs.values())
    )
    fault_scenario.fix_all()
    fix_simulation_output = solver.compute(accelerators[1])
    return fix_simulation_output, ref_simulation_output


class TestAllBeamCalculatorCanCompensate:
    """Compensate a failure with every beam calculator."""

    def test_w_kin(
        self, simulation_outputs: tuple[SimulationOutput, SimulationOutput]
    ) -> None:
        """Check the beam energy at the exit of the linac."""
        assert wrap_approx("w_kin", *simulation_outputs)

    def test_phi_abs(
        self, simulation_outputs: tuple[SimulationOutput, SimulationOutput]
    ) -> None:
        """Check the beam phase at the exit of the linac."""
        assert wrap_approx("phi_abs", *simulation_outputs)

    def test_phi_s(
        self, simulation_outputs: tuple[SimulationOutput, SimulationOutput]
    ) -> None:
        """Check the synchronous phase of the cavity 142."""
        assert wrap_approx("phi_s", *simulation_outputs, abs=1e-3, elt="FM142")

    def test_v_cav(
        self, simulation_outputs: tuple[SimulationOutput, SimulationOutput]
    ) -> None:
        """Check the accelerating voltage of the cavity 142."""
        assert wrap_approx("v_cav_mv", *simulation_outputs, elt="FM142")
