"""
Installs optionsconfig and the fakeapp package into a clean venv, and runs fakeapp in it.

OPTIONSCONFIG_SOURCE      optionsconfig checkout to test (default: this one)
OPTIONSCONFIG_E2E_PYTHON  Interpreter for the venv (default: the one running pytest)
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

HERE = Path(__file__).parent
SOURCE = Path(os.environ.get("OPTIONSCONFIG_SOURCE", HERE.parent.parent)).resolve()
PYTHON = os.environ.get("OPTIONSCONFIG_E2E_PYTHON", sys.executable)
BIN = "Scripts" if os.name == "nt" else "bin"


def _check_call(*cmd):
    done = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    assert done.returncode == 0, f"{cmd}\n{done.stdout}\n{done.stderr}"


@pytest.fixture(scope="session")
def venv(tmp_path_factory):
    root = tmp_path_factory.mktemp("install")
    # Build from copies, so no build/ or egg-info is left in the checkout
    ignore = shutil.ignore_patterns(".git", ".venv", "dist", "build", "*.egg-info", "tests", "examples", "logs")
    library = shutil.copytree(SOURCE, root / "optionsconfig", ignore=ignore)
    app = shutil.copytree(HERE / "fakeapp", root / "fakeapp", ignore=ignore)

    path = root / "venv"
    _check_call(PYTHON, "-m", "venv", path)
    _check_call(path / BIN / "python", "-m", "pip", "install", "-q", f"{library}[toml]", app)
    return path


@pytest.fixture
def project(venv, tmp_path):
    """An empty project directory with helpers to configure it and run fakeapp there."""
    out = tmp_path / "out.json"

    def write_toml(setting="", table=True):
        lines = ["[tool.optionsconfig]", 'schema_module = "fakeapp.options_schema"', 'log_file = "app.log"',
                 'env_example_path = "generated.example"', 'readme_path = "DOCS.md"']
        (tmp_path / "pyproject.toml").write_text("\n".join((lines if table else []) + [setting, ""]))

    def write_dotenv(**values):
        (tmp_path / ".env").write_text("".join(f'{k}="{v}"\n' for k, v in values.items()))

    def run(*args, env=None, script="fakeapp", **call):
        """Run fakeapp. env is the shell environment, call sets the FAKEAPP_* variables."""
        out.unlink(missing_ok=True)
        # A minimal environment, so the caller's variables can't affect option values
        full_env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT") if k in os.environ}
        full_env.update(PYTHONUTF8="1", FAKEAPP_OUT=str(out), **(env or {}))
        for key, value in call.items():
            full_env[f"FAKEAPP_{key.upper()}"] = json.dumps(value) if key == "kwargs" else value
        done = subprocess.run([str(venv / BIN / script), *args], cwd=tmp_path, env=full_env,
                              capture_output=True, text=True, encoding="utf-8")
        return SimpleNamespace(
            code=done.returncode, stdout=done.stdout, stderr=done.stderr,
            options=json.loads(out.read_text()) if out.exists() else None,
        )

    write_toml()
    return SimpleNamespace(path=tmp_path, venv=venv, write_toml=write_toml, write_dotenv=write_dotenv, run=run)
