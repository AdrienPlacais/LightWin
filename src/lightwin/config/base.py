"""Define the base of every configuration table."""

from pathlib import Path
from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator, ConfigDict, ValidationInfo

from lightwin.config.helper import find_file


class Table(BaseModel):
    """Base class of the configuration tables."""

    model_config = ConfigDict(
        extra="forbid",  # Old `can_have_untested_keys`
        frozen=True,  # Instance mutation flagged as type checking error
        use_attribute_docstrings=True,  # Old `description`
    )

    def to_legacy(self) -> dict[str, Any]:
        """Dump as the dictionaries that unported code expects.

        Top-level fields set to ``None`` are dropped, so that the defaults of
        the consumers apply. Nested ``None`` are kept. To remove with the
        bridge.

        """
        dump = self.model_dump()
        return {k: v for k, v in dump.items() if v is not None}


def _in_toml_folder(value: Any, info: ValidationInfo) -> Any:
    """Resolve an existing file, using the ``TOML`` folder as a reference."""
    if not isinstance(value, str | Path):
        return value
    folder = (info.context or {}).get("toml_folder")
    try:
        return find_file(folder, value)
    except FileNotFoundError as e:
        raise ValueError(str(e)) from e


#: Path to an existing file, resolved with ``toml_folder`` from the validation
#: context.
TomlFile = Annotated[Path, BeforeValidator(_in_toml_folder)]
