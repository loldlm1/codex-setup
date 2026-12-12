"""Verify local capabilities without contacting package or account services."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from .rtk import legacy_alias


def codex_executable(home):
    found = os.environ.get("CODEX_SETUP_CLI") or shutil.which("codex")
    if found is None:
        return None
    cli = Path(found).absolute()
    if legacy_alias(cli, home, "codex"):
        cli = home / "packages/standalone/current/bin/codex"
    return cli


def check_prerequisites(home, source):
    tools = (
        ("Git", shutil.which("git"), "git version ", (),
         "Install or update Git with sudo apt install git."),
        ("GitHub CLI", shutil.which("gh"), "gh version ", (("api", "--help", "--method"),),
         "Install or update gh from https://cli.github.com/."),
        ("Codex CLI", codex_executable(home), "codex-cli ",
         (("app-server", "--help", "Usage:"),
          ("plugin", "marketplace", "add", "--help", "--ref"),
          ("plugin", "list", "--help", "--json")),
         "Install or update standalone Codex from https://developers.openai.com/codex/cli/ "
         "and set CODEX_SETUP_CLI to its absolute executable if needed."),
    )
    errors = []
    versions = [f"Python: {sys.version.split()[0]}"]
    with tempfile.TemporaryDirectory(prefix="codex-setup-check-") as directory:
        scratch = Path(directory)
        env = os.environ | {"HOME": directory, "CODEX_HOME": str(scratch / "codex"),
                            "XDG_CONFIG_HOME": str(scratch / "config"),
                            "XDG_CACHE_HOME": str(scratch / "cache"),
                            "XDG_DATA_HOME": str(scratch / "data"),
                            "XDG_STATE_HOME": str(scratch / "state"),
                            "GH_NO_UPDATE_NOTIFIER": "1", "LC_ALL": "C"}

        def run(executable, *args):
            return subprocess.check_output([executable, *args], env=env, cwd=scratch,
                                           stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                           text=True, errors="replace", timeout=10)

        for name, executable, prefix, features, remedy in tools:
            if executable is None:
                errors.append(f"{name}: executable not found. {remedy}")
                continue
            try:
                version = run(executable, "--version").splitlines()[0]
                if not version.startswith(prefix) or any(
                    feature[-1] not in run(executable, *feature[:-1]) for feature in features
                ):
                    raise ValueError
                if name == "Git":
                    common = run(executable, "-C", source, "rev-parse", "--path-format=absolute",
                                 "--git-common-dir").strip()
                    if not Path(common).is_absolute():
                        raise ValueError
            except (OSError, ValueError, IndexError, subprocess.SubprocessError):
                errors.append(f"{name}: executable is incompatible or could not run. {remedy}")
                continue
            versions.append(f"{name}: {version}")
    if errors:
        raise ValueError("\n".join(errors))
    return versions
