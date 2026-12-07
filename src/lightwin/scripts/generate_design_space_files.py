#!/usr/bin/env python3
r"""Generate ``variables.csv`` and ``constraints.csv``.

These files hold the initial value and bounds for every cavity :math:`k_e`,
:math:`\phi_{0,\mathrm{\,abs}}`, :math:`\phi_{0,\mathrm{\,rel}}` and
:math:`\phi_s`. You can then alter every cavity settings to your needs.

"""

import logging

from lightwin.ui.workflow_setup import set_up

logger = logging.getLogger(__name__)
from pathlib import Path

from lightwin.config.config_manager import load_config
from lightwin.optimisation.design_space.factory import get_design_space_factory


def generate_design_space_files(
    toml_filepath: Path, toml_keys: dict[str, str]
) -> None:
    """Generate the ``variables.csv`` and ``constraints.csv`` files.

    Parameters
    ----------
    toml_filepath :
        Path to the configuration file.
    toml_keys :
        Keys of the configuration file.

    """
    config = load_config(toml_filepath, toml_keys)
    if config.design_space["design_space_preset"] != "everything":
        logger.warning(
            "Modifying the design_space_preset entry to have all the possible "
            "variables and constraints in the output file."
        )
        config.design_space["design_space_preset"] = "everything"

    _, accelerators, _, _ = set_up(config)

    accelerator = accelerators[0][0]
    # Take only the FieldMap objects
    cavities = accelerator.elts.l_cav

    design_space_factory = get_design_space_factory(
        config.design_space.to_legacy()
    )
    design_space = design_space_factory.create(
        compensating_elements=cavities, reference_elements=cavities
    )

    project_folder = toml_filepath.parent
    design_space.to_files(
        basepath=project_folder,
        variables_filename=Path("variables"),
        constraints_filename=Path("constraints"),
        overwrite=True,
    )


if __name__ == "__main__":
    this_file_path = Path(__file__)
    toml_filepath = this_file_path.parents[1] / "data/example/lightwin.toml"
    toml_keys = {
        "files": "files",
        "plots": "plots_minimal",
        "beam_calculator": "generic_envelope1d",
        "beam_calculator_post": "generic_tracewin",
        "beam": "beam",
        "design_space": "generic_design_space",
    }
    generate_design_space_files(toml_filepath, toml_keys)
