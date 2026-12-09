"""Define a |BC| that will call TraceWin from cmd line.

It inherits from |BC| base class.  It solves the motion of the particles in
envelope or multipart, in 3D. In contrary to :class:`.Envelope1D` solver, it is
not a real solver but an interface with ``TraceWin`` which must be installed on
your machine.

"""

import logging

logger = logging.getLogger(__name__)
import shutil
import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from lightwin.beam_calculation.beam_calculator import BeamCalculator
from lightwin.beam_calculation.simulation_output.simulation_output import (
    SimulationOutput,
)
from lightwin.beam_calculation.tracewin.element_tracewin_parameters_factory import (
    ElementTraceWinParametersFactory,
)
from lightwin.beam_calculation.tracewin.simulation_output_factory import (
    SimulationOutputFactoryTraceWin,
)
from lightwin.core.accelerator.accelerator import Accelerator
from lightwin.core.beam_config import BeamConfig
from lightwin.core.elements.field_maps.field_map import FieldMap
from lightwin.core.list_of_elements.factory import ListOfElementsFactory
from lightwin.core.list_of_elements.list_of_elements import ListOfElements
from lightwin.failures.set_of_cavity_settings import SetOfCavitySettings
from lightwin.tracewin_utils.interface import (
    beam_calculator_to_command,
    failed_cavities_to_command,
    set_of_cavity_settings_to_command,
)
from lightwin.util.typing import (
    EXPORT_PHASES_T,
    OPTIMIZATION_STATUS,
    REFERENCE_PHASE_POLICY_T,
)


class TraceWinException(subprocess.SubprocessError):
    """Specific exception for TraceWin subprocess error."""


class TraceWin(BeamCalculator):
    """Hold a TraceWin beam calculator."""

    def __init__(
        self,
        reference_phase_policy: REFERENCE_PHASE_POLICY_T,
        default_field_map_folder: Path | str,
        beam_kwargs: BeamConfig,
        export_phase: EXPORT_PHASES_T,
        executable: Path,
        ini_path: Path,
        base_kwargs: dict[str, str | int | float | bool | None],
        cal_file: Path | None = None,
        **kwargs: Any,
    ) -> None:
        """Define some other useful methods, init variables.

        .. todo::
           Check ``reference_phase_policy``.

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
        executable :
            Path to the TraceWin executable.
        ini_path :
            Path to the ``INI`` TraceWin file.
        base_kwargs :
            TraceWin optional arguments. Override what is defined in ``INI``,
            but overriden by arguments from |LOE| and |SO|.
        cal_file :
            ``CAL`` file holding TraceWin optimization results. If provided,
            the file will be copied in the directory of the ``DAT``, and be
            renamed so that TraceWin uses it.
        kwargs :
            Keyword arguments passed to :class:`.BeamCalculator`.

        """
        self.executable = executable
        self.ini_path = ini_path.resolve().absolute()
        self.base_kwargs = base_kwargs
        #: ``CAL`` file holding TraceWin optimization results.
        #:
        #: - If set, the file will be copied in the directory of the ``DAT``,
        #:   and be renamed so that TraceWin uses it.
        #: - If set to ``None``, we ensure that TraceWin will not pick-up any
        #:   ``CAL``.
        self.cal_file = cal_file
        self._beam_kwargs = beam_kwargs

        self._filename = (
            Path("partran1.out")
            if self.is_a_multiparticle_simulation
            else Path("tracewin.out")
        )
        super().__init__(
            reference_phase_policy=reference_phase_policy,
            default_field_map_folder=default_field_map_folder,
            beam_kwargs=beam_kwargs,
            export_phase=export_phase,
            **kwargs,
        )

        self.path_cal: Path
        self._tracewin_command: list[str] | None = None

        if reference_phase_policy != "phi_0_rel":
            logger.warning(
                f"{reference_phase_policy = } on TraceWin may be bugged. "
                "Prefer 'phi_0_abs'."
            )

    def _set_up_specific_factories(self) -> None:
        """Set up the factories specific to the |BC|.

        This method is called in the :meth:`.BeamCalculator.__init__`, hence it
        is called only in the base |BC|.

        """
        self.beam_calc_parameters_factory = ElementTraceWinParametersFactory()
        self.list_of_elements_factory = ListOfElementsFactory(
            self.is_a_3d_simulation,
            self.is_a_multiparticle_simulation,
            default_field_map_folder=self.default_field_map_folder,
            load_fields=True,
            beam_kwargs=self._beam_kwargs,
            field_maps_in_3d=False,  # not implemented anyway
            load_cython_field_maps=False,
            elements_to_dump=(),
        )

        self.simulation_output_factory = SimulationOutputFactoryTraceWin(
            is_multipart=self.is_a_multiparticle_simulation,
            beam_calculator_id=self.id,
            beam_kwargs=self._beam_kwargs,
            filename=self._filename,
            beam_calc_parameters_factory=self.beam_calc_parameters_factory,
        )

    def _tracewin_base_command(
        self, accelerator_path: Path, **kwargs
    ) -> tuple[list[str], Path]:
        """Define the 'base' command for TraceWin.

        This part of the command is the same for every |LOE| and every |F|. It
        sets the TraceWin executable, the ``INI`` file.  It also defines
        ``base_kwargs``, which should be the same for every calculation.
        Finally, it sets ``path_cal``. But this path is more |LOE| dependent...
        ``Accelerator.accelerator_path`` + ``self.id`` (+
        ``fault_optimisation_tmp_folder``)

        """
        kwargs = kwargs.copy()
        for key, val in self.base_kwargs.items():
            if key not in kwargs:
                kwargs[key] = val

        path_cal = accelerator_path / self.id
        if not path_cal.is_dir():
            path_cal.mkdir()

        _tracewin_command = beam_calculator_to_command(
            self.executable, self.ini_path, path_cal, **kwargs
        )
        return _tracewin_command, path_cal

    def _tracewin_full_command(
        self,
        elts: ListOfElements,
        set_of_cavity_settings: SetOfCavitySettings | None,
        **kwargs,
    ) -> tuple[list[str], Path]:
        """Set the full TraceWin command.

        It contains the 'base' command, which includes every argument that is
        common to every calculation with this |BC|: path to ``INI`` file, to
        executable...

        It contains the |LOE| command: path to the ``DAT`` file, initial energy
        and beam properties.

        It can contain some :class:`.SetOfCavitySettings` commands: ``ele``
        arguments to modify some cavities tuning.

        """
        accelerator_path = elts.files_info["accelerator_path"]
        command, path_cal = self._tracewin_base_command(
            accelerator_path, **kwargs
        )
        command.extend(elts.tracewin_command)
        if set_of_cavity_settings is None:
            return command, path_cal

        command.extend(
            set_of_cavity_settings_to_command(
                set_of_cavity_settings,
                phi_bunch_first_element=elts.input_particle.phi_abs,
                idx_first_element=elts[0].idx["elt_idx"],
            )
        )
        command.extend(
            failed_cavities_to_command(
                elts.l_cav, idx_first_element=elts[0].idx["elt_idx"]
            )
        )
        return command, path_cal

    # TODO what is specific_kwargs for? I should just have a function
    # set_of_cavity_settings_to_kwargs
    def run(
        self,
        accelerator_id: str,
        elts: ListOfElements,
        update_reference_phase: bool = False,
        optimization_status: OPTIMIZATION_STATUS = "not started",
        **specific_kwargs,
    ) -> SimulationOutput:
        """Run TraceWin.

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
            Describe the current status of optimization.
        specific_kwargs :
            ``TraceWin`` optional arguments. Overrides what is defined in
            ``base_kwargs`` and ``INI``.

        Returns
        -------
            Holds energy, phase, transfer matrices (among others) packed into a
            single object.

        """
        return super().run(
            accelerator_id=accelerator_id,
            elts=elts,
            update_reference_phase=update_reference_phase,
            optimization_status=optimization_status,
            **specific_kwargs,
        )

    def run_with_this(
        self,
        accelerator_id: str,
        set_of_cavity_settings: SetOfCavitySettings | None,
        elts: ListOfElements,
        optimization_status: OPTIMIZATION_STATUS,
        **kwargs,
    ) -> SimulationOutput:
        """Perform a simulation with new cavity settings.

        Calling it with ``set_of_cavity_settings = None`` is the same as
        calling the plain :func:`run` method.

        Parameters
        ----------
        accelerator_id :
            Associated :attr:`.Accelerator.id`. Looks like:
            ``0000001_Solution``.
        set_of_cavity_settings :
            The new cavity settings to try. If it is None, then the cavity
            settings are taken from the FieldMap objects.
        elts :
            List of elements in which the beam should be propagated.
        optimization_status :
            Current optimization state, to prevent errors interrupting
            simulation during optimization phases.
        kwargs :
            Keyword arguments passed down to :meth:`_tracewin_full_command`.

        Returns
        -------
            Holds energy, phase, transfer matrices (among others) packed into a
            single object.

        """
        if set_of_cavity_settings is None:
            set_of_cavity_settings = SetOfCavitySettings({})
        if kwargs not in (None, {}):
            logger.critical(f"{kwargs = }: deprecated.")

        command, path_cal = self._tracewin_full_command(
            elts, set_of_cavity_settings, **(kwargs or {})
        )
        is_not_a_fit = optimization_status != "in progress"

        command_failed = False
        try:
            _run_in_bash(command, output_command=is_not_a_fit)
        except subprocess.CalledProcessError as e:
            logger.warning(
                f"TraceWin exited with return code {e.returncode}.\n"
                f"stderr:\n{e.stderr.decode()}\n"
                f"stdout:\n{e.stdout.decode()}"
            )
            command_failed = True

        simulation_output = self.simulation_output_factory.create(
            accelerator_id=accelerator_id,
            elts=elts,
            path_cal=path_cal,
            command_failed=command_failed,
            set_of_cavity_settings=set_of_cavity_settings,
        )
        self._post_treat_cavity_setttings(
            set_of_cavity_settings,
            elts.cavities(superposed="remove"),
            simulation_output,
        )
        return simulation_output

    def post_optimisation_run_with_this(
        self,
        accelerator_id: str,
        optimized_cavity_settings: SetOfCavitySettings,
        full_elts: ListOfElements,
        **specific_kwargs,
    ) -> SimulationOutput:
        """Run TraceWin with optimized cavity settings.

        After the optimisation, we want to re-run TraceWin with the new
        settings. However, we need to tell it that the linac is bigger than
        during the optimisation. Concretely, it means:

        * Rephasing the cavities in the compensation zone.
        * Updating the ``index`` ``n`` of the cavities in the ``ele[n][v]``
          command.

        Note that at this point, the ``DAT`` has not been updated yet.

        Parameters
        ----------
        accelerator_id :
            Associated :attr:`.Accelerator.id`. Looks like:
            ``0000001_Solution``.
        optimized_cavity_settings :
            Optimized parameters.
        full_elts :
            Contains the full linac.
        specific_kwargs :
            Keyword arguments passed to :meth:`.run_with_this`.

        Returns
        -------
            Object holding simulation results.

        """
        optimized_cavity_settings.re_set_elements_index_to_absolute_value()

        # patch: to have the new settings saved in the .dat, we incorporate
        # new cavity settings now
        # for cavity in full_elts.l_cav:
        #     if cavity not in optimized_cavity_settings:
        #         continue
        #     cavity.cavity_settings = optimized_cavity_settings[cavity]

        # full_elts.store_settings_in_dat(
        #     full_elts.files_info["dat_file"], which_phase=self.reference_phase
        # )

        simulation_output = self.run_with_this(
            accelerator_id=accelerator_id,
            set_of_cavity_settings=optimized_cavity_settings,
            elts=full_elts,
            optimization_status="finished",
            **specific_kwargs,
        )
        return simulation_output

    def init_solver_parameters(self, accelerator: Accelerator) -> None:
        """Prepare TraceWin bash arguments.

        In particular:

        1. Set the ``path_cal`` variable, defining where to store results.
        2. Set the ``_tracewin_command`` attribute to None, as it must be
           updated when ``path_cal`` changes.
        3. If :attr:`cal_file` is set, copy this file in the same directory as
           the ``DAT`` so that TraceWin can pick it up.

        .. note::
            In contrary to :class:`.Envelope1D` and :class:`.Envelope3D`, this
            routine does not set parameters for the |BC|. As a matter of a
            fact, TraceWin is a standalone code and does not need out solver
            parameters. However, if we want to save the meshing used by
            TraceWin, we will have to use the
            :class:`.ElementTraceWinParametersFactory` later.

        """
        self.path_cal = Path(accelerator.get("accelerator_path"), self.id)

        if not self.path_cal.is_dir():
            self.path_cal.mkdir()

        self._tracewin_command = None

        tracewin_cal = self.cal_filepath_picked_up_by_tw(accelerator)

        if self.cal_file is None:
            if not tracewin_cal.is_file():
                return

            backup_cal = tracewin_cal.with_suffix(".cal.bak")
            logger.warning(
                "TraceWin would pick-up a `CAL` file, but this solver's "
                "`cal_file` attribute is `None`, suggesting that no `CAL` "
                f"should be used. We rename it.\n{tracewin_cal = }\n "
                f"renamed: {backup_cal = }\nYou can set `self.cal_file` to "
                "`self.cal_filepath_picked_up_by_tw(accelerator)` if you want "
                "to use the pre-existing `CAL`."
            )
            shutil.move(tracewin_cal, backup_cal)
            return

        shutil.copy(self.cal_file, tracewin_cal)
        logger.info(
            f"Copied\n{self.cal_file = }\nto\n{tracewin_cal}\nIt should be "
            "picked up by TraceWin."
        )

    def cal_filepath_picked_up_by_tw(self, accelerator: Accelerator) -> Path:
        """Infer the ``CAL`` that will/would be used by TraceWin.

        This is a ``CAL`` file with the same name as the input ``DAT``, in the
        same folder.

        """
        dat_file = accelerator.dat_filepath(beam_calculator_id=None)
        return dat_file.with_suffix(".cal")

    def force_new_optimization(self) -> None:
        """Forbid TraceWin from using a pre-existing ``CAL`` file.

        Concretely, set :attr:`.cal_file` to ``None``.

        """
        if self.cal_file is None:
            logger.info("TraceWin will already create a new ``CAL``.")
            return
        logger.info(
            "TraceWin will perform an optimization if DIAG/ADJUST commands are"
            " present."
        )
        self.cal_file = None

    @property
    def is_a_multiparticle_simulation(self) -> bool:
        """Tell if you should buy Bitcoins now or wait a few months."""
        if "partran" in self.base_kwargs:
            return self.base_kwargs["partran"] == 1
        return Path(self.path_cal, "partran1.out").is_file()

    @property
    def is_a_3d_simulation(self) -> bool:
        """Tell if the simulation is in 3D."""
        return True

    def _post_treat_cavity_setttings(
        self,
        set_of_cavity_settings: SetOfCavitySettings | None,
        cavities: Sequence[FieldMap],
        simulation_output: SimulationOutput,
    ) -> None:
        """Store cavity settings in the appropriate |CS|.

        .. note::
           When we are under a fitting process, *i.e.* when
           ``set_of_cavity_settings`` is not ``None``, we update the
           |CS| in the ``set_of_cavity_settings``, not the
           ones in :attr:`.FieldMap.cavity_settings`.

        """
        cav_params = simulation_output.cav_params
        v_cavs = cav_params["v_cav_mv"]
        phi_ss = cav_params["phi_s"]

        for cavity in cavities:
            if set_of_cavity_settings is None:
                # Any cavity during a "normal" run
                settings = cavity.cavity_settings
            elif cavity in set_of_cavity_settings:
                # Compensating cavity during a fit
                settings = set_of_cavity_settings[cavity]
            else:
                # Non-compensating cavity during a fit
                continue

            phi_bunch = simulation_output.get(
                "phi_abs", elt=cavity, pos="in", to_deg=False, to_numpy=False
            )
            idx = simulation_output.element_to_index(
                elt=cavity, return_elt_idx=True
            )
            v_cav_mv = v_cavs[idx]
            assert isinstance(v_cav_mv, float)
            phi_s = phi_ss[idx]
            assert isinstance(phi_s, float)

            settings.phi_bunch = phi_bunch
            settings.phi_s = phi_s
            settings.v_cav_mv = v_cav_mv


# =============================================================================
# Bash
# =============================================================================
def _run_in_bash(command: Sequence[str], output_command: bool = True) -> None:
    """Run given command in bash.

    Parameters
    ----------
    command :
        The command to run.
    output_command :
        If the command should be logged.


    Returns
    -------
    bool
        True if the process failed (non-zero return code), False otherwise.

    """
    if output_command:
        logger.info(
            f"Running command with arguments:\n\t{'\n\t'.join(command)}\n"
            f"In case of error, copy-paste the command:\n{' '.join(command)}"
        )

    subprocess.run(command, capture_output=True, check=True)
