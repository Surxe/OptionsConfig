from pathlib import Path
from typing import Literal


def _option(name, type_, default, section, **extra):
    return {
        "env": name,
        "arg": "--" + name.lower().replace("_", "-"),
        "type": type_,
        "default": default,
        "section": section,
        "help": f"Set {name}",
        **extra,
    }


# Root options (something depends on them): EXPORT, PARSE, UPLOAD and DEEP.
# UPLOAD defaults to True and the rest to False, so "all on" and "schema defaults" differ.
OPTIONS_SCHEMA = {
    "EXPORT": _option("EXPORT", bool, False, "Export"),
    "EXPORT_DIR": _option("EXPORT_DIR", Path, None, "Export", depends_on=["EXPORT"]),
    # Both a dependent and a root
    "DEEP": _option("DEEP", bool, False, "Export", depends_on=["EXPORT"]),
    "DEEP_LEVEL": _option("DEEP_LEVEL", int, 1, "Export", depends_on=["DEEP"]),
    "PARSE": _option("PARSE", bool, False, "Parse"),
    "SHARED_DIR": _option("SHARED_DIR", Path, None, "Parse", depends_on=["EXPORT", "PARSE"]),
    "UPLOAD": _option("UPLOAD", bool, True, "Upload"),
    "UPLOAD_TOKEN": _option("UPLOAD_TOKEN", str, "default-token", "Upload", depends_on=["UPLOAD"], sensitive=True),
    # Nothing depends on these, so they are never touched by the root option fallback
    "VERBOSE": _option("VERBOSE", bool, False, "Logging"),
    "LOG_LEVEL": _option("LOG_LEVEL", Literal["DEBUG", "INFO"], "DEBUG", "Logging"),
}

NO_ROOTS_SCHEMA = {
    "VERBOSE": _option("VERBOSE", bool, False, "Logging"),
    "LOG_LEVEL": _option("LOG_LEVEL", str, "DEBUG", "Logging"),
}
