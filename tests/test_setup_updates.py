"""Version and RTK checks through the public setup command."""
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import textwrap
import tomllib
import unittest
import urllib.request

SOURCE = Path(__file__).resolve().parents[1]


class SetupUpdates(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.home = self.root / "selected"
        self.user = self.root / "user"
        self.bin = self.user / ".local/bin"
        self.bin.mkdir(parents=True)
        self.env = {
            "HOME": str(self.user), "CODEX_HOME": str(self.home),
            "XDG_CACHE_HOME": str(self.user / ".cache"),
            "PATH": str(self.bin), "PYTHONDONTWRITEBYTECODE": "1",
        }

    def executable(self, command, output):
        path = self.bin / command
        path.write_text(f"#!/bin/sh\nprintf '%s\\n' '{output}'\n")
        path.chmod(0o755)
        return path

    def command(self, *args, transport):
        # Replace the remote HTTP transport while executing the real setup entry point.
        program = ("import io, json, runpy, sys, urllib.request\n" + textwrap.dedent(transport)
                   + "\nurllib.request.urlopen = respond\nsys.path.insert(0, sys.argv.pop(1))\n"
                   "runpy.run_path(sys.path[0] + '/setup.py', run_name='__main__')")
        return subprocess.run([sys.executable, "-c", program, str(SOURCE), *args],
                              cwd=self.root, env=self.env, text=True, capture_output=True, timeout=220)

    def installer_command(self, *args):
        for name in ("git", "gh"):
            entry = self.bin / name
            if not entry.is_symlink():
                entry.symlink_to(shutil.which(name))
        env = self.env | {"CODEX_SETUP_CLI": str(Path(shutil.which("codex")).resolve()),
                          "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0"}
        return subprocess.run([sys.executable, SOURCE / "setup.py", *args], cwd=self.root,
                              env=env, text=True, capture_output=True, timeout=220)

    def test_explicit_update_check_reports_versions_and_unknowns_without_installing(self):
        self.executable("gh", "gh version 2.101.0 (2026-09-10)")
        before = sorted(self.root.rglob("*"))
        result = self.command("--check-updates", transport="""
            def respond(request, timeout):
                url = request.full_url
                assert request.get_method() == "GET"
                assert request.get_header("Authorization") is None
                if url == "https://api.github.com/repos/cli/cli/releases/latest":
                    return io.BytesIO(b'{"tag_name":"v2.108.0"}')
                if url == "https://api.github.com/repos/openai/codex/releases/latest":
                    return io.BytesIO(b'{"tag_name":"rust-v0.178.0"}')
                raise OSError("offline")
        """)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("GitHub CLI: installed 2.101.0; reviewed 2.107.0; upstream 2.108.0", result.stdout)
        self.assertIn("Codex CLI: installed unknown; reviewed 0.177.3; upstream 0.178.0", result.stdout)
        self.assertIn("RTK: installed unknown; reviewed 1.3.0; upstream unknown", result.stdout)
        self.assertIn("Matt: installed unknown; reviewed 1.3.2", result.stdout)
        self.assertIn("2.106.0", result.stdout)
        self.assertEqual(sorted(self.root.rglob("*")), before)

    def test_update_check_reports_a_cached_matt_version_without_claiming_its_revision(self):
        manifest = self.home / "plugins/cache/mattpocock/mattpocock-skills/1.3.2/.claude-plugin/plugin.json"
        manifest.parent.mkdir(parents=True)
        manifest.write_text('{"name": "mattpocock-skills", "version": "1.3.2"}')
        result = self.command("--check-updates", transport="""
            def respond(request, timeout):
                raise OSError("offline")
        """)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Matt: installed 1.3.2 (revision unknown); reviewed ", result.stdout)

    def test_update_check_distinguishes_optional_versions_from_a_chrome_registration(self):
        self.home.mkdir()
        config = self.home / "config.toml"
        config.write_text('[mcp_servers.chrome_devtools]\ncommand = "npx"\n'
                          'args = ["-y", "chrome-devtools-mcp@1.10.1", "--isolated"]\n')
        self.executable("uv", "graphifyy v0.9.112\n- graphify\n- graphify-mcp")
        result = self.command("--check-updates", transport="""
            def respond(request, timeout):
                assert request.get_method() == "GET"
                assert request.get_header("Authorization") is None
                if request.full_url == "https://pypi.org/pypi/graphifyy/json":
                    return io.BytesIO(b'{"info":{"version":"0.9.130"}}')
                if request.full_url == "https://api.github.com/repos/ChromeDevTools/chrome-devtools-mcp/releases/latest":
                    return io.BytesIO(b'{"tag_name":"chrome-devtools-mcp-v1.17.0"}')
                raise OSError("offline")
        """)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Graphify: installed 0.9.112; reviewed 0.9.129; upstream 0.9.130", result.stdout)
        self.assertIn("0.9.115", result.stdout)
        self.assertIn("Chrome DevTools MCP: installed unknown; reviewed 1.16.0; upstream 1.17.0", result.stdout)
        self.assertIn("Chrome DevTools MCP registered npx version: 1.10.1", result.stdout)

    @unittest.skipUnless((platform.system(), platform.machine()) == ("Linux", "x86_64"),
                         "the RTK transition fixture uses the supported Ubuntu x86-64 asset")
    def test_setup_upgrades_verified_previous_rtk_and_preserves_a_recovery_copy(self):
        name = "rtk-oss-x86_64-unknown-linux-musl.tar.gz"
        with urllib.request.urlopen(f"https://github.com/rtk-ai/rtk/releases/download/v1.2.0/{name}",
                                   timeout=60) as response:
            archive = response.read()
        self.assertEqual(hashlib.sha256(archive).hexdigest(),
                         "a28407dc13038bdc9c2a1f5a047b0c636e0c1d495b15523576e2adb992a06a17")
        # The v1.0.0 installer left both its verified RTK executable and its cached release.
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as package:
            previous = package.extractfile("rtk").read()
        binary = self.bin / "rtk"
        binary.write_bytes(previous)
        binary.chmod(0o755)
        cache = self.user / ".cache/codex-setup/v1.2.0" / name
        cache.parent.mkdir(parents=True)
        cache.write_bytes(archive)
        self.home.mkdir()
        guide = self.home / "AGENTS.md"
        guide.write_text("Existing guidance\n")
        hooks = self.home / "hooks.json"
        retained = {"type": "command", "command": "echo user hook"}
        hooks.write_text(json.dumps({"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [
            {"type": "command", "command": f"{binary} hook codex"}, retained,
        ]}]}}))
        preview = self.installer_command("--dry-run")
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertIn(f"Save the previous RTK executable and install reviewed RTK 1.3.0 at {binary}.",
                      preview.stdout)
        self.assertEqual(binary.read_bytes(), previous)
        self.assertFalse((self.home / ".codex-setup").exists())
        result = self.installer_command()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("RTK 1.3.0", result.stdout)
        self.assertEqual(hashlib.sha256(binary.read_bytes()).hexdigest(),
                         "910c6656f8a6e1d06cf9c23d1722b38e2fa384b2e131daf7003723644c17464f")
        backup = self.home / ".codex-setup/previous-rtk/v1.2.0/rtk"
        self.assertEqual(backup.read_bytes(), previous)
        self.assertEqual(backup.stat().st_mode & 0o777, 0o600)
        group, = json.loads(hooks.read_bytes())["hooks"]["PreToolUse"]
        self.assertEqual(group["hooks"], [{"type": "command", "command": f"{binary} hook codex"}, retained])

        self.assertIn("## Delegation", guide.read_text())
        restored = self.installer_command("--rollback")
        self.assertEqual(restored.returncode, 0, restored.stderr)
        self.assertEqual(guide.read_text(), "Existing guidance\n")
        self.assertEqual(binary.read_bytes(), previous)
        self.assertIn(b"1.2.0", subprocess.check_output([binary, "--version"], env=self.env))
        self.assertEqual(backup.read_bytes(), previous)

    def test_setup_preserves_a_custom_launcher_on_the_former_rtk_hook_path(self):
        custom = self.home / "bin/rtk"
        custom.parent.mkdir(parents=True)
        custom.write_bytes(b"#!/bin/sh\nexit 88\n")
        custom.chmod(0o755)
        hooks = self.home / "hooks.json"
        handler = {"type": "command", "command": f"{custom} hook codex", "timeout": 37}
        hooks.write_text(json.dumps({"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [handler]}]}}))
        config = self.home / "config.toml"
        config.write_text('[hooks.state.fixture]\nenabled = false\ntrusted_hash = "fixture-hash"\n')
        result = self.installer_command()
        self.assertEqual(result.returncode, 0, result.stderr)
        groups = json.loads(hooks.read_bytes())["hooks"]["PreToolUse"]
        handlers = [hook for group in groups for hook in group["hooks"]]
        self.assertIn(handler, handlers)
        self.assertIn(f"{self.bin / 'rtk'} hook codex", [hook["command"] for hook in handlers])
        self.assertEqual(custom.read_bytes(), b"#!/bin/sh\nexit 88\n")
        self.assertEqual(tomllib.loads(config.read_text())["hooks"]["state"],
                         {"fixture": {"enabled": False, "trusted_hash": "fixture-hash"}})

    @unittest.skipUnless((platform.system(), platform.machine()) == ("Linux", "x86_64"),
                         "the RTK checksum fixture uses the supported Ubuntu x86-64 asset")
    def test_setup_rejects_a_tampered_rtk_archive_before_installing_it(self):
        cache = self.user / ".cache/codex-setup/v1.3.0/rtk-oss-x86_64-unknown-linux-musl.tar.gz"
        cache.parent.mkdir(parents=True)
        cache.write_bytes(b"tampered release archive")
        result = self.installer_command()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("RTK checksum mismatch", result.stderr)
        self.assertEqual(cache.read_bytes(), b"tampered release archive")
        self.assertFalse((self.bin / "rtk").exists())
        self.assertFalse((self.home / "hooks.json").exists())
        self.assertFalse((self.home / ".codex-setup/last-success.json").exists())

    def test_setup_keeps_a_former_launcher_outside_the_managed_user_bin(self):
        shared = self.root / "shared-bin"
        shared.mkdir()
        launcher = shared / "rtk"
        script = f'#!/bin/sh\nexec {shlex.quote(str(self.home / "bin/rtk"))} "$@"\n'
        launcher.write_text(script)
        launcher.chmod(0o755)
        self.env["PATH"] = os.pathsep.join((str(shared), str(self.bin)))
        result = self.installer_command()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f"Different RTK executable at {launcher}", result.stderr)
        self.assertEqual(launcher.read_text(), script)
        self.assertFalse((self.bin / "rtk").exists())
        self.assertFalse(self.home.exists())
