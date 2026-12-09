"""Define a base class for beam propagation computing tools.

The base class |BC| allows to compute the propagation of the beam in a |LOE|,
possibly with a specific :class:`.SetOfCavitySettings` (optimisation process).
It should return a |SO|.

.. todo::
    Precise that BeamParametersFactory and TransferMatrixFactory are mandatory.

"""

import datetime
import logging

logger = logging.getLogger(__name__)
import time
from abc import ABC, abstractmethod
from itertools import count
from pathlib import Path

from lightwin.beam_calculation.parameters.factory import (
    ElementBeamCalculatorParametersFactory,
)
from lightwin.beam_calculation.simulation_output.factory import (
    SimulationOutputFactory,
)
from lightwin.beam_calculation.simulation_output.simulation_output import (
    SimulationOutput,
)
from lightwin.core.accelerator.accelerator import Accelerator
from lightwin.core.beam_config import BeamConfig
from lightwin.core.elements.field_maps.cavity_settings_factory import (
    CavitySettingsFactory,
)
from lightwin.core.list_of_elements.factory import ListOfElementsFactory
from lightwin.core.list_of_elements.list_of_elements import ListOfElements
from lightwin.failures.set_of_cavity_settings import SetOfCavitySettings
from lightwin.util.typing import (
    EXPORT_PHASES_T,
    OPTIMIZATION_STATUS,
    REFERENCE_PHASE_POLICY_T,
    REFERENCE_PHASES,
    REFERENCE_PHASES_T,
)


class BeamCalculator(ABC):
    """Store a beam dynamics solver and its results."""

    _ids = count(0)

    @classmethod
    def reset_ids(cls) -> None:
        """Reset the id counter.

        Useful between tests.

        """
        cls._ids = count(0)

    def __init__(
        self,
        reference_phase_policy: REFERENCE_PHASE_POLICY_T,
        default_field_map_folder: Path | str,
        beam_kwargs: BeamConfig,
        export_phase: EXPORT_PHASES_T,
        flag_cython: bool = False,
        **kwargs,
    ) -> None:
        r"""Set ``id``, some generic parameters such as results folders.

        Parameters
        ----------
        reference_phase_policy :
            How reference phase of |CS| will be initialized.
        default_field_map_folder :
            Where to look for field map files by default.
        beam_kwargs :
            The config dictionary holding all the initial beam properties.
        export_phase :
            The type of phase you want to export for your ``FIELD_MAP``.
        flag_cython :
            If the beam calculator involves loading cython field maps.
        kwargs :
            Unused keyword arguments.

        """
        #: How reference phase of |CS| will be initialized.
        self.reference_phase_policy: REFERENCE_PHASE_POLICY_T = (
            reference_phase_policy
        )
        self.flag_cython = flag_cython
        self._export_phase: EXPORT_PHASES_T = export_phase

        if isinstance(default_field_map_folder, str):
            default_field_map_folder = Path(default_field_map_folder)
        self.default_field_map_folder = (
            default_field_map_folder.resolve().absolute()
        )
        self._beam_kwargs = beam_kwargs

        self.simulation_output_factory: SimulationOutputFactory
        self.list_of_elements_factory: ListOfElementsFactory
        self.beam_calc_parameters_factory: (
            ElementBeamCalculatorParametersFactory
        )
        #: Unique ID for this object. Obtained by prepending its order in the
        #: list of |BC| to its class name. Typically:
        #: ``"0_Envelope1D"`` or ``"1_TraceWin"``. Note that this will also
        #: be the name of the directory where results will be saved. Typical
        #: project structure is::
        #:
        #:    YYYY.MM.DD_HHhmm_SSs_MILLIms/
        #:    ├── 000000_ref
        #:    │   ├── 0_Envelope1D/
        #:    │   └── 1_TraceWin/
        #:    ├── 000001
        #:    │   ├── 0_Envelope1D/
        #:    │   └── 1_TraceWin/
        #:    ├── 000002
        #:    │   ├── 0_Envelope1D/
        #:    │   └── 1_TraceWin/
        #:    ├── 000003
        #:    │   ├── 0_Envelope1D/
        #:    │   └── 1_TraceWin/
        #:    └── lightwin.log
        #:
        self.id: str = f"{next(self._ids)}_{self.__class__.__name__}"
        self._set_up_common_factories()
        self._set_up_specific_factories()

    def _set_up_common_factories(self) -> None:
        """Create the factories declared in :meth:`__init__`.

        .. note::
            Was used to set the :class:`.ListOfElementsFactory`. But now, every
            |BC| instantiates it differently, so it is created in
            ``_set_up_specific_factories``.

        .. todo::
            ``default_field_map_folder`` has a wrong default value. Should take
            path to the ``DAT`` file, that is not known at this point. Maybe
            handle this directly in the :class:`.InstructionsFactory` or
            whatever.

        """

    @abstractmethod
    def _set_up_specific_factories(self) -> None:
        """Set up the factories specific to the |BC|."""

    def run(
        self,
        accelerator_id: str,
        elts: ListOfElements,
        update_reference_phase: bool = False,
        optimization_status: OPTIMIZATION_STATUS = "not started",
        **kwargs,
    ) -> SimulationOutput:
        """Perform a simulation with default settings.

        .. todo::
            ``update_reference_phase`` is currently unused, because it is not
            useful once the propagation has been calculated. So... should I
            keep it? Maybe it can be useful in post_optimisation_run_with_this,
            or in scripts to convert the phase between the different
            references, or when I want to save the .dat?

        Parameters
        ----------
        accelerator_id :
            Associated :attr:`.Accelerator.id`. Looks like:
            ``0000001_Solution``.
        elts :
            List of elements in which the beam must be propagated.
        update_reference_phase :
            To change the reference phase of cavities when it is different from
            the one asked in the ``TOML``. To use after the first calculation,
            if :attr:`.BeamCalculator.reference_phase_policy` does not align
            with :attr:`.CavitySettings.reference`.
        optimization_status :
            Current optimization state. Only used by :class:`.TraceWin`, to
            prevent errors during optimization phase.
        kwargs
            Other keyword arguments passed to :meth:`run_with_this`. As for
            now, only used by :class:`.TraceWin`.

        Returns
        -------
            Holds energy, phase, transfer matrices (among others) packed into a
            single object.

        """
        simulation_output = self.run_with_this(
            accelerator_id=accelerator_id,
            set_of_cavity_settings=SetOfCavitySettings.nominal(elts),
            elts=elts,
            optimization_status=optimization_status,
            **kwargs,
        )
        if update_reference_phase:
            if self.reference_phase == "phi_s":
                logger.warning(
                    "Did not check how elts.force_reference_phases_to handles "
                    "synch phase"
                )
            elts.force_reference_phases_to(self.reference_phase)
        return simulation_output

    @abstractmethod
    def run_with_this(
        self,
        accelerator_id: str,
        set_of_cavity_settings: SetOfCavitySettings,
        elts: ListOfElements,
        optimization_status: OPTIMIZATION_STATUS,
        **kwargs,
    ) -> SimulationOutput:
        """Perform a simulation with new cavity settings.

        Calling it with ``set_of_cavity_settings = None`` shall be the same as
        calling the plain ``run`` method.

        Parameters
        ----------
        accelerator_id :
            Associated :attr:`.Accelerator.id`. Looks like:
            ``0000001_Solution``.
        set_of_cavity_settings :
            Holds the norms and phases of the compensating cavities.
        elts :
            List of elements in which the beam should be propagated.
        optimization_status :
            Current optimization state. Only used by :class:`.TraceWin`, to
            prevent errors during optimization phase.
        kwargs :
            Additional kwargs.

        Returns
        -------
            Holds energy, phase, transfer matrices (among others) packed into a
            single object.

        """

    def post_optimisation_run_with_this(
        self,
        accelerator_id: str,
        optimized_cavity_settings: SetOfCavitySettings,
        full_elts: ListOfElements,
        **kwargs,
    ) -> SimulationOutput:
        """Run a simulation a simulation after optimization is over.

        With :class:`.Envelope1D`, it just calls the classic
        :meth:`run_with_this`. But with :class:`.TraceWin`, we need to update
        the ``optimized_cavity_settings`` as running an optimisation run on a
        fraction of the linac is pretty different from running a simulation on
        the whole linac.

        """
        return self.run_with_this(
            accelerator_id=accelerator_id,
            set_of_cavity_settings=optimized_cavity_settings,
            elts=full_elts,
            optimization_status="finished",
            **kwargs,
        )

    @abstractmethod
    def init_solver_parameters(self, accelerator: Accelerator) -> None:
        """Init some |BC| solver parameters."""

    @property
    def reference_phase(self) -> REFERENCE_PHASES_T:
        """Give the reference phase.

        .. todo::
            Handle ``"as_in_original_dat"``.

        """
        assert self.reference_phase_policy in REFERENCE_PHASES, (
            "Different reference phase for each cavity not handled yet."
        )
        return self.reference_phase_policy

    @property
    @abstractmethod
    def is_a_multiparticle_simulation(self) -> bool:
        """Tell if the simulation is a multiparticle simulation."""

    @property
    @abstractmethod
    def is_a_3d_simulation(self) -> bool:
        """Tell if the simulation is in 3D."""

    def compute(
        self,
        accelerator: Accelerator,
        keep_settings: bool = True,
        recompute_reference: bool = True,
        output_time: bool = True,
        ref_simulation_output: SimulationOutput | None = None,
    ) -> SimulationOutput:
        """Wrap full process to compute propagation of beam in accelerator.

        .. todo::
            ``recompute_reference`` should be deprecated right? Its role is
            filled by the pickling.

        Parameters
        ----------
        accelerator :
            Accelerator under study.
        keep_settings :
            If settings/simulation output should be saved.
        recompute_reference :
            If results should be taken from a file instead of recomputing
            everything each time.
        output_time :
            To print in log the time the calculation took.
        ref_simulation_output :
            For calculation of mismatch factors. Skipped by default.

        Returns
        -------
            Object holding simulation results.

        """
        start_time = time.monotonic()

        simulation_output = None
        if accelerator.is_unpickled:
            simulation_output = self._get_already_calculated(accelerator)

        if simulation_output is None:
            simulation_output = self._actual_compute(
                accelerator,
                keep_settings=keep_settings,
                ref_simulation_output=ref_simulation_output,
            )

        end_time = time.monotonic()
        delta_t = datetime.timedelta(seconds=end_time - start_time)
        if output_time:
            logger.info(f"Elapsed time in beam calculation: {delta_t}")

        if not recompute_reference:
            raise NotImplementedError(
                "idea is to take results from file if simulations are too "
                "long. will be easy for tracewin."
            )
        return simulation_output

    def _actual_compute(
        self,
        accelerator: Accelerator,
        keep_settings: bool = True,
        ref_simulation_output: SimulationOutput | None = None,
    ) -> SimulationOutput:
        """Wrap the beam propagation of the accelerator."""
        self.init_solver_parameters(accelerator)

        simulation_output = self.run(
            accelerator_id=accelerator.id, elts=accelerator.elts
        )
        simulation_output.compute_indirect_quantities(
            accelerator.elts, ref_simulation_output
        )
        if keep_settings:
            accelerator.keep(
                simulation_output,
                exported_phase=self._export_phase,
                beam_calculator_id=self.id,
            )
        return simulation_output

    def _get_already_calculated(
        self, accelerator: Accelerator
    ) -> SimulationOutput | None:
        """Get previously calculated object.

        This method should be used when the |A| is an unpickled object.

        .. todo::
            Support when the order of BeamCalculator changed?

        """
        simulation_output = accelerator.simulation_outputs.get(self.id, None)
        if simulation_output is not None:
            logger.info(
                "Skipped calculation of unpickled Accelerator: "
                f"{accelerator.id}"
            )
            return simulation_output

        logger.error(
            f"Pickled Accelerator {accelerator.name} has no SimulationOutput "
            f"calculated with current solver {self.id}. Note that it can "
            "happen if the order of the BeamCalculator is changed, which is a"
            " known bug. Will try to recompute this Accelerator as it was a "
            " not-unpickled object."
        )
        return

    @property
    def cavity_settings_factory(self) -> CavitySettingsFactory:
        """Return the factory with a concise call."""
        _list_elts_factory = self.list_of_elements_factory
        _instruc_factory = _list_elts_factory.instructions_factory
        _element_factory = _instruc_factory.element_factory
        _field_map_factory = _element_factory.field_map_factory
        cavity_settings_factory = _field_map_factory.cavity_settings_factory
        return cavity_settings_factory
