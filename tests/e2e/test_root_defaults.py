"""End-to-end tests of default_all_root_options, through the installed fakeapp package."""

import itertools
from pathlib import Path

import pytest

ROOTS = ("EXPORT", "DEEP", "PARSE", "UPLOAD")
SCHEMA_DEFAULTS = {"EXPORT": False, "DEEP": False, "PARSE": False, "UPLOAD": True}
ALL_ON = dict.fromkeys(ROOTS, True)
# Dependents with no default, required by validation once EXPORT or PARSE is on
DIRS = {"EXPORT_DIR": "exp", "SHARED_DIR": "shared"}

OFF = "default_all_root_options = false"
ON = "default_all_root_options = true"


def roots(result):
    assert result.code == 0, result.stderr
    return {name: result.options[name] for name in ROOTS}


def test_runs_the_installed_copy(project):
    options = project.run(env=DIRS).options
    assert Path(options["_library"]).is_relative_to(project.venv)
    assert sorted(options["_root_options"]) == sorted(ROOTS)


# --- Nothing explicitly set ---

@pytest.mark.parametrize("setting, expected", [("", ALL_ON), (ON, ALL_ON), (OFF, SCHEMA_DEFAULTS)])
@pytest.mark.parametrize("entry", ["init_options", "Options"])
@pytest.mark.parametrize("schema", ["toml", "direct"])
def test_toml_setting(project, setting, expected, entry, schema):
    project.write_toml(setting)
    assert roots(project.run(env=DIRS, entry=entry, schema=schema)) == expected


@pytest.mark.parametrize("setting, expected", [("", ALL_ON), (OFF, SCHEMA_DEFAULTS)])
def test_without_args(project, setting, expected):
    project.write_toml(setting)
    assert roots(project.run(env=DIRS, no_args="1")) == expected


def test_no_pyproject(project):
    (project.path / "pyproject.toml").unlink()
    assert roots(project.run(env=DIRS, schema="direct")) == ALL_ON


def test_pyproject_without_our_table(project):
    project.write_toml('[tool.other]\ndefault_all_root_options = false', table=False)
    assert roots(project.run(env=DIRS, schema="direct")) == ALL_ON


# --- Parameter against TOML ---

@pytest.mark.parametrize("entry", ["init_options", "Options"])
@pytest.mark.parametrize("setting", ["", ON, OFF])
@pytest.mark.parametrize("param", [True, False, None])
def test_parameter_beats_toml(project, entry, setting, param):
    project.write_toml(setting)
    enabled = param if param is not None else setting != OFF
    result = project.run(env=DIRS, entry=entry, kwargs={"default_all_root_options": param})
    assert roots(result) == (ALL_ON if enabled else SCHEMA_DEFAULTS)


# --- Something explicitly set ---

@pytest.mark.parametrize("setting", ["", OFF])
@pytest.mark.parametrize("states", list(itertools.product([None, True, False], repeat=len(ROOTS))),
                         ids=lambda s: "".join({None: "_", True: "1", False: "0"}[v] for v in s))
def test_every_combination_of_roots(project, setting, states):
    """Each root unset, on or off. Sources rotate through args, shell and .env."""
    project.write_toml(setting)
    explicit = {name: state for name, state in zip(ROOTS, states) if state is not None}
    args, env, dotenv = [], dict(DIRS), {}
    for i, (name, state) in enumerate(explicit.items()):
        if i % 3 == 0:
            args += [f"--{name.lower()}", str(state).lower()]
        else:
            (env if i % 3 == 1 else dotenv)[name] = str(state)
    project.write_dotenv(**dotenv)

    fallback = not explicit and setting != OFF
    expected = ALL_ON if fallback else {**SCHEMA_DEFAULTS, **explicit}
    assert roots(project.run(*args, env=env)) == expected


@pytest.mark.parametrize("setting", ["", ON, OFF])
@pytest.mark.parametrize("name", ROOTS)
@pytest.mark.parametrize("source, state", [
    ("flag", True),  # a bare flag can only mean true
    *itertools.product(["arg", "shell", "dotenv"], [True, False]),
])
def test_one_explicit_root_from_each_source(project, setting, name, source, state):
    project.write_toml(setting)
    args, env = [], dict(DIRS)
    if source == "flag":
        args = [f"--{name.lower()}"]
    elif source == "arg":
        args = [f"--{name.lower()}", str(state)]
    elif source == "shell":
        env[name] = str(state)
    else:
        project.write_dotenv(**{name: state})
    assert roots(project.run(*args, env=env)) == {**SCHEMA_DEFAULTS, name: state}


@pytest.mark.parametrize("setting", ["", OFF])
def test_source_precedence_is_kept(project, setting):
    project.write_toml(setting)
    project.write_dotenv(EXPORT="True", PARSE="True", DEEP="True")
    result = project.run("--export", "false", env={**DIRS, "EXPORT": "True", "PARSE": "False"})
    assert roots(result) == {"EXPORT": False, "PARSE": False, "DEEP": True, "UPLOAD": True}


@pytest.mark.parametrize("setting, expected", [("", ALL_ON), (OFF, SCHEMA_DEFAULTS)])
def test_non_root_options_do_not_count_as_explicit(project, setting, expected):
    project.write_toml(setting)
    result = project.run("--verbose", "--deep-level", "7", env=DIRS)
    assert roots(result) == expected
    assert result.options["VERBOSE"] is True
    assert result.options["DEEP_LEVEL"] == 7


@pytest.mark.parametrize("setting", ["", ON, OFF])
def test_non_root_boolean_keeps_its_default(project, setting):
    project.write_toml(setting)
    assert project.run(env=DIRS).options["VERBOSE"] is False


@pytest.mark.parametrize("setting", ["", ON, OFF])
def test_schema_with_no_roots(project, setting):
    project.write_toml(setting)
    result = project.run(schema="no_roots")
    assert result.code == 0, result.stderr
    assert result.options["_root_options"] == []
    assert result.options["VERBOSE"] is False


# --- Validation of dependents ---

def test_fallback_on_requires_dependents(project):
    result = project.run()
    assert result.code != 0
    assert "EXPORT_DIR is required" in result.stderr


def test_fallback_off_does_not_require_dependents_of_off_roots(project):
    project.write_toml(OFF)
    result = project.run()
    assert roots(result) == SCHEMA_DEFAULTS
    assert result.options["EXPORT_DIR"] is None


def test_fallback_off_still_requires_dependents_of_on_roots(project):
    project.write_toml(OFF)
    result = project.run("--parse")
    assert result.code != 0
    assert "SHARED_DIR is required" in result.stderr
    assert "Currently active: PARSE" in result.stderr


# --- Bad configuration ---

@pytest.mark.parametrize("value", ['"false"', '"true"', '""', "0", "1", "0.0", "[]", "{}"])
def test_non_boolean_toml_is_rejected(project, value):
    project.write_toml(f"default_all_root_options = {value}")
    result = project.run(env=DIRS)
    assert result.code != 0
    assert "ValueError: [tool.optionsconfig] default_all_root_options must be true or false" in result.stderr


@pytest.mark.parametrize("value", ["false", 0, 1, []])
def test_non_boolean_parameter_is_rejected(project, value):
    result = project.run(env=DIRS, kwargs={"default_all_root_options": value})
    assert result.code != 0
    assert "ValueError: default_all_root_options must be True, False or None" in result.stderr


def test_malformed_toml_with_schema_from_toml_fails(project):
    project.write_toml("this is not toml")
    result = project.run(env=DIRS)
    assert result.code != 0
    assert "TOMLDecodeError" in result.stderr


def test_malformed_toml_with_direct_schema_warns_and_uses_defaults(project):
    project.write_toml("this is not toml")
    result = project.run(env=DIRS, schema="direct")
    assert roots(result) == ALL_ON
    assert "Ignoring [tool.optionsconfig]" in result.stdout + result.stderr


# --- The settings that moved to the shared TOML reader, and logging ---

def test_log_file_setting(project):
    project.write_toml(OFF)
    result = project.run()
    assert result.options["_log_file"] == "app.log"
    log = (project.path / "app.log").read_text(encoding="utf-8")
    assert "EXPORT: False" in log
    assert "UPLOAD: True" in log
    assert "defaulting all to True" not in log


def test_sensitive_values_stay_hidden(project):
    project.write_toml(OFF)
    result = project.run("--upload-token", "hunter2")
    assert result.options["UPLOAD_TOKEN"] == "hunter2"
    assert "hunter2" not in result.stdout + result.stderr + (project.path / "app.log").read_text(encoding="utf-8")


def test_missing_schema_module(project):
    project.write_toml('schema_module = "fakeapp.nope"', table=False)
    toml = project.path / "pyproject.toml"
    toml.write_text("[tool.optionsconfig]\n" + toml.read_text())
    result = project.run()
    assert result.code != 0
    assert "Could not import schema module 'fakeapp.nope'" in result.stderr


def test_no_schema_configured(project):
    project.write_toml(OFF, table=False)
    result = project.run()
    assert result.code != 0
    assert "No OPTIONS_SCHEMA found" in result.stderr


def test_doc_builder_paths(project):
    docs = project.path / "DOCS.md"
    docs.write_text("before\n<!-- BEGIN_GENERATED_OPTIONS -->\n<!-- END_GENERATED_OPTIONS -->\nafter\n")
    project.write_toml(OFF)
    result = project.run(script="fakeapp-docs")
    assert result.code == 0, result.stdout + result.stderr
    assert 'EXPORT="False"' in (project.path / "generated.example").read_text()
    assert "**EXPORT**" in docs.read_text()


def test_generated_env_example_counts_as_explicit(project):
    """Copying the generated example sets every root, so neither setting changes the result."""
    docs = project.path / "DOCS.md"
    docs.write_text("<!-- BEGIN_GENERATED_OPTIONS -->\n<!-- END_GENERATED_OPTIONS -->\n")
    assert project.run(script="fakeapp-docs").code == 0
    (project.path / "generated.example").rename(project.path / ".env")
    for setting in ("", OFF):
        project.write_toml(setting)
        assert roots(project.run(env=DIRS)) == SCHEMA_DEFAULTS
