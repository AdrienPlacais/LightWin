"""Test that all the :class:`.DesignSpace` have working implementation.

As for now, we keep a tiny design space centered around solutions known to
work. Hence, we do not check if the design space are adapted to the problem
under study.

.. todo::
    Set ``constraints.csv`` to also study design spaces with constraints.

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

params = [
    pytest.param(
        ("abs_phase_amplitude",),
        marks=pytest.mark.smoke,
        id="vars: phi_0_abs and k_e",
    ),
    pytest.param(
        ("rel_phase_amplitude",),
        marks=pytest.mark.smoke,
        id="vars: phi_0_rel and k_e",
    ),
    pytest.param(
        ("sync_phase_amplitude",),
        marks=pytest.mark.smoke,
        id="vars: phi_s and k_e",
    ),
    pytest.param(
        ("abs_phase_amplitude_with_constrained_sync_phase",),
        marks=pytest.mark.smoke,
        id="vars: phi_0_abs and k_e; constr: phi_s",
    ),
    pytest.param(
        ("rel_phase_amplitude_with_constrained_sync_phase",),
        marks=pytest.mark.smoke,
        id="vars: phi_0_rel and k_e; constr: phi_s",
    ),
]


@pytest.fixture(scope="class", params=params)
def config(
    request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory
) -> Config:
    """Set the configuration."""
    out_folder = tmp_path_factory.mktemp("tmp")
    (design_space_preset,) = request.param

    config_keys = {
        "files": "files",
        "beam_calculator": "generic_envelope1d",
        "beam": "beam",
        "wtf": "generic_wtf",
        "design_space": "tiny_design_space",
    }
    override = {
        "files": {"project_folder": out_folder},
        "design_space": {"design_space_preset": design_space_preset},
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


@pytest.mark.envelope1d
class TestDesignSpaceImplementation:
    """Implement methods to test design space objects."""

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
        assert wrap_approx("phi_s", *simulation_outputs, abs=1e-2, elt="FM142")

    def test_v_cav(
        self, simulation_outputs: tuple[SimulationOutput, SimulationOutput]
    ) -> None:
        """Check the accelerating voltage of the cavity 142."""
        assert wrap_approx("v_cav_mv", *simulation_outputs, elt="FM142")
