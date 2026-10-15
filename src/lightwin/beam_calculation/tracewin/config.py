"""Define the configuration of :class:`.TraceWin`."""

import logging

logger = logging.getLogger(__name__)
import socket
import tomllib
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BeforeValidator, ValidationInfo, model_validator

from lightwin.beam_calculation.base_config import (
    BeamCalculatorBase,
    canonical_tool,
)
from lightwin.beam_calculation.tracewin.cli_config import TraceWinCli
from lightwin.config.base import TomlFile
from lightwin.config.helper import find_file

_NOT_CLI = {"machine_config_file", "machine_name", "simulation_type"}


class TraceWinConfig(BeamCalculatorBase, TraceWinCli):
    """Configuration of :class:`.TraceWin`."""

    tool: Annotated[Literal["TraceWin"], BeforeValidator(canonical_tool)] = (
        "TraceWin"
    )
    """Name of the tool."""

    ini_path: TomlFile
    """Path to the ``INI`` TraceWin file."""

    cal_file: TomlFile | None = None
    """Path to a ``CAL`` file holding TraceWin optimization results.

    If provided, the file is copied so that TraceWin picks it up.

    """

    executable: TomlFile | None = None
    """Direct path to the TraceWin executable.

    Overrides the definition in ``machine_config_file``.

    """

    machine_config_file: Path | None = None
    """Path to a file holding the paths to TraceWin executables."""

    machine_name: str | None = None
    """Name of current machine; a table name in ``machine_config_file``.

    By default, the host name is used.

    """

    simulation_type: str = "noX11_full"
    """A key in the ``machine_config_file``."""

    @model_validator(mode="before")
    @classmethod
    def _find_executable(cls, data: Any, info: ValidationInfo) -> Any:
        if not isinstance(data, dict):
            return data
        if "executable" in data:
            logger.warning(
                "Providing `executable` overrides `machine_config_file`."
            )
            return data
        folder = (info.context or {}).get("toml_folder")
        try:
            executable = _read_executable(
                folder,
                data.get("machine_config_file"),
                data.get("simulation_type", "noX11_full"),
                data.get("machine_name"),
            )
        except FileNotFoundError as e:
            raise ValueError(str(e)) from e
        return data | {"executable": executable}

    def to_legacy(self) -> dict[str, Any]:
        """Dump as the old code expects: CLI arguments in ``base_kwargs``."""
        cli = set(TraceWinCli.model_fields)
        dump = self.model_dump()
        legacy = {
            k: v
            for k, v in dump.items()
            if v is not None and k not in cli | _NOT_CLI
        }
        legacy["base_kwargs"] = {
            k: dump[k] for k in cli if dump[k] is not None
        }
        return legacy


def _read_executable(
    toml_folder: Path | None,
    machine_config_file: str | Path | None,
    simulation_type: str,
    machine_name: str | None,
) -> Path:
    """Read the TraceWin executable in the machine configuration file."""
    if machine_config_file is None:
        raise ValueError(
            "Give `executable`, or `machine_config_file` and "
            "`simulation_type`."
        )
    with open(find_file(toml_folder, machine_config_file), "rb") as file:
        machines = tomllib.load(file)

    machine_name = machine_name or socket.gethostname()
    if machine_name not in machines:
        raise ValueError(f"{machine_name = } not in {list(machines)}.")
    if simulation_type not in machines[machine_name]:
        raise ValueError(f"{simulation_type = } not found for {machine_name}.")

    executable = Path(machines[machine_name][simulation_type])
    if not executable.is_file():
        raise ValueError(f"{executable = } was not found.")
    return executable
