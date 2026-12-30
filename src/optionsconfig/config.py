"""
Reader for the [tool.optionsconfig] table of the consuming project's pyproject.toml
"""

from pathlib import Path
from typing import Any

from loguru import logger

CONFIG_FILE = "pyproject.toml"


def load_tool_config(strict: bool = False) -> dict[str, Any]:
    """
    Load the [tool.optionsconfig] table from pyproject.toml in the current directory.

    Args:
        strict: Raise if the file exists but can't be read. Otherwise log a warning
                and return an empty dict.

    Returns:
        The table, or an empty dict if the file, the table, or a TOML parser is missing
    """
    try:
        import tomllib
    except ImportError:
        try:
            import tomli as tomllib
        except ImportError:
            # Python < 3.11 and tomli not installed
            return {}

    config_file = Path(CONFIG_FILE)
    if not config_file.exists():
        return {}

    try:
        with open(config_file, 'rb') as f:
            return tomllib.load(f).get('tool', {}).get('optionsconfig', {})
    except Exception as e:
        if strict:
            raise
        logger.warning(f"Ignoring [tool.optionsconfig], could not read {config_file}: {e}")
        return {}


def get_config_path(key: str) -> Path | None:
    """Get a path setting, or None if it is unset or not a non-empty string."""
    value = load_tool_config().get(key)
    return Path(value) if value and isinstance(value, str) else None


def get_config_bool(key: str, default: bool) -> bool:
    """
    Get a boolean setting, or default if it is unset.

    Raises:
        ValueError: If the value isn't a TOML boolean. The string "false" is truthy, so
                    accepting it would silently do the opposite of what was asked.
    """
    value = load_tool_config().get(key, default)
    if not isinstance(value, bool):
        raise ValueError(f"[tool.optionsconfig] {key} must be true or false (unquoted), got {value!r}")
    return value
