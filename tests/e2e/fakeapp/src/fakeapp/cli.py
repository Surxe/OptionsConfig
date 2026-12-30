"""
Uses optionsconfig the way a real project does, then writes the resolved options as JSON.

FAKEAPP_* variables pick how it is called, since the command line belongs to optionsconfig:
  FAKEAPP_OUT     File to write the resolved options to
  FAKEAPP_ENTRY   "init_options" (default) or "Options"
  FAKEAPP_SCHEMA  "toml" (default), "direct" or "no_roots"
  FAKEAPP_KWARGS  JSON of extra keyword arguments for the entry point
  FAKEAPP_NO_ARGS Set to skip argparse and pass no args
"""

import argparse
import json
import os
from pathlib import Path

import optionsconfig
from optionsconfig import ArgumentWriter, EnvBuilder, Options, ReadmeBuilder, init_options

from . import options_schema


def main():
    schema = {
        "toml": None,
        "direct": options_schema.OPTIONS_SCHEMA,
        "no_roots": options_schema.NO_ROOTS_SCHEMA,
    }[os.environ.get("FAKEAPP_SCHEMA", "toml")]
    entry = {"init_options": init_options, "Options": Options}[os.environ.get("FAKEAPP_ENTRY", "init_options")]

    args = None
    if "FAKEAPP_NO_ARGS" not in os.environ:
        parser = argparse.ArgumentParser()
        ArgumentWriter(schema=schema).add_arguments(parser)
        args = parser.parse_args()

    options = entry(args=args, schema=schema, **json.loads(os.environ.get("FAKEAPP_KWARGS", "{}")))

    result = {name: getattr(options, details["var"]) for name, details in options.schema.items()}
    result["_library"] = optionsconfig.__file__
    result["_root_options"] = options.root_options
    result["_log_file"] = str(options.log_file)
    Path(os.environ["FAKEAPP_OUT"]).write_text(json.dumps(result, default=str))


def build_docs():
    ok = EnvBuilder().build() and ReadmeBuilder().build()
    raise SystemExit(0 if ok else 1)
