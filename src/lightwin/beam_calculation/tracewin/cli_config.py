"""Define the arguments forwarded to the TraceWin command line.

Generated once from the former ``_PURE_TRACEWIN_CONFIG``; edit by hand.

"""

from pathlib import Path
from typing import Literal

from pydantic import Field

from lightwin.config.base import Table, TomlFile


class TraceWinCli(Table):
    """Arguments forwarded to the TraceWin command line.

    ``None`` means that the argument is not passed to TraceWin.

    """

    algo: int | None = None
    """Optimization using algorithm (0: Owner, 1: Simplex, 2: Diff.

    evo.)

    """

    alpx1: float | None = None
    """Input twiss parameter alpXX’ of main beam."""

    alpx2: float | None = None
    """Input twiss parameter alpXX’ of second beam."""

    alpy1: float | None = None
    """Input twiss parameter alpYY’ of main beam."""

    alpy2: float | None = None
    """Input twiss parameter alpYY’ of second beam."""

    alpz1: float | None = None
    """Input twiss parameter alpZZ’ of main beam."""

    alpz2: float | None = None
    """Input twiss parameter alpZZ’ of second beam."""

    betx1: float | None = None
    """Input twiss parameter betXX’ of main beam."""

    betx2: float | None = None
    """Input twiss parameter betXX’ of second beam."""

    bety1: float | None = None
    """Input twiss parameter betYY’ of main beam."""

    bety2: float | None = None
    """Input twiss parameter betYY’ of second beam."""

    betz1: float | None = None
    """Input twiss parameter betZZ’ of main beam."""

    betz2: float | None = None
    """Input twiss parameter betZZ’ of second beam."""

    cancel_matching: bool | None = None
    """Cancel all matching procedure (Envelope)"""

    cancel_matchingP: bool | None = None
    """Cancel all matching procedure (Tracking)"""

    charge1: float | None = None
    """Input particle charge state of main beam."""

    charge2: float | None = None
    """Input particle charge state of second beam."""

    current1: float | None = None
    """Input beam current (mA) of main beam."""

    current2: float | None = None
    """Input beam current (mA) of second beam."""

    dst_file1: TomlFile | None = None
    """Full name Input dst of main beam (*)"""

    dst_file2: TomlFile | None = None
    """Full name Input dst of second beam (*)"""

    duty1: float | None = None
    """Duty cycle of main beam."""

    duty2: float | None = None
    """Duty cycle of second beam."""

    dw1: float | None = None
    """Input Dw of main beam."""

    dw2: float | None = None
    """Input Dw of second beam."""

    eln1: float | None = None
    """Input ZZ’ emittance (mm.mrad) of main beam."""

    eln2: float | None = None
    """Input ZZ’ emittance (mm.mrad) of second beam."""

    emit_e_limit: float | None = None
    """Particle is excluded form emit.

    calculation if abs(W-Ws)/ Ws > emit_e_limit

    """

    emit_p_limit: float | None = None
    """Particle is excluded form emit.

    calculation if abs(Ф- Фs) > emit_p_limit

    """

    energy1: float | None = None
    """Input kinetic energy (MeV) of main beam."""

    energy2: float | None = None
    """Input kinetic energy (MeV) of second beam."""

    etnx1: float | None = None
    """Input XX’ emittance (mm.mrad) of main beam."""

    etnx2: float | None = None
    """Input XX’ emittance (mm.mrad) of second beam."""

    etny1: float | None = None
    """Input YY’ emittance (mm.mrad) of main beam."""

    etny2: float | None = None
    """Input YY’ emittance (mm.mrad) of second beam."""

    freq1: float | None = None
    """Input beam frequency (MHz) of main beam."""

    freq2: float | None = None
    """Input beam frequency (MHz) of second beam."""

    hide: bool = True
    """Hide the GUI, or cancel console output (no parameter)."""

    input_dist_type: int | None = Field(default=None, ge=1, le=5)
    """Input distribution type from 1 to 5, see GUI menu."""

    long_dist_mask: int | None = Field(default=None, ge=1, le=7)
    """Mask of the longitudinal input distribution from 1 to 7, see GUI
    menu."""

    lost_e_limit: float | None = None
    """Particle is lost if abs(W-Ws) > lost_e_limit."""

    lost_p_limit: float | None = None
    """Particle is lost if abs(Ф- Ф s) > lost_p_limit."""

    mass1: float | None = None
    """Input beam mass (eV) of main beam."""

    mass2: float | None = None
    """Input beam mass (eV) of second beam."""

    nbr_part1: int | None = None
    """Number of particle of main beam."""

    nbr_part2: int | None = None
    """Number of particle of second beam."""

    nbr_thread: int | None = None
    """Set the max.

    number of core/thread used

    """

    partran: bool | Literal[0, 1] | None = None
    """To activate/deactivate partran tracking."""

    part_step: int | None = None
    """Partran calculation step per meter (per beta.lambda if < 0)"""

    picnic_2d: bool | None = None
    """Space-charge routine is defined as picnic2D."""

    picnic_3d: bool | None = None
    """Space-charge routine is defined as picnic3D."""

    picnic_r_mesh: float | None = None
    """R mesh of picnic 2D."""

    picnic_xy_mesh: float | None = None
    """X&Y mesh of picnic 3D."""

    picnic_z_mesh: float | None = None
    """Z mesh of picnic 3D."""

    picnir_z_mesh: float | None = None
    """Z mesh of picnir 2D."""

    random_seed: int | None = None
    """Set the random seed."""

    spreadw1: float | None = None
    """Input spread energy for CW beam of main beam."""

    spreadw2: float | None = None
    """Input spread energy for CW beam of second beam."""

    synoptic_file: Path | None = None
    """Save the geometric layout at (entrance (=1), middle (=2), exit (=3) of
    elements.

    (See “Synoptic” tools for file name).

    """

    tab_file: Path | None = None
    """Save to file the data sheet at the end of calcul (by default in
    calculation directory)."""

    toutatis: bool | Literal[0, 1] | None = None
    """Force or avoid Toutatis simulation (1 / 0)"""

    trans_dist_mask: int | None = Field(default=None, ge=1, le=7)
    """Mask of the transverse input distribution from 1 to 7, see GUI menu."""

    use_dst_file: bool | None = None
    """Dst file is used as input beam distribution."""

    vfac: float | None = None
    """Change RFQ Ucav (ex : “vfac 0.5”, half reduce of Ucav)"""

    x1: float | None = None
    """Input X position of main beam."""

    x2: float | None = None
    """Input X position of second beam."""

    xp1: float | None = None
    """Input X angle of main beam."""

    xp2: float | None = None
    """Input X angle of second beam."""

    y1: float | None = None
    """Input Y position of main beam."""

    y2: float | None = None
    """Input Y position of second beam."""

    yp1: float | None = None
    """Input Y angle of main beam."""

    yp2: float | None = None
    """Input Y angle of second beam."""

    z1: float | None = None
    """Input Z position of main beam."""

    z2: float | None = None
    """Input Z position of second beam."""

    zp1: float | None = None
    """Input Z angle of main beam."""

    zp2: float | None = None
    """Input Z angle of second beam."""
