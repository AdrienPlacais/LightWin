"""Define a class to easily generate the |SO|."""

import logging

logger = logging.getLogger(__name__)
import math
from abc import ABCMeta
from functools import partial
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

import lightwin.physics.converters as convert
from lightwin.beam_calculation.simulation_output.factory import (
    SimulationOutputFactory,
)
from lightwin.beam_calculation.simulation_output.simulation_output import (
    SimulationOutput,
)
from lightwin.beam_calculation.tracewin.beam_parameters_factory import (
    BeamParametersFactoryTraceWin,
)
from lightwin.beam_calculation.tracewin.element_tracewin_parameters_factory import (
    ElementTraceWinParametersFactory,
)
from lightwin.beam_calculation.tracewin.transfer_matrix_factory import (
    TransferMatrixFactoryTraceWin,
)
from lightwin.constants import c
from lightwin.core.beam_config import BeamConfig
from lightwin.core.list_of_elements.list_of_elements import ListOfElements
from lightwin.core.particle import ParticleFullTrajectory, ParticleInitialState
from lightwin.failures.set_of_cavity_settings import SetOfCavitySettings
from lightwin.util.typing import CavParams


# =============================================================================
# Main `results` dictionary
# =============================================================================
def _0_to_NaN(data: NDArray) -> NDArray:
    """Replace 0 by np.nan in given array."""
    data[np.where(data == 0.0)] = np.nan
    return data


def _remove_invalid_values(results: dict[str, NDArray]) -> dict[str, NDArray]:
    """Remove invalid values that appear when ``exception`` is True."""
    results["SizeX"] = _0_to_NaN(results["SizeX"])
    results["SizeY"] = _0_to_NaN(results["SizeY"])
    results["SizeZ"] = _0_to_NaN(results["SizeZ"])
    return results


def _load_results_generic(
    filename: Path, path_cal: Path
) -> dict[str, NDArray]:
    """Load the TraceWin results.

    This function is not called directly. Instead, every instance of
    :class:`.TraceWin` object has a `load_results` method which calls this
    function with a default ``filename`` argument.
    The value of ``filename`` depends on the TraceWin simulation that was run:
    multiparticle or envelope.

    Parameters
    ----------
    filename :
        Results file produced by TraceWin.
    path_cal :
        Folder where the results file is located.

    Returns
    -------
        Dictionary containing the raw outputs from TraceWin.

    """
    f_p = Path(path_cal, filename)

    n_lines_header = 9
    results = {}

    with open(f_p, encoding="utf-8") as file:
        for i, line in enumerate(file):
            if i == 1:
                __mc2, freq, __z, __i, __npart = line.strip().split()
            if i == n_lines_header:
                headers = line.strip().split()
                break
    results["freq"] = float(freq)

    out = np.loadtxt(f_p, skiprows=n_lines_header)
    for i, key in enumerate(headers):
        results[key] = out[:, i]
        logger.debug(f"successfully loaded {f_p}")
    return results


def _set_energy_related_results(
    results: dict[str, NDArray], **beam_kwargs: float | NDArray
) -> dict[str, NDArray]:
    """Compute the energy from ``gama-1`` column.

    Parameters
    ----------
    results :
        Dictionary holding the TraceWin results.
    beam_kwargs :
        Holds beam constants such as ``q_over_m`` or ``e_rest``.

    Returns
    -------
        Same as input, but with ``gamma``, ``w_kin``, ``beta`` keys defined.

    """
    results["gamma"] = 1.0 + results["gama-1"]
    results["w_kin"] = convert.energy(
        results["gamma"], "gamma to kin", **beam_kwargs
    )
    results["beta"] = convert.energy(
        results["w_kin"], "kin to beta", **beam_kwargs
    )
    return results


def _set_phase_related_results(
    results: dict[str, NDArray], z_in: float, phi_in: float
) -> dict[str, NDArray]:
    """Compute the phases, pos, frequencies.

    Also shift position and phase if |LOE| under study does not start at the
    beginning of the linac.

    TraceWin always starts with ``z=0`` and ``phi_abs=0``, even when we are not
    at the beginning of the linac (sub ``DAT``).

    Parameters
    ----------
    results :
        Dictionary holding the TraceWin results.
    z_in :
        Absolute position in the linac of the beginning of the linac portion
        under study (can be 0.).
    phi_in :
        Absolute phase of the synch particle at the beginning of the linac
        portion under study (can be 0.).

    Returns
    -------
        Same as input, but with ``lambda`` and ``phi_abs`` keys defined.
        ``phi_abs`` and ``z(m)`` keys are modified in order to be null the
        beginning of the linac (not at the beginning of the |LOE| under
        study!).

    """
    results["z(m)"] += z_in
    results["lambda"] = c / results["freq"] * 1e-6

    omega = 2.0 * np.pi * results["freq"] * 1e6
    delta_z = np.diff(results["z(m)"])
    beta = 0.5 * (results["beta"][1:] + results["beta"][:-1])
    delta_phi = omega * delta_z / (beta * c)

    num = results["beta"].shape[0]
    phi_abs = np.full((num), phi_in)
    for i in range(num - 1):
        phi_abs[i + 1] = phi_abs[i] + delta_phi[i]
    results["phi_abs"] = phi_abs

    return results


# =============================================================================
# Handle errors
# =============================================================================
def _remove_incomplete_line(filepath: Path) -> None:
    """Remove incomplete line from ``OUT`` file.

    .. todo::
        fix possible unbound error for ``n_columns``.

    """
    n_lines_header = 9
    i_last_valid = -1
    with open(filepath, encoding="utf-8") as file:
        lines = file.readlines()
    for i, line in enumerate(lines):
        if i < n_lines_header:
            continue

        if i == n_lines_header:
            n_columns = len(line.split())

        if len(line.split()) != n_columns:
            i_last_valid = i
            break

    if i_last_valid == -1:
        return
    logger.warning(
        f"Not enough columns in `OUT` after line {i_last_valid}. "
        "Removing all lines after this one..."
    )
    with open(filepath, "w", encoding="utf-8") as file:
        for i, line in enumerate(lines):
            if i >= i_last_valid:
                break
            file.write(line)


def _add_dummy_data(filepath: Path, elts: ListOfElements) -> None:
    """Add dummy data at the end of the ``OUT`` to reach end of linac.

    We also round the column 'z', to avoid a too big mismatch between the z
    column and what we should have.

    .. todo::
        another possibly unbound error to handle

    """
    with open(filepath, "r+", encoding="utf-8") as file:
        for line in file:
            pass
        last_idx_in_file = int(line.split()[0])
        last_element_in_file = elts[last_idx_in_file - 1]

        if last_element_in_file is not elts[-1]:
            logger.warning(
                "Incomplete `OUT` file. Trying to complete with dummy data..."
            )
            elts_to_add = elts[last_idx_in_file:]
            last_pos = np.round(float(line.split()[1]), 4)
            for i, elt in enumerate(elts_to_add, start=last_idx_in_file + 1):
                last_pos += elt.get("length_m", to_numpy=False)
                new_line = line.split()
                new_line[0] = str(i)
                new_line[1] = str(last_pos)
                new_line = " ".join(new_line) + "\n"
                file.write(new_line)


# =============================================================================
# Cavity parameters
# =============================================================================
def _load_parameters_of_cavities(
    path_cal: Path, filename: Path
) -> dict[str, NDArray[np.float64]]:
    """Get the cavity parameters calculated by TraceWin.

    Parameters
    ----------
    path_cal :
        Path to the folder where the cavity parameters file is stored.
    filename :
        The name of the cavity parameters file produced by TraceWin, generally
        ``Cav_set_point_res.dat``.

    Returns
    -------
        Contains the cavity parameters. The keys should be:

        - ``"Cav#"``
        - ``"SyncPhase_Ref[°]"``
        - ``"SyncPhase[°]"``
        - ``"Voltage_ref[MV]"``
        - ``"Voltage[MV]"``
        - ``"RF_phase[°]"``

    """
    f_p = Path(path_cal, filename)
    n_lines_header = 1

    headers = None
    with open(f_p, encoding="utf-8") as file:
        for i, line in enumerate(file):
            if i == n_lines_header - 1:
                headers = line.strip().split()
                break
    assert headers is not None, (
        "There was an error trying to read the cavity parameters file produced"
        f" by TraceWin: {f_p}, no header was found"
    )

    out = np.loadtxt(f_p, skiprows=n_lines_header)
    parameters = {key: out[:, i] for i, key in enumerate(headers)}
    logger.debug(f"successfully loaded {f_p}")
    return parameters


def _uniformize_parameters_of_cavities(
    parameters: dict[str, NDArray], n_elts: int
) -> CavParams:
    """Transform the dict so we have consistent format with other solvers."""
    cavity_numbers = parameters["Cav#"].astype(int)
    v_cav: list[float | None] = []
    phi_s: list[float | None] = []
    phi_0: list[float | None] = []
    cavity_idx = 0
    for elt_idx in range(1, n_elts + 1):
        if elt_idx not in cavity_numbers:
            v_cav.append(None)
            phi_s.append(None)
            phi_0.append(None)
            continue

        v_cav.append(float(parameters["Voltage[MV]"][cavity_idx]))
        phi_s.append(math.radians(parameters["SyncPhase[°]"][cavity_idx]))
        phi_0.append(math.radians(parameters["RF_phase[°]"][cavity_idx]))

        cavity_idx += 1

    return {"v_cav_mv": v_cav, "phi_s": phi_s, "phi_0": phi_0}


class SimulationOutputFactoryTraceWin(SimulationOutputFactory):
    """A class for creating simulation outputs for :class:`.TraceWin`."""

    _is_3d = True

    def __init__(
        self,
        is_multipart: bool,
        beam_calculator_id: str,
        beam_kwargs: BeamConfig,
        filename: Path,
        beam_calc_parameters_factory: ElementTraceWinParametersFactory,
    ) -> None:
        """Instantiate object."""
        super().__init__(
            is_multipart=is_multipart,
            beam_calculator_id=beam_calculator_id,
            beam_kwargs=beam_kwargs,
        )
        self._filename = filename
        self.beam_calc_parameters_factory = beam_calc_parameters_factory

        self.load_results = partial(
            _load_results_generic, filename=self._filename
        )

    @property
    def _transfer_matrix_factory_class(self) -> ABCMeta:
        """Give the **class** of the transfer matrix factory."""
        return TransferMatrixFactoryTraceWin

    @property
    def _beam_parameters_factory_class(self) -> ABCMeta:
        """Give the **class** of the beam parameters factory."""
        return BeamParametersFactoryTraceWin

    def create(
        self,
        accelerator_id: str,
        elts: ListOfElements,
        path_cal: Path,
        command_failed: bool,
        set_of_cavity_settings: SetOfCavitySettings,
    ) -> SimulationOutput:
        """Create an object holding all relatable simulation results.

        Parameters
        ----------
        accelerator_id :
            Associated :attr:`.Accelerator.id`. Looks like:
            ``0000001_Solution``.
        elts :
            Contains all elements or only a fraction or all the elements.
        path_cal :
            Path to results folder.
        command_failed :
            Indicates if the run was unsuccessful or not.
        set_of_cavity_settings :
            Cavity settings used to produce this simulation.

        Returns
        -------
            Holds all relatable data in a consistent way between the different
            |BC| objects.

        """
        if command_failed:
            filepath = Path(path_cal, self._filename)
            if not filepath.is_file():
                return self._dummy_simulation_output(
                    accelerator_id, elts, set_of_cavity_settings
                )
            _remove_incomplete_line(filepath)
            _add_dummy_data(filepath, elts)

        results = self._create_main_results_dictionary(
            path_cal, elts.input_particle
        )

        if command_failed:
            results = _remove_invalid_values(results)

        self._save_tracewin_meshing_in_elements(
            elts, results["##"], results["z(m)"]
        )

        synch_trajectory = ParticleFullTrajectory(
            w_kin=results["w_kin"],
            phi_abs=results["phi_abs"],
            synchronous=True,
            beam=self._beam_kwargs,
        )

        cav_params = self._get_cav_params(path_cal, len(elts))

        element_to_index = elts.generate_element_to_index_func(
            self._beam_calculator_id
        )

        transfer_matrix = self.transfer_matrix_factory.run(
            elts.tm_cumul_in, path_cal, element_to_index
        )

        z_abs = results["z(m)"]
        gamma_kin = synch_trajectory.get("gamma")
        beam_parameters = self.beam_parameters_factory.factory_method(
            z_abs, gamma_kin, results, element_to_index
        )

        simulation_output = SimulationOutput(
            accelerator_id=accelerator_id,
            beam_calculator_id=self._beam_calculator_id,
            elts=elts,
            is_multiparticle=hasattr(beam_parameters, "phiw99"),
            is_3d=True,
            z_abs=results["z(m)"],
            synch_trajectory=synch_trajectory,
            cav_params=cav_params,
            beam_parameters=beam_parameters,
            element_to_index=element_to_index,
            transfer_matrix=transfer_matrix,
            set_of_cavity_settings=set_of_cavity_settings,
            pow_lost=results["Powlost"],
        )
        return simulation_output

    def _create_main_results_dictionary(
        self, path_cal: Path, input_particle: ParticleInitialState
    ) -> dict[str, NDArray]:
        """Load the TraceWin results, compute common interest quantities."""
        results = self.load_results(path_cal=path_cal)
        results = _set_energy_related_results(results, **self._beam_kwargs)
        results = _set_phase_related_results(
            results, z_in=input_particle.z_in, phi_in=input_particle.phi_abs
        )
        return results

    # TODO FIXME
    def _save_tracewin_meshing_in_elements(
        self, elts: ListOfElements, elt_numbers: np.ndarray, z_abs: np.ndarray
    ) -> None:
        """Take output files to determine where are evaluated ``w_kin``..."""
        elt_numbers = elt_numbers.astype(int)

        for elt_number, elt in enumerate(elts, start=1):
            elt_mesh_indexes = np.where(elt_numbers == elt_number)[0]
            s_in = elt_mesh_indexes[0] - 1
            s_out = elt_mesh_indexes[-1]
            z_element = z_abs[s_in : s_out + 1]

            elt.beam_calc_param[self._beam_calculator_id] = (
                self.beam_calc_parameters_factory.run(
                    elt, z_element, s_in, s_out
                )
            )

    def _get_cav_params(
        self,
        path_cal: Path,
        n_elts: int,
        filename: Path = Path("Cav_set_point_res.dat"),
    ) -> CavParams:
        """Load and format a dict containing v_cav and phi_s.

        It has the same format as :class:`.Envelope1D` solver format.

        Parameters
        ----------
        path_cal :
            Path to the folder where the cavity parameters file is stored.
        n_elts :
            Number of elements under study.
        filename :
            The name of the cavity parameters file produced by TraceWin. The
            default is ``Path('Cav_set_point_res.dat')``.

        Returns
        -------
            Contains the cavity parameters. Keys are ``"v_cav_mv"``,
            ``"phi_s"``, ``"phi_0"``.

        """
        parameters = _load_parameters_of_cavities(path_cal, filename)
        parameters = _uniformize_parameters_of_cavities(parameters, n_elts)
        return parameters

    def _dummy_simulation_output(
        self,
        accelerator_id: str,
        elts: ListOfElements,
        set_of_cavity_settings: SetOfCavitySettings,
    ) -> SimulationOutput:
        """Create a NaN-filled SimulationOutput when TraceWin left no file."""
        logger.warning(
            "TraceWin produced no output file. Returning a NaN-filled "
            "SimulationOutput."
        )
        n = len(elts) + 1
        nan_arr = np.full(n, np.nan)
        for s, elt in enumerate(elts):
            elt.beam_calc_param[self._beam_calculator_id] = (
                self.beam_calc_parameters_factory.run(
                    elt, np.array([0.0]), s_in=s, s_out=s
                )
            )
        element_to_index = elts.generate_element_to_index_func(
            self._beam_calculator_id
        )
        synch_trajectory = ParticleFullTrajectory(
            w_kin=nan_arr,
            phi_abs=nan_arr,
            synchronous=True,
            beam=self._beam_kwargs,
        )
        cav_params: CavParams = {
            "acceptance_energy": [0.0] * len(elts),
            "acceptance_phi": [0.0] * len(elts),
            "phi_0": [0.0] * len(elts),
            "phi_s": [0.0] * len(elts),
            "v_cav_mv": [0.0] * len(elts),
        }
        transfer_matrix = self.transfer_matrix_factory.run_dummy(
            elts.tm_cumul_in, len(elts), element_to_index
        )
        beam_parameters = self.beam_parameters_factory.factory_method_dummy(
            nan_arr, nan_arr, element_to_index
        )
        return SimulationOutput(
            accelerator_id=accelerator_id,
            beam_calculator_id=self._beam_calculator_id,
            elts=elts,
            is_multiparticle=self._is_multipart,
            is_3d=True,
            z_abs=np.zeros(n),
            synch_trajectory=synch_trajectory,
            cav_params=cav_params,
            beam_parameters=beam_parameters,
            element_to_index=element_to_index,
            transfer_matrix=transfer_matrix,
            set_of_cavity_settings=set_of_cavity_settings,
            pow_lost=nan_arr,
        )
