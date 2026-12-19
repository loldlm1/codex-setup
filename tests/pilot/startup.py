"""Measure current guidance and project precedence using native Codex diagnostics."""

import json
import os
from pathlib import Path
import subprocess
import tempfile


SOURCE = Path(__file__).resolve().parents[2]
APP = "This application permits at most two workers besides root."
OVERRIDE = "This application requires direct work without delegation."


def measure(user):
    home = user / "codex"
    app = user / "app"
    app.mkdir()
    home.mkdir()
    env = {"HOME": str(user), "CODEX_HOME": str(home), "PATH": os.environ["PATH"]}

    def command(*args):
        return subprocess.check_output(args, cwd=app, env=env, text=True, timeout=60)

    command("git", "init", "-q")
    guidance = (SOURCE / "AGENTS.md").read_bytes()
    (home / "AGENTS.md").write_bytes(guidance)

    def counts():
        payload = json.loads(command("codex", "debug", "prompt-input"))
        text = "\n".join(block["text"] for item in payload for block in (item.get("content") or [])
                         if block.get("type") == "input_text")
        return {"global": text.count(guidance.decode().rstrip("\n")),
                "application": text.count(APP), "override": text.count(OVERRIDE)}

    global_only = counts()
    (app / "AGENTS.md").write_text(APP + "\n")
    application = counts()
    (app / "AGENTS.override.md").write_text(OVERRIDE + "\n")
    return {"global_only": global_only, "application": application, "override": counts(),
            "client": command("codex", "--version").strip(),
            "global_bytes": len(guidance),
            "persona_bytes": sum((SOURCE / "workflow" / name).stat().st_size for name in ("SOUL.md", "IDENTITY.md"))}


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temporary:
        print(json.dumps(measure(Path(temporary)), indent=2))
