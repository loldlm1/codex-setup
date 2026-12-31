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

    def installer_command(self, *args, cli=None):
        for name in ("git", "gh"):
            entry = self.bin / name
            if not entry.is_symlink():
                entry.symlink_to(shutil.which(name))
        env = self.env | {"CODEX_SETUP_CLI": str(cli or Path(shutil.which("codex")).resolve()),
                          "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0"}
        return subprocess.run([sys.executable, SOURCE / "setup.py", *args], cwd=self.root,
                              env=env, text=True, capture_output=True, timeout=220)

    def replace_during_configuration(self, path, contents, mode=0o755):
        replacement = self.root / "replacement"
        replacement.write_bytes(contents)
        replacement.chmod(mode)
        cli = self.root / "codex"
        cli.write_text(f"""#!/bin/sh
if [ "$*" = app-server ] && [ -f {shlex.quote(str(replacement))} ]; then
    /bin/mv {shlex.quote(str(replacement))} {shlex.quote(str(path))}
fi
exec {shlex.quote(shutil.which("codex"))} "$@"
""")
        cli.chmod(0o755)
        return self.installer_command(cli=cli)

    def test_explicit_update_check_reports_versions_and_unknowns_without_installing(self):
        self.executable("gh", "gh version 2.107.0")
        before = sorted(self.root.rglob("*"))
        result = self.command("--check-updates", transport="""
            def respond(request, timeout):
                url = request.full_url
                assert request.get_method() == "GET"
                assert request.get_header("Authorization") is None
                if url == "https://api.github.com/repos/cli/cli/releases/latest":
                    return io.BytesIO(b'{"tag_name":"v2.108.0"}')
                if url == "https://api.github.com/repos/openai/codex/releases/latest":
                    return io.BytesIO(b'{"tag_name":"rust-v0.179.0"}')
                raise OSError("offline")
        """)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("GitHub CLI: installed 2.107.0; reviewed 2.108.0; upstream 2.108.0", result.stdout)
        self.assertIn("Codex CLI: installed unknown; reviewed 0.179.0; upstream 0.179.0", result.stdout)
        self.assertIn("RTK: installed unknown; reviewed 1.4.0; upstream unknown", result.stdout)
        self.assertIn("Matt: installed unknown; reviewed 1.3.2", result.stdout)
        self.assertIn("GitHub CLI security fixes require 2.108.0 or later.", result.stdout)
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
                    return io.BytesIO(b'{"info":{"version":"0.9.131"}}')
                if request.full_url == "https://api.github.com/repos/ChromeDevTools/chrome-devtools-mcp/releases/latest":
                    return io.BytesIO(b'{"tag_name":"chrome-devtools-mcp-v1.17.0"}')
                raise OSError("offline")
        """)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Graphify: installed 0.9.112; reviewed 0.9.131; upstream 0.9.131", result.stdout)
        self.assertIn("0.9.115", result.stdout)
        self.assertIn("Chrome DevTools MCP: installed unknown; reviewed 1.17.0; upstream 1.17.0", result.stdout)
        self.assertIn("Chrome DevTools MCP registered npx version: 1.10.1", result.stdout)

    def test_update_check_recognizes_an_absolute_npx_path_for_chrome(self):
        self.home.mkdir()
        config = self.home / "config.toml"
        marker = self.root / "launcher-ran"
        for command, expected in ((str(self.bin / "npx"), "1.10.1"), (str(self.bin / "custom-npx"), "unknown"),
                                  ("./npx", "unknown"), ("tools/npx", "unknown"), ("npx", "1.10.1")):
            with self.subTest(launcher=command):
                launcher = (self.bin if command == "npx" else self.root) / command
                launcher.parent.mkdir(exist_ok=True)
                launcher.write_text(f"#!/bin/sh\n: > {shlex.quote(str(marker))}\n")
                launcher.chmod(0o755)
                registration = (
                    f'[mcp_servers.chrome_devtools]\ncommand = "{command}"\n'
                    'args = ["-y", "chrome-devtools-mcp@1.10.1", "--isolated"]\n')
                config.write_text(registration)
                result = self.command("--check-updates", transport="""
                    def respond(request, timeout):
                        raise OSError("offline")
                """)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(f"Chrome DevTools MCP registered npx version: {expected}", result.stdout)
                self.assertEqual(config.read_text(), registration)
                self.assertFalse(marker.exists())

    def previous_rtk(self, version):
        name = "rtk-oss-x86_64-unknown-linux-musl.tar.gz"
        checksum = {
            "1.2.0": "a28407dc13038bdc9c2a1f5a047b0c636e0c1d495b15523576e2adb992a06a17",
            "1.3.0": "e24a74d05cc66fe7e4eaa31421198314bbb68ad434570141808c58ee2bf4035a",
        }[version]
        with urllib.request.urlopen(f"https://github.com/rtk-ai/rtk/releases/download/v{version}/{name}",
                                   timeout=60) as response:
            archive = response.read()
        self.assertEqual(hashlib.sha256(archive).hexdigest(), checksum)
        cache = self.user / f".cache/codex-setup/v{version}" / name
        cache.parent.mkdir(parents=True)
        cache.write_bytes(archive)
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as package:
            return package.extractfile("rtk").read()

    def install_previous_rtk(self, version):
        previous = self.previous_rtk(version)
        binary = self.bin / "rtk"
        binary.write_bytes(previous)
        binary.chmod(0o755)
        return binary, previous

    @unittest.skipUnless((platform.system(), platform.machine()) == ("Linux", "x86_64"),
                         "the RTK transition fixture uses the supported Ubuntu x86-64 asset")
    def test_setup_upgrades_verified_previous_rtk_and_preserves_a_recovery_copy(self):
        binary, previous = self.install_previous_rtk("1.2.0")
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
        self.assertIn(f"Save the previous RTK executable and install reviewed RTK 1.4.0 at {binary}.",
                      preview.stdout)
        self.assertEqual(binary.read_bytes(), previous)
        self.assertFalse((self.home / ".codex-setup").exists())
        result = self.installer_command()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("RTK 1.4.0", result.stdout)
        self.assertEqual(hashlib.sha256(binary.read_bytes()).hexdigest(),
                         "faf20ef02acf73d62a9201936423a556f02ca4735277d87bea4523dcbc76daf2")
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

    @unittest.skipUnless((platform.system(), platform.machine()) == ("Linux", "x86_64"),
                         "the RTK transition fixture uses the supported Ubuntu x86-64 asset")
    def test_rollback_walks_back_through_an_existing_rtk_1_3_installation(self):
        binary, previous = self.install_previous_rtk("1.3.0")
        state = self.home / ".codex-setup"
        backup = state / "previous-rtk/v1.2.0/rtk"
        backup.parent.mkdir(parents=True, mode=0o700)
        earlier = self.previous_rtk("1.2.0")
        backup.write_bytes(earlier)
        backup.chmod(0o600)
        # Setup 2.1 recorded the prior version only, and always installed RTK 1.3.0.
        receipt = {"version": "2.1.0", "source_commit": "a" * 40, "attempt": "completed"}
        undo = json.dumps({"previous": {}, "files": {}, "rtk": [str(binary), "1.2.0"],
                           "installed": hashlib.sha256(json.dumps(receipt).encode()).hexdigest()}).encode()
        receipt["recovery"] = hashlib.sha256(undo).hexdigest()
        record = state / "recovery" / (receipt["recovery"] + ".json")
        record.parent.mkdir(mode=0o700)
        record.write_bytes(undo)
        record.chmod(0o600)
        (state / "last-success.json").write_text(json.dumps(receipt))
        guide = self.home / "AGENTS.md"
        guide.write_text("Prior guidance\n")

        preview = self.installer_command("--dry-run")
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertIn("install reviewed RTK 1.4.0", preview.stdout)
        self.assertEqual(binary.read_bytes(), previous)
        result = self.installer_command()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b"1.4.0", subprocess.check_output([binary, "--version"], env=self.env))
        self.assertIn("## Delegation", guide.read_text())
        current = binary.read_bytes()
        for expected, replacement in ((previous, earlier), (earlier, current)):
            # A different verified release is still a later edit to this installation.
            installed = binary.read_bytes()
            binary.write_bytes(replacement)
            stopped = self.installer_command("--rollback")
            self.assertNotEqual(stopped.returncode, 0)
            self.assertIn("Reconcile later changes", stopped.stderr)
            self.assertEqual(binary.read_bytes(), replacement)
            binary.write_bytes(installed)

            restored = self.installer_command("--rollback")
            self.assertEqual(restored.returncode, 0, restored.stderr)
            self.assertEqual(binary.read_bytes(), expected)
            self.assertEqual(guide.read_text(), "Prior guidance\n")

    @unittest.skipUnless((platform.system(), platform.machine()) == ("Linux", "x86_64"),
                         "the RTK transition fixture uses the supported Ubuntu x86-64 asset")
    def test_setup_stops_if_shared_rtk_changes_during_configuration(self):
        binary = self.bin / "rtk"
        previous = self.previous_rtk("1.3.0")
        earlier = self.previous_rtk("1.2.0")

        def interrupt(home):
            self.env["CODEX_HOME"] = str(home)
            stopped = self.replace_during_configuration(binary, earlier)
            self.assertNotEqual(stopped.returncode, 0)
            self.assertIn("RTK changed during setup", stopped.stderr)
            self.assertEqual(binary.read_bytes(), earlier)
            self.assertFalse((home / ".codex-setup/last-success.json").exists())
            self.assertFalse((home / "hooks.json").exists())

        interrupt(self.root / "fresh")
        restored = self.installer_command("--rollback")
        self.assertEqual(restored.returncode, 0, restored.stderr)
        self.assertEqual(binary.read_bytes(), earlier)

        self.home.mkdir()
        guide = self.home / "AGENTS.md"
        guide.write_text("Prior guidance\n")
        binary.write_bytes(previous)
        binary.chmod(0o755)
        interrupt(self.home)
        refused = self.installer_command("--rollback")
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("Reconcile later changes", refused.stderr)
        self.assertEqual(binary.read_bytes(), earlier)
        binary.write_bytes(previous)
        restored = self.installer_command("--rollback")
        self.assertEqual(restored.returncode, 0, restored.stderr)
        self.assertEqual(binary.read_bytes(), previous)
        self.assertEqual(guide.read_text(), "Prior guidance\n")

    @unittest.skipUnless((platform.system(), platform.machine()) == ("Linux", "x86_64"),
                         "the RTK transition fixture uses the supported Ubuntu x86-64 asset")
    def test_retry_preserves_original_rtk_and_requires_the_recorded_target(self):
        binary, previous = self.install_previous_rtk("1.3.0")
        archive = self.user / ".cache/codex-setup/v1.4.0/rtk-oss-x86_64-unknown-linux-musl.tar.gz"
        archive.parent.mkdir(parents=True)
        pending = self.home / ".codex-setup/pending-release.json"

        def interrupt_upgrade():
            archive.write_bytes(b"interrupted download")
            self.assertIn("RTK checksum mismatch", self.installer_command().stderr)
            archive.unlink()
            return pending.read_bytes()

        def resume_and_rollback():
            resumed = self.installer_command()
            self.assertEqual(resumed.returncode, 0, resumed.stderr)
            self.assertIn(b"1.4.0", subprocess.check_output([binary, "--version"], env=self.env))
            installed = binary.read_bytes()
            restored = self.installer_command("--rollback")
            self.assertEqual(restored.returncode, 0, restored.stderr)
            self.assertEqual(binary.read_bytes(), previous)
            return installed

        before = interrupt_upgrade()
        replacement = self.previous_rtk("1.2.0")
        binary.write_bytes(replacement)
        stopped = self.installer_command()
        self.assertNotEqual(stopped.returncode, 0)
        self.assertIn("Reconcile later changes", stopped.stderr)
        self.assertEqual(pending.read_bytes(), before)
        self.assertEqual(binary.read_bytes(), replacement)
        binary.unlink()
        stopped = self.installer_command()
        self.assertNotEqual(stopped.returncode, 0)
        self.assertIn("Reconcile later changes", stopped.stderr)
        self.assertEqual(pending.read_bytes(), before)
        self.assertFalse(binary.exists())

        binary.write_bytes(previous)
        binary.chmod(0o755)
        installed = resume_and_rollback()

        # A reviewed release elsewhere on PATH cannot complete this upgrade.
        before = interrupt_upgrade()
        other = self.root / "shared-bin/rtk"
        other.parent.mkdir()
        other.write_bytes(installed)
        other.chmod(0o755)
        self.env["PATH"] = os.pathsep.join((str(other.parent), str(self.bin)))
        stopped = self.installer_command()
        self.assertNotEqual(stopped.returncode, 0)
        self.assertIn("Reconcile RTK location", stopped.stderr)
        self.assertEqual(pending.read_bytes(), before)
        self.assertEqual(binary.read_bytes(), previous)

        other.unlink()
        binary.write_bytes(installed)
        stopped = self.replace_during_configuration(other, installed)
        self.assertNotEqual(stopped.returncode, 0)
        self.assertIn("RTK changed during setup", stopped.stderr)
        self.assertEqual(binary.read_bytes(), installed)
        other.unlink()

        backup = self.home / ".codex-setup/previous-rtk/v1.3.0/rtk"
        stopped = self.replace_during_configuration(backup, replacement, 0o600)
        self.assertNotEqual(stopped.returncode, 0)
        self.assertIn("Reconcile RTK recovery copy", stopped.stderr)
        self.assertEqual(backup.read_bytes(), replacement)
        self.assertEqual(binary.read_bytes(), installed)
        backup.write_bytes(previous)
        resume_and_rollback()

    @unittest.skipUnless((platform.system(), platform.machine()) == ("Linux", "x86_64"),
                         "the RTK transition fixture uses the supported Ubuntu x86-64 asset")
    def test_interrupted_older_rtk_upgrade_keeps_its_original_rollback(self):
        binary, _ = self.install_previous_rtk("1.3.0")
        state = self.home / ".codex-setup"
        backup = state / "legacy-launchers/rtk"
        backup.parent.mkdir(parents=True, mode=0o700)
        launcher = f'#!/bin/sh\nexec {shlex.quote(str(self.home / "bin/rtk"))} "$@"\n'.encode()
        backup.write_bytes(launcher)
        backup.chmod(0o600)
        pending = state / "pending-release.json"
        undo = {"previous": {}, "files": {}, "rtk": [str(binary), "legacy"]}
        checksum = hashlib.sha256(json.dumps(undo).encode()).hexdigest()
        pending.write_text(json.dumps({"pending": undo, "sha256": checksum}))
        pending.chmod(0o600)
        before = pending.read_bytes()

        stopped = self.installer_command()
        self.assertNotEqual(stopped.returncode, 0)
        self.assertIn("--rollback", stopped.stderr)
        self.assertEqual(pending.read_bytes(), before)
        restored = self.installer_command("--rollback")
        self.assertEqual(restored.returncode, 0, restored.stderr)
        self.assertEqual(binary.read_bytes(), launcher)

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
        cache = self.user / ".cache/codex-setup/v1.4.0/rtk-oss-x86_64-unknown-linux-musl.tar.gz"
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
