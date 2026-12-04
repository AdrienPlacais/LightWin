"""Test that pickling does not raise error."""

from collections.abc import Sequence
from pathlib import Path

import pytest

from lightwin.beam_calculation.beam_calculator import BeamCalculator
from lightwin.beam_calculation.simulation_output.simulation_output import (
    SimulationOutput,
)
from lightwin.config import config_manager
from lightwin.config.full_config import Config
from lightwin.constants import example_config
from lightwin.core.accelerator.accelerator import Accelerator
from lightwin.core.list_of_elements.list_of_elements import ListOfElements
from lightwin.failures.fault import Fault
from lightwin.failures.fault_scenario import (
    FaultScenario,
    fault_scenario_factory,
)
from lightwin.ui.workflow_setup import set_up_accelerators, set_up_solvers
from lightwin.util.pickling import MyCloudPickler, MyPickler

params = [pytest.param((MyCloudPickler,), id="cloudpickle")]


@pytest.fixture(scope="class", params=params)
def pickler(request: pytest.FixtureRequest) -> MyPickler:
    """Fixture a pickler."""
    (my_pickler_class,) = request.param
    my_pickler = my_pickler_class()
    return my_pickler


@pytest.fixture(scope="module")
def config(tmp_path_factory: pytest.TempPathFactory) -> Config:
    """Set the configuration, common to all solvers."""
    out_folder = tmp_path_factory.mktemp("tmp")

    config_keys = {
        "files": "files",
        "beam_calculator": "generic_envelope1d",
        "beam": "beam",
        "wtf": "generic_wtf",
        "design_space": "generic_design_space",
    }
    override = {"files": {"project_folder": out_folder}}
    return config_manager.load_config(
        example_config, config_keys, warn_mismatch=True, override=override
    )


@pytest.fixture(scope="module")
def solver(config: Config) -> BeamCalculator:
    """Instantiate the solver with the proper parameters."""
    return set_up_solvers(
        config.files,
        config.beam,
        config.beam_calculator,
        config.beam_calculator_post,
        reset_factory=True,
    )[0]


@pytest.fixture(scope="module")
def accelerators(solver: BeamCalculator, config: Config) -> list[Accelerator]:
    """Create ref linac, linac we will break, compute ref simulation_output."""
    solvers = (solver,)
    accelerators, _ = set_up_accelerators(config, solvers)
    adapted = [sublist[0] for sublist in accelerators.values()]
    solver.compute(adapted[0])
    return adapted


@pytest.fixture(scope="module")
def accelerator(accelerators: Sequence[Accelerator]) -> Accelerator:
    """Return the first accelerator."""
    return accelerators[0]


@pytest.fixture(scope="module")
def list_of_elements(accelerator: Accelerator) -> ListOfElements:
    """Return a list of elements."""
    return accelerator.elts


@pytest.fixture(scope="module")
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


@pytest.fixture(scope="module")
def fault(fault_scenario: FaultScenario) -> Fault:
    """Return the first fault of the scenario."""
    return fault_scenario[0]


# do not need to fix the error
@pytest.fixture(scope="module")
def simulation_output(
    solver: BeamCalculator,
    accelerators: list[Accelerator],
    fault_scenario: FaultScenario,
) -> SimulationOutput:
    """Get simulation output."""
    ref_simulation_output = next(
        iter(accelerators[0].simulation_outputs.values())
    )
    return ref_simulation_output


@pytest.fixture(scope="class")
def pickled_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Create a temporary directory once for the entire test class."""
    return tmp_path_factory.mktemp("pickled")


class TestMyPickler:
    """Test that pickling/unpickling does not raise errors."""

    def test_accelerator(
        self, pickler: MyPickler, accelerator: Accelerator, pickled_dir: Path
    ) -> None:
        """Check that :class:`.Accelerator` pickling works."""
        path = accelerator.pickle(pickler, pickled_dir / "accelerator.pkl")
        _ = Accelerator.from_pickle(pickler, path)
        assert True

    def test_list_of_elements(
        self,
        pickler: MyPickler,
        list_of_elements: ListOfElements,
        pickled_dir: Path,
    ) -> None:
        """Check that :class:`.ListOfElements` pickling works."""
        path = list_of_elements.pickle(
            pickler, pickled_dir / "list_of_elements.pkl"
        )
        _ = ListOfElements.from_pickle(pickler, path)
        assert True

    def test_fault_scenario(
        self,
        pickler: MyPickler,
        fault_scenario: FaultScenario,
        pickled_dir: Path,
    ) -> None:
        """Check that :class:`.FaultScenario` pickling works."""
        path = fault_scenario.pickle(
            pickler, pickled_dir / "fault_scenario.pkl"
        )
        _ = FaultScenario.from_pickle(pickler, path)
        assert True

    def test_simulation_output(
        self,
        pickler: MyPickler,
        simulation_output: SimulationOutput,
        pickled_dir: Path,
    ) -> None:
        """Check that :class:`.SimulationOutput` pickling works."""
        path = simulation_output.pickle(
            pickler, pickled_dir / "simulation_output.pkl"
        )
        _ = SimulationOutput.from_pickle(pickler, path)
        assert True
