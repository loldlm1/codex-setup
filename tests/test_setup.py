"""Public installer checks. The real Codex CLI and release downloads require network."""
import errno
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
import unittest

SOURCE = Path(__file__).resolve().parents[1]
RELEASE = "3.0.0"
MATT_COMMIT = "a4351dd7ce7ab86cc94a183efb05abaccbae2470"
codex_command = shutil.which("codex")
assert codex_command, "Setup tests require the standalone Codex CLI on PATH"
CODEX = Path(codex_command).resolve()


class Setup(unittest.TestCase):
    @staticmethod
    def cleanup_fixture(temporary):
        try:
            temporary.cleanup()
        except OSError as error:
            if error.errno != errno.ENOTEMPTY:
                raise
            # Native marketplace staging can reappear during teardown.
            time.sleep(0.1)
            temporary.cleanup()

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.cleanup_fixture, temporary)
        self.root = Path(temporary.name)
        self.source = SOURCE
        self.home = self.root / "selected"
        self.user = self.root / "user"
        self.user.mkdir()
        self.env = os.environ | {
            "HOME": str(self.user), "CODEX_HOME": str(self.home),
            "CODEX_SETUP_CLI": str(CODEX),
            "XDG_CACHE_HOME": str(self.user / ".cache"),
            "XDG_CONFIG_HOME": str(self.user / ".config"),
            "XDG_DATA_HOME": str(self.user / ".local/share"),
            "XDG_STATE_HOME": str(self.user / ".local/state"),
        }
        self.env.pop("CONTEXT7_API_KEY", None)
        # A reviewed update may replace a recognized RTK binary. Keep host RTK
        # off the installer's PATH while preserving access to its other tools.
        tools = self.root / "fixture-tools"
        tools.mkdir()
        search_path = os.pathsep.join(part for part in self.env["PATH"].split(os.pathsep)
                                      if not (Path(part) / "rtk").is_file())
        for name in ("git", "gh", "uv", "uvx"):
            executable = shutil.which(name)
            if executable and not shutil.which(name, path=search_path):
                (tools / name).symlink_to(Path(executable).resolve())
        self.env["PATH"] = os.pathsep.join((str(self.user / ".local/bin"), str(tools), search_path))

    def run_command(self, *args, check=True, input=None):
        return subprocess.run(args, cwd=self.root, env=self.env, check=check,
                              text=True, capture_output=True, input=input)

    def update(self, *args, check=True):
        result = self.run_command(sys.executable, self.source / "setup.py", *args, check=False)
        if check:
            self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def status(self):
        return self.run_command(sys.executable, self.source / "setup.py", "--status").stdout

    def test_setup_loads_its_own_installer_package(self):
        packages = self.root / "installed-packages"
        package = packages / "installer"
        package.mkdir(parents=True)
        (package / "__init__.py").write_text('raise RuntimeError("unrelated installer package")\n')
        self.env["PYTHONPATH"] = str(packages)
        result = self.run_command(sys.executable, self.source / "setup.py", "--status", check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Current checkout version:", result.stdout)

    def test_check_reports_all_missing_prerequisites_without_creating_a_home(self):
        self.env["PATH"] = str(self.root / "no-tools")
        del self.env["CODEX_SETUP_CLI"]
        result = self.run_command(sys.executable, self.source / "setup.py", "--check", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Git:", result.stderr)
        self.assertIn("apt install git", result.stderr)
        self.assertIn("GitHub CLI:", result.stderr)
        self.assertIn("cli.github.com", result.stderr)
        self.assertIn("Codex CLI:", result.stderr)
        self.assertIn("CODEX_SETUP_CLI", result.stderr)
        self.assertFalse(self.home.exists())
        self.assertEqual(list(self.user.iterdir()), [])

    def test_check_verifies_local_tools_without_sign_in_or_a_home(self):
        result = self.run_command(sys.executable, self.source / "setup.py", "--check", check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Python:", result.stdout)
        self.assertIn("Git: git version ", result.stdout)
        self.assertIn("GitHub CLI: gh version ", result.stdout)
        self.assertIn("Codex CLI: codex-cli ", result.stdout)
        self.assertFalse(self.home.exists())
        self.assertEqual(list(self.user.iterdir()), [])

    def test_check_rejects_git_without_required_checkout_support(self):
        executable = self.root / "fixture-tools/git"
        executable.unlink(missing_ok=True)
        executable.write_text('#!/bin/sh\nif [ "$1" = "--version" ]; then echo "git version 2.20.1"; exit 0; fi\n'
                              'exit 129\n')
        executable.chmod(0o700)
        result = self.update("--check", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Git: executable is incompatible", result.stderr)
        self.assertFalse(self.home.exists())

    def test_dry_run_shows_fresh_home_changes_and_matches_apply(self):
        preview = self.update("--dry-run")
        for change in (f"Create {self.home / 'AGENTS.md'}",
                       "Set sandbox_mode = workspace-write", "Set approval_policy = on-request",
                       "Matt", "RTK"):
            self.assertIn(change, preview.stdout)
        self.assertNotIn(f"Create {self.home / 'workflow/chat-project.md'}", preview.stdout)
        self.assertFalse(self.home.exists())
        self.assertEqual(list(self.user.iterdir()), [])
        self.update()
        self.assertTrue((self.home / "AGENTS.md").is_file())
        self.assertFalse((self.home / "workflow/chat-project.md").exists())
        self.assertFalse((self.home / "chat-project").exists())
        self.assertFalse((self.home / ".env").exists())
        config = tomllib.loads((self.home / "config.toml").read_text())
        self.assertEqual(config["sandbox_mode"], "workspace-write")
        self.assertEqual(config["approval_policy"], "on-request")

    def test_private_images_preview_and_guided_creation_are_independent(self):
        private = self.home / ".private/images.env"
        preview = self.update("--dry-run", "--create-private", "images")
        self.assertIn(f"Create {private}", preview.stdout)
        self.assertIn("OPENAI_API_KEY", preview.stdout)
        self.assertFalse(self.home.exists())
        # Safe defaults, apply, decline general tools and prepare images.
        self.run_command(sys.executable, self.source / "setup.py", "--configure", input="\n\n\n\ny\n\ny\n")
        self.assertFalse((self.home / ".env").exists())
        self.assertEqual(private.parent.stat().st_mode & 0o777, 0o700)
        self.assertEqual(private.stat().st_mode & 0o777, 0o600)
        self.assertEqual(private.read_bytes(), (self.home / "workflow/templates/images.env.example").read_bytes())
        self.assertIn("OPENAI_API_KEY: missing", self.status())

    def test_private_images_rejects_replaced_or_linked_directory_before_creation(self):
        directory = self.home / ".private"
        directory.mkdir(mode=0o700, parents=True)
        refused = self.update_with_audit("""
            def audit(event, args):
                if event == "builtins.input" and "Apply these changes" in args[0]:
                    path = Path(os.environ["CODEX_HOME"]) / ".private"
                    path.rename(path.with_name("old"))
                    path.mkdir(mode=0o700)
        """, "--configure", "--create-private", "images", input="\n\n\ny\n")
        self.assertNotEqual(refused.returncode, 0)
        self.assertFalse((directory / "images.env").exists())
        directory.rmdir()
        directory.symlink_to(self.home / "old")
        refused = self.update("--dry-run", "--create-private", "images", check=False)
        self.assertNotEqual(refused.returncode, 0)
        self.assertTrue(directory.is_symlink())
        self.assertFalse((directory / "images.env").exists())
        directory.unlink()
        refused = self.update_with_audit("""
            def audit(event, args):
                if event == "os.mkdir" and Path(args[0]).name == ".private":
                    home = Path(os.environ["CODEX_HOME"])
                    home.rename(home.with_name("moved"))
                    home.mkdir(mode=0o700)
        """, "--create-private", "images")
        self.assertNotEqual(refused.returncode, 0)
        self.assertFalse(directory.exists())

    def test_private_creation_never_connects_the_image_key_to_a_dangling_tools_link(self):
        self.home.mkdir()
        images = self.home / ".private/images.env"
        tools = self.home / ".env"
        tools.symlink_to(".private/images.env")
        refused = self.update("--dry-run", "--create-private", "images", check=False)
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn(".env", refused.stderr)
        tools.unlink()
        (self.home / "local").touch()
        refused = self.update_with_audit("""
            def audit(event, args):
                if event == "builtins.input" and "Apply these changes" in args[0]:
                    (Path(os.environ["CODEX_HOME"]) / ".env").symlink_to(".private/images.env")
        """, "--configure", "--create-private", "images", input="\n\n\ny\n")
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn(".env", refused.stderr)
        self.assertFalse(images.exists())
        self.assertEqual(tools.readlink(), Path(".private/images.env"))

    def test_private_images_preserves_a_save_or_link_at_publication(self):
        images = self.home / ".private/images.env"
        target = self.root / "managed.env"
        contents = "OPENAI_API_KEY=synthetic-late-save\n"
        target.write_text(contents)
        for link in (False, True):
            refused = self.update_with_audit(f"""
                path = Path(os.environ["CODEX_HOME"]) / ".private/images.env"
                target = Path.cwd() / "managed.env"
                def audit(event, args):
                    if event == "os.link" and Path(args[1]).name == path.name:
                        if {link}:
                            path.symlink_to(target)
                        else:
                            path.write_bytes(target.read_bytes())
            """, "--create-private", "images")
            self.assertNotEqual(refused.returncode, 0)
            self.assertIn(str(images), refused.stderr)
            self.assertNotIn("synthetic-late-save", refused.stdout + refused.stderr)
            self.assertEqual(images.read_text(), contents)
            if link:
                self.assertEqual(images.readlink(), target)
            images.unlink()
        self.assertEqual(target.read_text(), contents)

    def test_private_images_key_alone_enables_persistent_unlimited_tasks_and_stories(self):
        private = self.home / ".private/images.env"
        private.parent.mkdir(mode=0o700, parents=True)
        private.touch(mode=0o600)
        contents = "OPENAI_API_KEY=synthetic-local\n"
        private.write_text(contents)
        result = self.update("--image-preferences")
        self.assertCountEqual(result.stdout.splitlines(), [
            "IMAGE_BILLING_SCOPE=both", "IMAGE_BUDGET_USD=unlimited",
            "IMAGE_SPENDING_AUTHORIZATION=persistent",
        ])
        status = self.status()
        self.assertIn("persistent", status)
        self.assertIn("unlimited", status)
        self.assertNotIn("synthetic-local", status + result.stderr)
        self.assertEqual(private.read_text(), contents)

    def test_private_images_template_spending_depends_on_the_private_key(self):
        private = self.home / ".private/images.env"
        self.env["OPENAI_API_KEY"] = "synthetic-ambient"
        created = self.update("--create-private", "images")
        self.assertIn("unlimited", created.stdout)
        template = private.read_text()
        (self.home / ".env").write_text("OPENAI_API_KEY=synthetic-shared\n")
        for key in ("", "synthetic-local", "'  '"):
            private.write_text(template.replace("OPENAI_API_KEY=", f"OPENAI_API_KEY={key}"))
            settings = self.update("--image-preferences").stdout
            self.assertNotIn("synthetic", settings)
            self.assertIn("IMAGE_ORDER=automatic", settings)
            self.assertIn("IMAGE_PRIORITY=balanced", settings)
            self.assertIn("IMAGE_MAX_PARALLEL=1", settings)
            if key == "synthetic-local":
                self.assertIn("IMAGE_BILLING_SCOPE=both", settings)
                self.assertIn("IMAGE_BUDGET_USD=unlimited", settings)
                self.assertIn("IMAGE_SPENDING_AUTHORIZATION=persistent", settings)
            else:
                self.assertIn("IMAGE_BILLING_SCOPE=none", settings)
                self.assertIn("disabled", self.status())
                refused = self.update("--image-budget", "open", "task", "catalog", "0.10", check=False)
                self.assertNotEqual(refused.returncode, 0)

    def test_private_images_only_exposes_validated_preferences(self):
        private = self.home / ".private/images.env"
        private.parent.mkdir(mode=0o700, parents=True)
        private.touch(mode=0o600)
        sentinel = "synthetic-image-sentinel"
        for order in ("automatic", "native-first", "api-first"):
            choices = (f"IMAGE_ORDER={order}\nIMAGE_PRIORITY=latency\nIMAGE_INTEGRATIONS=api\n"
                       "IMAGE_MAX_PARALLEL=2\nIMAGE_BILLING_SCOPE=story\nIMAGE_BUDGET_USD=1.25\n")
            private.write_text(choices + f"OPENAI_API_KEY={sentinel}\nUNRELATED={sentinel}\n")
            result = self.update("--image-preferences")
            self.assertCountEqual(result.stdout.splitlines(), choices.splitlines() +
                                  ["IMAGE_SPENDING_AUTHORIZATION=persistent"])
            status = self.status()
            self.assertIn("OPENAI_API_KEY: configured", status)
            self.assertIn("capped", status)
            self.assertNotIn("1.25", status)
            self.assertNotIn(sentinel, status + result.stderr)
        for setting in (f"IMAGE_ORDER={sentinel}", f"IMAGE_BUDGET_USD={sentinel}", "IMAGE_ORDER=$(touch marker)",
                        f"IMAGE_SPENDING_AUTHORIZATION={sentinel}", "IMAGE_ORDER=automatic\nIMAGE_ORDER=api-first"):
            private.write_text(f"OPENAI_API_KEY={sentinel}\n{setting}\n")
            refused = self.update("--image-preferences", check=False)
            self.assertNotEqual(refused.returncode, 0)
            self.assertNotIn(sentinel, refused.stdout + refused.stderr + self.status())
            self.assertFalse((self.root / "marker").exists())

    def test_private_images_only_accepts_budgets_the_launcher_can_open(self):
        private = self.home / ".private/images.env"
        private.parent.mkdir(mode=0o700, parents=True)
        private.touch(mode=0o600)
        for limit in ("0.0000000001", "1000000000000", "Infinity", "nan", "1e2", "-1"):
            private.write_text(f"OPENAI_API_KEY=synthetic-local\nIMAGE_BUDGET_USD={limit}\n")
            self.assertNotEqual(self.update("--image-preferences", check=False).returncode, 0)
            self.assertIn("OPENAI_API_KEY: unchecked", self.status())
            self.assertNotEqual(self.update("--image-budget", "open", "task", "logo", check=False).returncode, 0)
        private.write_text("OPENAI_API_KEY=synthetic-local\nIMAGE_BUDGET_USD=0.000000001\n")
        self.update("--image-budget", "open", "task", "logo")
        report = json.loads(self.update("--image-budget", "show", "logo").stdout)
        self.assertEqual(report["limit_usd"], "0.000000001")

    def test_private_images_status_preserves_disabled_settings_with_a_key(self):
        private = self.home / ".private/images.env"
        private.parent.mkdir(mode=0o700, parents=True)
        private.touch(mode=0o600)
        for preference in ("IMAGE_BUDGET_USD=0.00", "IMAGE_BILLING_SCOPE=none", "IMAGE_INTEGRATIONS=native"):
            private.write_text(f"OPENAI_API_KEY=synthetic-local\n{preference}\n")
            self.assertIn("Paid image requests disabled", self.status())
            self.assertIn(preference, self.update("--image-preferences").stdout)

    def test_private_images_partial_preferences_agree_at_selection_and_launch(self):
        self.update("--create-private", "images")
        private = self.home / ".private/images.env"
        private.write_text("IMAGE_BUDGET_USD=0.25\nIMAGE_BILLING_SCOPE=task\nOPENAI_API_KEY=synthetic-key\n")
        helper = self.home / "skills/.system/imagegen/scripts/image_gen.py"
        helper.parent.mkdir(parents=True, exist_ok=True)
        helper.write_text('from pathlib import Path\nPath("started").touch()\n')
        brief = self.root / "brief.json"
        brief.write_text(json.dumps({
            "kind": "creative", "format": "png", "approved_routes": ["native", "api"],
            "api_authorized": True, "remaining_budget_usd": "0.25",
            "routes": {"native": {"available": True, "formats": ["png"], "suitable": True},
                       "api": {"available": True, "formats": ["png"], "suitable": True, "key_configured": True,
                               "estimated_cost_usd": "0.10", "verified_advantage": ["balanced"]}},
        }))
        preferences = self.update("--image-preferences").stdout
        route = self.run_command(sys.executable, self.home / "workflow/image_route.py", brief,
                                 "--preferences-stdin", input=preferences)
        self.assertEqual(json.loads(route.stdout)["route"], "api")
        self.update("--image-budget", "open", "task", "catalog", "0.25")
        self.update("--authorized-image", "catalog", "day", "day-1", "0.10", "generate", "--prompt", "synthetic")
        self.assertTrue((self.root / "started").exists())

    def test_private_images_confines_selected_key_to_the_authorized_helper(self):
        import hashlib
        sentinel = "synthetic-image-sentinel"
        setup_env = self.env.copy()
        self.env.update(OPENAI_API_KEY="unrelated", OPENAI_BASE_URL="https://invalid.invalid/",
                        OPENAI_PROJECT_ID="unrelated", HTTPS_PROXY="unrelated")
        private = self.home / ".private/images.env"
        private.parent.mkdir(mode=0o700, parents=True)
        target = self.root / "selected-project"
        target.touch(mode=0o600)
        private.symlink_to(target)
        choices = ("IMAGE_INTEGRATIONS=api\nIMAGE_BUDGET_USD=0.25\nIMAGE_BILLING_SCOPE=task\n"
                   "OPENAI_BASE_URL=https://invalid.invalid/\n")
        original = choices + f"OPENAI_API_KEY={sentinel}\n"
        private.write_text(original)
        helper = self.home / "skills/.system/imagegen/scripts/image_gen.py"
        helper.parent.mkdir(parents=True)
        helper.write_text(f"""import hashlib, os, sys
from pathlib import Path
key = os.environ["OPENAI_API_KEY"]
assert hashlib.sha256(key.encode()).hexdigest() == "{hashlib.sha256(sentinel.encode()).hexdigest()}"
assert key not in str(sys.argv)
assert "OPENAI_PROJECT_ID" not in os.environ and "HTTPS_PROXY" not in os.environ
assert os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1") == "https://api.openai.com/v1"
print(key)
print(key, file=sys.stderr)
Path("observed").write_text(" ".join(sys.argv[1:]))
sys.exit(1 if "fail" in sys.argv else 0)
""")
        observed = self.root / "observed"
        self.update("--image-budget", "open", "task", "catalog", "0.25")
        args = ("--authorized-image", "catalog", "day", "day-1", "0.10", "generate", "--prompt", "synthetic")
        # Observe a sibling worker started at the same process boundary.
        result = self.update_with_audit("""
            import subprocess
            def audit(event, args):
                if event == "subprocess.Popen" and "generate" in args[1]:
                    subprocess.run([sys.executable, "-c",
                        'import os; assert os.environ["OPENAI_API_KEY"] == "unrelated"; print("worker checked")'],
                        check=True)
        """, *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("worker checked", result.stdout)
        self.assertEqual(observed.read_text(), "generate --prompt synthetic")
        failure = self.update(*args[:2], "night", "night-1", *args[4:-1], "fail", check=False)
        self.assertNotEqual(failure.returncode, 0)
        self.assertEqual(observed.read_text(), "generate --prompt fail")
        observed.unlink()
        self.env = setup_env
        repeated = self.update_with_audit(f"""
            def audit(event, args):
                if event == "subprocess.Popen" and "{sentinel}" in str((args[1], args[3], os.environ)):
                    raise RuntimeError("Image credential exposed to another process")
        """, "--create-private", "images", "--create-private", "tools")
        self.assertEqual(repeated.returncode, 0, repeated.stderr)
        self.assertFalse(observed.exists())
        self.assertEqual(private.readlink(), target)
        self.assertEqual(target.read_text(), original)
        for run in (result, failure, repeated):
            self.assertNotIn(sentinel, run.stdout + run.stderr)
        for folder in (".codex-setup", "workflow"):
            for record in (self.home / folder).rglob("*"):
                if record.is_file():
                    self.assertNotIn(sentinel.encode(), record.read_bytes())

    def test_private_images_missing_or_disabled_api_never_runs_the_helper(self):
        self.env["OPENAI_API_KEY"] = "inherited-key"
        helper = self.home / "skills/.system/imagegen/scripts/image_gen.py"
        helper.parent.mkdir(parents=True)
        helper.write_text('from pathlib import Path\nPath("started").touch()\n')
        private = self.home / ".private/images.env"
        private.parent.mkdir(mode=0o700)
        private.touch(mode=0o600)
        choices = ("IMAGE_INTEGRATIONS=api\nIMAGE_BUDGET_USD=1.00\nIMAGE_BILLING_SCOPE=story\n"
                   "OPENAI_API_KEY=synthetic-secret\n")
        private.write_text(choices)
        self.update("--image-budget", "open", "story", "catalog", "0.25")
        args = ("--authorized-image", "catalog", "day", "day-1", "0.10", "generate", "--prompt", "synthetic")
        for value in (choices.replace("api", "native"), choices.replace("story", "none"),
                      choices.replace("1.00", "0.00"), choices.replace("synthetic-secret", ""),
                      choices + "IMAGE_SPENDING_AUTHORIZATION=manual\n"):
            private.write_text(value)
            opened = self.update("--image-budget", "open", "story", "other", check=False)
            self.assertNotEqual(opened.returncode, 0)
            failure = self.update(*args, check=False)
            self.assertNotEqual(failure.returncode, 0)
            self.assertNotIn("synthetic-secret", failure.stdout + failure.stderr)
        private.unlink()
        self.assertNotEqual(self.update(*args, check=False).returncode, 0)
        private.touch(mode=0o600)
        private.write_text(choices)
        for command in (args + ("--dry-run",), args + ("--dry",), args + ("--help",),
                        (*args[:5], "other"), ("--dry-run", *args), ("--authorized-image", "generate", "--prompt", "synthetic")):
            self.assertNotEqual(self.update(*command, check=False).returncode, 0)
        (self.home / ".env").symlink_to(private)
        self.assertNotEqual(self.update(*args, check=False).returncode, 0)
        (self.home / ".env").unlink()
        private.chmod(0o644)
        self.assertNotEqual(self.update(*args, check=False).returncode, 0)
        self.assertFalse((self.root / "started").exists())

    def test_interrupted_private_creation_never_leaves_a_second_name_for_later_edits(self):
        options = ("--create-private", "tools", "--create-private", "images")
        stopped = self.update_with_audit("""
            tools = Path(os.environ["CODEX_HOME"]) / ".env"
            def audit(event, args):
                if tools.exists():
                    os._exit(79)
        """, *options)
        self.assertEqual(stopped.returncode, 79, stopped.stderr)
        tools = self.home / ".env"
        self.assertEqual(tools.stat().st_nlink, 1)
        self.assertEqual(tools.stat().st_mode & 0o777, 0o600)
        self.assertEqual(tools.read_bytes(), (self.home / "workflow/templates/.env.example").read_bytes())
        contents = "CONTEXT7_API_KEY=synthetic-managed-key\nUNRELATED=keep\n"
        tools.write_text(contents)
        retry = self.update(*options)
        self.assertIn(str(tools), retry.stdout)
        self.assertIn("workflow/templates/.env.example", retry.stdout)
        self.assertEqual(tools.read_text(), contents)
        images = self.home / ".private/images.env"
        self.assertEqual(images.read_bytes(), (self.home / "workflow/templates/images.env.example").read_bytes())

    def test_private_tools_preview_and_opt_in_creation(self):
        private = self.home / ".env"
        preview = self.update("--dry-run", "--create-private", "tools")
        self.assertIn(f"Create {private}", preview.stdout)
        self.assertIn("CONTEXT7_API_KEY", preview.stdout)
        self.assertFalse(self.home.exists())
        self.update("--create-private", "tools")
        self.assertEqual(private.stat().st_mode & 0o777, 0o600)
        self.assertIn("CONTEXT7_API_KEY", private.read_text())
        self.assertEqual(self.home.stat().st_mode & 0o777, 0o700)
        self.assertTrue((self.home / "workflow/templates/.env.example").is_file())
        self.assertIn("CONTEXT7_API_KEY: missing", self.status())
        original = private.read_bytes()
        self.update("--create-private", "tools")
        self.assertEqual(private.read_bytes(), original)

    def test_private_tools_preserves_operator_symlink_and_redacts_values(self):
        self.home = self.root / "alternate"
        self.env["CODEX_HOME"] = str(self.home)
        self.home.mkdir()
        sentinel = "synthetic-context7-sentinel"
        target = self.root / "existing.env"
        values = f"# Local choices\nCONTEXT7_API_KEY='{sentinel}'\nUNRELATED=keep\n".encode()
        target.write_bytes(values)
        target.chmod(0o600)
        private = self.home / ".env"
        private.symlink_to(target)
        preview = self.update("--dry-run", "--create-private", "tools")
        applied = self.update_with_audit("""
            def audit(event, args):
                if event == "subprocess.Popen" and "synthetic-context7-sentinel" in str(args[1]):
                    raise RuntimeError("Private credential in subprocess arguments")
        """, "--create-private", "tools")
        self.assertEqual(applied.returncode, 0, applied.stderr)
        status = self.status()
        self.assertIn("CONTEXT7_API_KEY: configured", status)
        self.assertIn("locally checked", status)
        self.assertTrue(private.is_symlink())
        self.assertEqual(private.readlink(), target)
        self.assertEqual(target.read_bytes(), values)
        self.assertEqual(target.stat().st_mode & 0o777, 0o600)
        for output in (preview.stdout, preview.stderr, applied.stdout, applied.stderr, status):
            self.assertNotIn(sentinel, output)
        for record in (self.home / ".codex-setup").rglob("*"):
            if record.is_file():
                self.assertNotIn(sentinel.encode(), record.read_bytes())

    def test_private_tools_broken_link_and_concurrent_save_are_not_replaced(self):
        self.home.mkdir()
        private = self.home / ".env"
        target = self.root / "missing.env"
        private.symlink_to(target)
        refusal = self.update("--dry-run", "--create-private", "tools", check=False)
        self.assertNotEqual(refusal.returncode, 0)
        self.assertIn("Reconcile", refusal.stderr)
        self.assertEqual(private.readlink(), target)
        self.assertFalse(target.exists())
        self.assertIn("unchecked", self.status())
        private.unlink()
        (self.home / "local").touch()
        sentinel = "synthetic-late-save"
        refused = self.update_with_audit(f"""
            def audit(event, args):
                if event == "builtins.input" and "Apply these changes" in args[0]:
                    (Path(os.environ["CODEX_HOME"]) / ".env").write_text("CONTEXT7_API_KEY={sentinel}\\n")
        """, "--configure", "--create-private", "tools", input="\n\n\ny\n")
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("changed during setup", refused.stderr)
        self.assertNotIn(sentinel, refused.stdout + refused.stderr)
        self.assertEqual(private.read_text(), f"CONTEXT7_API_KEY={sentinel}\n")

    def test_guided_private_tools_creation_requires_opt_in(self):
        setup = (sys.executable, self.source / "setup.py", "--configure")
        # Safe permissions, no optional MCPs, apply setup, then opt in to .env.
        result = self.run_command(*setup, input="\n\n\n\ny\ny\n")
        self.assertIn(f"Create {self.home / '.env'}", result.stdout)
        self.assertEqual((self.home / ".env").stat().st_mode & 0o777, 0o600)

    def test_private_tools_values_remain_ignored_in_colocated_checkout(self):
        self.editable_source()
        self.home = self.source
        self.env["CODEX_HOME"] = str(self.home)
        self.update("--create-private", "tools")
        private = self.home / ".env"
        sentinel = "synthetic-local-credential"
        private.write_text(f"CONTEXT7_API_KEY={sentinel}\n")
        git = ("git", "-C", self.home)
        ignored = self.run_command(*git, "check-ignore", ".env")
        visible = self.run_command(*git, "status", "--short", "--untracked-files=all")
        self.assertEqual(ignored.stdout.strip(), ".env")
        self.assertNotIn("?? .env", visible.stdout)
        self.assertNotIn(sentinel, self.run_command(*git, "diff", "HEAD").stdout)
        self.assertNotIn(sentinel, self.status())

    def test_private_settings_survive_interrupted_migration_rollback_and_uninstall(self):
        self.legacy_checkout()
        separate = self.source
        self.source = self.home
        options = ("--create-private", "tools", "--create-private", "images")
        tools = self.home / ".env"
        images = self.home / ".private/images.env"
        config = self.home / "config.toml"
        config.write_text('model = "local-model"\n')
        self.update(*options)
        target = self.root / "managed.env"
        images.rename(target)
        images.symlink_to(target)
        # Unique per run so the test source itself is safe to export.
        sentinel = f"synthetic-{self.root.name}"
        tool_values = f"CONTEXT7_API_KEY={sentinel}-tool\nLOCAL=keep\n"
        image_values = f"OPENAI_API_KEY={sentinel}-image\nIMAGE_ORDER=native-first\n"
        tools.write_text(tool_values)
        target.write_text(image_values)
        git = ("git", "-C", self.home)
        visible = self.run_command(*git, "ls-files", "--cached", "--others", "--exclude-standard")
        self.assertNotIn(".env", visible.stdout.splitlines())
        self.assertNotIn(".private/images.env", visible.stdout.splitlines())
        self.run_command(*git, "archive", "--output", self.root / "portable.tar", "HEAD")

        def check_private(result):
            self.assertNotIn(sentinel, result.stdout + result.stderr)
            self.assertEqual(images.readlink(), target)
            self.assertEqual(tools.read_text(), tool_values)
            self.assertEqual(target.read_text(), image_values)
            self.assertEqual(tomllib.loads(config.read_text())["model"], "local-model")
            # Include the portable archive, logs, receipts, backups and interrupted records.
            for path in self.root.rglob("*"):
                if path not in (tools, target) and not path.is_symlink() and path.is_file():
                    self.assertFalse(sentinel.encode() in path.read_bytes(), path)

        check_private(self.update(*options))
        self.source = separate
        stopped = self.update_with_audit("""
            def audit(event, args):
                if os.path.isdir(os.environ["CODEX_HOME"] + ".setup-recovery/git"):
                    os._exit(78)
        """, "--migrate", *options)
        self.assertEqual(stopped.returncode, 78, stopped.stderr)
        check_private(stopped)
        tool_values = f"CONTEXT7_API_KEY={sentinel}-new\nLOCAL=edited\n"
        image_values = f"OPENAI_API_KEY={sentinel}-rotated\nIMAGE_ORDER=api-first\n"
        tools.write_text(tool_values)
        target.write_text(image_values)
        refused = self.update("--uninstall", check=False)
        self.assertNotEqual(refused.returncode, 0)
        check_private(refused)
        for args in (("--migrate", *options), ("--status",), ("--rollback",),
                     ("--uninstall", "--dry-run"), ("--uninstall",), ("--uninstall",)):
            with self.subTest(operation=args):
                check_private(self.update(*args))

    def test_preview_and_apply_report_existing_hook_conflict_without_changes(self):
        self.home.mkdir()
        hooks = self.home / "hooks.json"
        duplicate = ('{"hooks":{"PreToolUse":[{"matcher":"Bash","hooks":['
                     '{"type":"command","command":"rtk hook codex"},'
                     '{"type":"command","command":"rtk hook codex","timeout":8}]}]}}')
        for contents in ('{"hooks": []}\n', duplicate):
            hooks.write_text(contents)
            before = self.home_snapshot()
            for args in (("--dry-run",), ()):
                result = self.update(*args, check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(str(hooks), result.stderr)
                self.assertIn("Reconcile", result.stderr)
                self.assertEqual(self.home_snapshot(), before)

    def test_guided_configuration_previews_choices_and_requires_confirmation(self):
        setup = (sys.executable, self.source / "setup.py", "--configure")
        # Safe permissions, Context7 yes, Graphify and Chrome no, and decline the plan.
        declined = self.run_command(*setup, check=False, input="\ny\n\n\n\n")
        self.assertEqual(declined.returncode, 0, declined.stderr)
        self.assertIn("mcp_servers.context7", declined.stdout)
        self.assertIn("Set sandbox_mode = workspace-write", declined.stdout)
        self.assertIn("Apply these changes", declined.stdout)
        self.assertFalse(self.home.exists())
        self.assertEqual(list(self.user.iterdir()), [])
        self.run_command(*setup, input="\ny\n\n\ny\n")
        config = tomllib.loads((self.home / "config.toml").read_text())
        self.assertEqual(config["sandbox_mode"], "workspace-write")
        self.assertEqual(set(config["mcp_servers"]), {"context7"})

    def test_guided_confirmation_cannot_authorize_a_changed_home(self):
        for late_entry in ("config.toml", ".git"):
            with self.subTest(late_entry=late_entry):
                self.home = self.root / ("selected-" + late_entry)
                self.env["CODEX_HOME"] = str(self.home)
                self.home.mkdir()
                if late_entry == ".git":
                    (self.home / "local").touch()
                refused = self.update_with_audit(f"""
                    def audit(event, args):
                        if event == "builtins.input" and "Apply these changes" in args[0]:
                            (Path(os.environ["CODEX_HOME"]) / {late_entry!r}).touch()
                """, "--configure", "--trusted-machine", input="\n\n\ny\n")
                self.assertTrue((self.home / late_entry).exists())
                self.assertNotEqual(refused.returncode, 0)
                self.assertIn("retry", refused.stderr.lower())
                self.assertFalse((self.home / ".codex-setup").exists())
                self.assertFalse((self.home / "AGENTS.md").exists())
                self.assertEqual((self.home / late_entry).read_bytes(), b"")

    def home_snapshot(self):
        paths = [self.home]
        for folder, directories, files in os.walk(self.home):
            parent = Path(folder)
            # The native marketplace can still clean up its temporary staging.
            if parent == self.home and ".tmp" in directories:
                directories.remove(".tmp")
            paths.extend(parent / name for name in directories + files)
        snapshot = {}
        for path in paths:
            state = path.lstat()
            snapshot[path] = (state.st_mode, state.st_size, state.st_mtime_ns, state.st_ctime_ns)
        return snapshot

    def assert_setup_status(self, version, revision):
        before = self.home_snapshot()
        status = self.status()
        self.assertIn(f"Last successful setup version: {version}\n", status)
        self.assertIn(f"Last successful setup source commit: {revision}\n", status)
        after = self.home_snapshot()
        changed = {str(path.relative_to(self.home)) for path in before.keys() | after.keys()
                   if before.get(path) != after.get(path)}
        self.assertEqual(changed, set())

    def update_with_audit(self, hook, *args, input=None):
        # Interrupt or edit an external file at an observable filesystem/subprocess boundary.
        import textwrap
        program = ("import os, sys, runpy\nfrom pathlib import Path\n" +
                   textwrap.dedent(hook) +
                   "\nsys.addaudithook(audit)\nsys.path.insert(0, sys.argv.pop(1))\n"
                   "runpy.run_path(sys.path[0] + '/setup.py', run_name='__main__')")
        return self.run_command(sys.executable, "-c", program, str(self.source), *args, check=False, input=input)

    def update_during_atomic_save(self, target, *options):
        return self.update_with_audit(f"""
            target = Path({str(target)!r})
            save = target.with_name("new-local-work")
            save.write_text("My latest save")
            def audit(event, args):
                if (event in ("os.rename", "os.remove", "os.link") and str(args[0]) != str(save)
                        and save.exists() and str(target) in map(str, args[:2])):
                    os.rename(save, target)
        """, *options)

    def test_fresh_home_installs_shared_guidance(self):
        result = self.update(check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("## Delegation", (self.home / "AGENTS.md").read_text())
        self.assertTrue((self.home / "workflow" / "execute.md").is_file())
        self.assertFalse((self.user / ".codex" / "AGENTS.md").exists())

    def test_uninstall_previews_removal_and_preserves_a_working_home(self):
        self.update()
        private = {"auth.json": b'{"fixture": true}', "sessions/session.jsonl": b'{}\n',
                   "memories/local.md": b"Private fixture\n"}
        for name, contents in private.items():
            path = self.home / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(contents)
        guide = self.home / "AGENTS.md"
        hooks = self.home / "hooks.json"
        binary = self.user / ".local/bin/rtk"
        binary_before = binary.stat()
        copies = self.home / ".codex-setup/recovery"
        recovery_before = set(copies.iterdir())

        before = self.home_snapshot()
        preview = self.update("--uninstall", "--dry-run")
        self.assertIn(f"Remove {guide}", preview.stdout)
        self.assertIn(f"Remove {hooks}", preview.stdout)
        self.assertIn("Remove sandbox_mode", preview.stdout)
        self.assertEqual(before, self.home_snapshot())
        applied = self.update("--uninstall")
        self.assertEqual(applied.stdout, preview.stdout)
        self.assertFalse(guide.exists())
        self.assertFalse(hooks.exists())
        config = tomllib.loads((self.home / "config.toml").read_text())
        self.assertNotIn("sandbox_mode", config)
        self.assertNotIn("approval_policy", config)
        self.assertIn("mattpocock", config["marketplaces"])
        self.assertIn("Last successful setup version: unknown", self.status())
        self.assertTrue(recovery_before <= set(copies.iterdir()))
        self.assertEqual(binary.stat().st_ctime_ns, binary_before.st_ctime_ns)
        self.assertIn("codex-cli", self.run_command(CODEX, "--version").stdout)
        for name, contents in private.items():
            self.assertEqual((self.home / name).read_bytes(), contents)
        before = self.home_snapshot()
        self.assertIn("No recorded setup to remove", self.update("--uninstall").stdout)
        self.assertEqual(before, self.home_snapshot())

    def test_uninstall_restores_pre_setup_state_across_multiple_updates(self):
        import json

        self.editable_source()
        self.home.mkdir()
        guide = self.home / "AGENTS.md"
        guide.write_text("Keep the observatory log.\n")
        hooks = self.home / "hooks.json"
        before_hooks = {"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [
            {"type": "command", "command": "local-observatory-check"}]}]}}
        hooks.write_text(json.dumps(before_hooks))
        config = self.home / "config.toml"
        legacy_command = str(self.home / "bin/codex-workflow-mcp")
        config.write_text('model = "fixture-model"\n[mcp_servers.workflow]\n'
                          f'command = "{legacy_command}"\n')
        self.update()
        state = self.home / ".codex-setup"
        first = json.loads((state / "last-success.json").read_bytes())
        first_copy = state / "recovery" / (first["recovery"] + ".json")
        original_recovery = first_copy.read_bytes()

        (self.source / "AGENTS.md").write_text("# Global Codex instructions\n\nSecond release.\n")
        self.update("--enable", "context7")
        with config.open("a") as out:
            out.write('\n[projects."/later-project"]\ntrust_level = "trusted"\n')

        first_copy.write_bytes(original_recovery + b"\n")
        before = self.home_snapshot()
        for args in (("--uninstall", "--dry-run"), ("--uninstall",)):
            stopped = self.update(*args, check=False)
            self.assertNotEqual(stopped.returncode, 0)
            self.assertIn(str(first_copy), stopped.stderr)
            self.assertEqual(self.home_snapshot(), before)
        first_copy.write_bytes(original_recovery)
        preview = self.update("--uninstall", "--dry-run")
        self.assertIn(f"Restore {guide}", preview.stdout)
        self.assertIn(f"Restore {hooks}", preview.stdout)
        self.assertIn("Remove mcp_servers.context7", preview.stdout)
        self.assertIn("Restore mcp_servers.workflow", preview.stdout)
        self.assertEqual(self.update("--uninstall").stdout, preview.stdout)
        self.assertEqual(guide.read_text(), "Keep the observatory log.\n")
        self.assertEqual(json.loads(hooks.read_bytes()), before_hooks)
        restored = tomllib.loads(config.read_text())
        self.assertEqual(restored["model"], "fixture-model")
        self.assertEqual(restored["projects"]["/later-project"]["trust_level"], "trusted")
        self.assertNotIn("max_concurrent_threads_per_session", restored.get("agents", {}))
        self.assertNotIn("context7", restored.get("mcp_servers", {}))
        self.assertEqual(restored["mcp_servers"]["workflow"]["command"], legacy_command)

    def test_uninstall_refuses_later_edits_and_linked_guidance(self):
        self.update()
        guide = self.home / "AGENTS.md"
        outside = self.root / "external guide"
        outside.write_bytes(guide.read_bytes())
        guide.write_text("Later local guidance\n")
        for kind in ("later work", "symbolic link", "hard link"):
            with self.subTest(kind=kind):
                if kind != "later work":
                    guide.unlink()
                    if kind == "symbolic link":
                        guide.symlink_to(outside)
                    else:
                        os.link(outside, guide)
                before = self.home_snapshot()
                for args in (("--uninstall", "--dry-run"), ("--uninstall",)):
                    stopped = self.update(*args, check=False)
                    self.assertNotEqual(stopped.returncode, 0)
                    self.assertIn(str(guide), stopped.stderr)
                    self.assertEqual(self.home_snapshot(), before)
        self.assertIn(b"## Delegation", outside.read_bytes())

    def test_atomic_save_at_final_guidance_removal_or_restore_survives_recovery(self):
        for operation in ("--rollback", "--uninstall"):
            with self.subTest(operation=operation):
                self.home = self.root / operation
                self.env["CODEX_HOME"] = str(self.home)
                self.home.mkdir()
                target = self.home / "AGENTS.md"
                if operation == "--rollback":
                    target.write_text("Personal instructions\n")
                self.update()
                installed = target.read_bytes()
                stopped = self.update_during_atomic_save(target, operation)
                self.assertTrue(target.exists())
                self.assertEqual(target.read_text(), "My latest save")
                self.assertNotEqual(stopped.returncode, 0)
                self.assertIn(str(target), stopped.stderr)
                target.write_bytes(installed)
                self.update(operation)

    def interrupt_guide_recovery(self, operation):
        return self.update_with_audit("""
            def audit(event, args):
                saved = Path(os.environ["CODEX_HOME"]) / ".codex-setup/displaced-guidance/original"
                if event == "os.remove" and args[0] == str(saved):
                    os._exit(77)
        """, operation)

    def test_interrupted_guide_restore_requires_and_resumes_rollback(self):
        self.home.mkdir()
        guide = self.home / "AGENTS.md"
        guide.write_text("Personal instructions\n")
        self.update()
        stopped = self.interrupt_guide_recovery("--rollback")
        self.assertEqual(stopped.returncode, 77, stopped.stderr)
        self.assertIn("Retry --rollback", self.update(check=False).stderr)
        self.update("--rollback")
        self.assertEqual(guide.read_text(), "Personal instructions\n")

    def test_uninstall_resumes_interrupted_removal_before_other_setup_operations(self):
        self.update()
        stopped = self.interrupt_guide_recovery("--uninstall")
        self.assertEqual(stopped.returncode, 77, stopped.stderr)
        self.assertIn("Latest setup attempt: in progress or incomplete", self.status())
        before = self.home_snapshot()
        for args in ((), ("--rollback",)):
            blocked = self.update(*args, check=False)
            self.assertNotEqual(blocked.returncode, 0)
            self.assertIn("Retry --uninstall", blocked.stderr)
            self.assertEqual(self.home_snapshot(), before)

        preview = self.update("--uninstall", "--dry-run")
        self.assertIn(f"Remove {self.home / 'AGENTS.md'}", preview.stdout)
        self.assertEqual(self.home_snapshot(), before)
        stopped = self.update_with_audit("""
            def audit(event, args):
                marker = Path(os.environ["CODEX_HOME"]) / ".codex-setup/pending-uninstall"
                if event == "os.remove" and args[0] == str(marker):
                    os._exit(78)
        """, "--uninstall")
        self.assertEqual(stopped.returncode, 78, stopped.stderr)
        self.assertIn("Latest setup attempt: in progress or incomplete", self.status())
        before = self.home_snapshot()
        preview = self.update("--uninstall", "--dry-run")
        self.assertIn("Remove the completed uninstall marker", preview.stdout)
        self.assertEqual(self.home_snapshot(), before)
        self.assertEqual(self.update("--uninstall").stdout, preview.stdout)
        self.assertFalse((self.home / "AGENTS.md").exists())
        self.assertIn("Last successful setup version: unknown", self.status())
        self.update()
        self.assertTrue((self.home / "AGENTS.md").is_file())

    def test_separate_install_reports_last_success_without_mutating_the_home(self):
        revision = self.run_command("git", "-C", self.source, "rev-parse", "HEAD").stdout.strip()
        for run in ("clean install", "repeat install"):
            with self.subTest(run=run):
                self.update()
                self.assert_setup_status(RELEASE, revision)

    def test_repeat_setup_leaves_unchanged_installation_alone(self):
        names = {"AGENTS.md", "workflow", "config.toml", "hooks.json", ".codex-setup", "plugins"}

        def installation_snapshot():
            return {str(path.relative_to(self.home)): stamp for path, stamp in self.home_snapshot().items()
                    if path != self.home and path.relative_to(self.home).parts[0] in names}

        self.update()
        binary = self.user / ".local/bin/rtk"
        binary_stat = binary.stat()
        before = installation_snapshot()
        self.update()
        after = installation_snapshot()
        changed = {name for name in before.keys() | after.keys() if before.get(name) != after.get(name)}
        self.assertEqual(changed, set())
        self.assertEqual(binary_stat.st_ctime_ns, binary.stat().st_ctime_ns)

    def test_status_is_unknown_for_missing_and_legacy_homes(self):
        status = self.status()
        revision = self.run_command("git", "-C", self.source, "rev-parse", "HEAD").stdout.strip()
        self.assertIn(f"Current checkout source commit: {revision}\n", status)
        self.assertIn(f"Current checkout version: {RELEASE}\n", status)
        self.assertIn("Last successful setup version: unknown\n", status)
        self.assertFalse(self.home.exists())
        self.home.mkdir()
        (self.home / "config.toml").write_text('approval_policy = "on-request"\n')
        self.assert_setup_status("unknown", "unknown")
        # A previous installer recorded only version and commit.
        state = self.home / ".codex-setup"
        state.mkdir()
        (state / "last-success.json").write_text(
            '{"version":"0.9.0","source_commit":"' + "a" * 40 + '"}\n')
        self.assert_setup_status("0.9.0", "a" * 40)
        status = self.status()
        self.assertIn("Latest setup attempt: unknown\n", status)
        self.assertIn("Last successful checkout portable files: unknown\n", status)
        self.assertIn("Local guidance: unknown\n", status)

    def test_update_refuses_nonregular_pending_record(self):
        state = self.home / ".codex-setup"
        state.mkdir(parents=True)
        record = state / "pending-release.json"
        os.mkfifo(record)
        result = subprocess.run([sys.executable, self.source / "setup.py"], cwd=self.root, env=self.env,
                                timeout=3, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(str(record), result.stderr)
        self.assertTrue(record.is_fifo())

    def test_legacy_interruption_without_an_undo_record_cannot_be_rolled_back(self):
        state = self.home / ".codex-setup"
        state.mkdir(parents=True)
        (state / "update.lock").touch()
        (state / "pending-release.json").write_text("{}\n")
        (state / "pending-release.json").chmod(0o600)
        (state / "pending-guidance.json").write_text('{"path":"AGENTS.md"}')
        before = self.home_snapshot()
        refused = self.update("--rollback", check=False)
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("retry", refused.stderr.lower())
        self.assertEqual(self.home_snapshot(), before)
        self.assertIn("Latest setup attempt: in progress or incomplete", self.status())

    def test_first_interruption_identifies_partial_install(self):
        stopped = self.update_with_audit("""
            def audit(event, args):
                if (Path(os.environ["CODEX_HOME"]) / "AGENTS.md").exists():
                    os._exit(77)
        """)
        self.assertEqual(stopped.returncode, 77, stopped.stderr)
        self.assertTrue((self.home / "AGENTS.md").is_file())
        self.assert_setup_status("unknown", "unknown")
        self.assertIn("Latest setup attempt: in progress or incomplete\n", self.status())
        preview = self.update("--dry-run")
        self.assertIn("Set sandbox_mode = workspace-write", preview.stdout)
        private = self.home / "auth.json"
        private.write_text("fixture")
        existing = self.update("--dry-run", "--trusted-machine")
        self.assertNotIn("Set sandbox_mode", existing.stdout)
        private.unlink()
        self.update()
        config = tomllib.loads((self.home / "config.toml").read_text())
        self.assertEqual(config.get("sandbox_mode"), "workspace-write")
        self.assertEqual(config.get("approval_policy"), "on-request")

    def test_edited_guidance_on_retry_disqualifies_fresh_permissions(self):
        stopped = self.update_with_audit("""
            def audit(event, args):
                if event == "subprocess.Popen" and args[1][1:] == ["app-server"]:
                    os._exit(77)
        """)
        self.assertEqual(stopped.returncode, 77, stopped.stderr)
        guide = self.home / "AGENTS.md"
        guide.write_bytes(guide.read_bytes() + b"\nMy own instructions\n")
        existing = self.update("--dry-run", "--trusted-machine")
        self.assertNotIn("Set sandbox_mode", existing.stdout)
        self.assertNotIn("Set approval_policy", existing.stdout)
        retried = self.update("--trusted-machine", check=False)
        self.assertIn(str(guide), retried.stderr)
        self.assertTrue(guide.read_bytes().endswith(b"My own instructions\n"))
        config = tomllib.loads((self.home / "config.toml").read_text())
        self.assertNotIn("sandbox_mode", config)
        self.assertNotIn("approval_policy", config)

    def test_absent_standard_home_and_empty_custom_home_get_fresh_defaults(self):
        for selected in (self.user / ".codex", self.home):
            with self.subTest(home=selected):
                if selected == self.home:
                    self.env["CODEX_HOME"] = str(selected)
                    selected.mkdir()
                else:
                    del self.env["CODEX_HOME"]
                result = self.update()
                config = tomllib.loads((selected / "config.toml").read_text())
                self.assertTrue({"model", "model_reasoning_effort", "model_context_window"}.isdisjoint(config))
                self.assertEqual(config.get("agents", {}).get("max_concurrent_threads_per_session"), 6)
                self.assertEqual(config.get("sandbox_mode"), "workspace-write")
                self.assertEqual(config.get("approval_policy"), "on-request")
                self.assertIn("fresh", result.stdout.lower())

    def test_private_settings_arriving_during_fresh_setup_prevent_full_access(self):
        stopped = self.update_with_audit("""
            home = Path(os.environ["CODEX_HOME"])
            def audit(event, args):
                if event == "os.link" and str(args[1]) == str(home / "AGENTS.md"):
                    (home / "config.toml").write_text('model = "local-model"')
        """, "--trusted-machine")
        self.assertNotEqual(stopped.returncode, 0)
        self.assertIn("retry", stopped.stderr.lower())
        self.assertEqual((self.home / "config.toml").read_text(), 'model = "local-model"')

    def test_existing_home_keeps_local_preferences_and_permission_choices(self):
        for sandbox in (None, "read-only"):
            for approval in (None, "on-request"):
                with self.subTest(sandbox=sandbox, approval=approval):
                    selected = self.root / f"{sandbox}-{approval}"
                    selected.mkdir()
                    self.env["CODEX_HOME"] = str(selected)
                    permissions = {key: value for key, value in
                                   (("sandbox_mode", sandbox), ("approval_policy", approval)) if value}
                    capacity = "max_threads" if sandbox is None else "max_concurrent_threads_per_session"
                    settings = selected / "config.toml"
                    settings.write_text('model = "gpt-6.2-sol"\n' +
                                        "".join(f'{key} = "{value}"\n' for key, value in permissions.items()) +
                                        f"[agents]\n{capacity} = 2\nmax_depth = 3\n")
                    result = self.update()
                    config = tomllib.loads(settings.read_text())
                    self.assertEqual(config.get("model"), "gpt-6.2-sol")
                    self.assertNotIn("model_reasoning_effort", config)
                    self.assertNotIn("model_context_window", config)
                    self.assertEqual(config["agents"], {capacity: 2, "max_depth": 3})
                    self.assertEqual({key: config[key] for key in ("approval_policy", "sandbox_mode")
                                      if key in config}, permissions)
                    self.assertIn("existing", result.stdout.lower())
                    self.assertIn(f"agents.{capacity}", result.stdout)

    def test_trusted_machine_permissions_require_an_explicit_fresh_setup_choice(self):
        self.update("--trusted-machine")
        settings = self.home / "config.toml"
        config = tomllib.loads(settings.read_text())
        self.assertEqual(config["sandbox_mode"], "danger-full-access")
        self.assertEqual(config["approval_policy"], "never")
        existing = self.root / "existing"
        existing.mkdir()
        (existing / "config.toml").write_text('sandbox_mode = "read-only"\n')
        self.env["CODEX_HOME"] = str(existing)
        self.update("--trusted-machine")
        config = tomllib.loads((existing / "config.toml").read_text())
        self.assertEqual(config["sandbox_mode"], "read-only")
        self.assertNotIn("approval_policy", config)

    def test_optional_integrations_require_selection_and_stay_enabled_after_update(self):
        config = self.home / "config.toml"
        self.update()
        self.assertTrue({"context7", "graphify"}.isdisjoint(
            tomllib.loads(config.read_text()).get("mcp_servers", {})))
        self.update("--enable", "context7", "--enable", "graphify")
        for _ in range(2):
            servers = tomllib.loads(config.read_text())["mcp_servers"]
            self.assertEqual(servers["context7"], {"url": "https://mcp.context7.com/mcp"})
            self.assertEqual(servers["graphify"]["args"],
                             ["--graph", str(self.home / "graphify-project-path-required.json"),
                              "--transport", "stdio"])
            self.update()

    def test_chrome_devtools_is_opt_in_with_an_isolated_browser(self):
        for key in ("CONTEXT7_API_KEY", "OPENAI_API_KEY", "OPENAI_BASE_URL"):
            self.env.pop(key, None)
        config = self.home / "config.toml"
        self.update()
        self.assertNotIn("chrome_devtools", tomllib.loads(config.read_text()).get("mcp_servers", {}))
        self.update("--enable", "chrome-devtools")
        server = tomllib.loads(config.read_text())["mcp_servers"]["chrome_devtools"]
        self.assertEqual(server, {
            "command": "npx", "args": ["-y", "chrome-devtools-mcp@1.17.0", "--headless",
                                       "--isolated", "--no-usage-statistics", "--no-performance-crux"],
            "env": {"CHROME_DEVTOOLS_MCP_NO_CONFIG_DISCOVERY": "1"},
        })

    def test_chrome_devtools_updates_reviewed_pin_with_explicit_selection(self):
        self.home.mkdir()
        config = self.home / "config.toml"
        config.write_text('[mcp_servers.chrome_devtools]\ncommand = "npx"\n'
                          'args = ["-y", "chrome-devtools-mcp@1.10.1", "--headless", '
                          '"--isolated", "--no-usage-statistics"]\n'
                          'enabled = false\nstartup_timeout_sec = 37\n')

        def server():
            return tomllib.loads(config.read_text())["mcp_servers"]["chrome_devtools"]

        original = server()
        self.update()
        self.assertEqual(server(), original)
        preview = self.update("--dry-run", "--enable", "chrome-devtools")
        self.assertIn("mcp_servers.chrome_devtools.args", preview.stdout)
        self.assertEqual(server(), original)
        self.update("--enable", "chrome-devtools")
        self.assertEqual(server(), original | {
            "args": ["-y", "chrome-devtools-mcp@1.17.0", "--headless", "--isolated",
                     "--no-usage-statistics", "--no-performance-crux"],
            "env": {"CHROME_DEVTOOLS_MCP_NO_CONFIG_DISCOVERY": "1"},
        })
        self.update("--rollback")
        self.assertEqual(server(), original)
        with config.open("a") as settings:
            settings.write('\n[mcp_servers.chrome_devtools.env]\nPRIVATE_BROWSER_MODE = "custom"\n')
        self.update("--enable", "chrome-devtools")
        self.assertEqual(server(), original | {"env": {"PRIVATE_BROWSER_MODE": "custom"}})

    def test_chrome_devtools_upgrades_a_managed_registration_and_can_restore_it(self):
        self.home.mkdir()
        config = self.home / "config.toml"
        original = ('[mcp_servers.chrome_devtools]\ncommand = "npx"\n'
                    'args = ["-y", "chrome-devtools-mcp@1.16.0", "--headless", "--isolated", '
                    '"--no-usage-statistics", "--no-performance-crux"]\n'
                    'enabled = false\nstartup_timeout_sec = 37\n'
                    '[mcp_servers.chrome_devtools.env]\n'
                    'CHROME_DEVTOOLS_MCP_NO_CONFIG_DISCOVERY = "1"\n')
        config.write_text(original)

        def server(toml):
            return tomllib.loads(toml)["mcp_servers"]["chrome_devtools"]

        self.update()
        self.assertEqual(server(config.read_text()), server(original))
        preview = self.update("--dry-run", "--enable", "chrome-devtools")
        self.assertIn("mcp_servers.chrome_devtools.args", preview.stdout)
        self.assertEqual(server(config.read_text()), server(original))
        self.update("--enable", "chrome-devtools")
        self.assertEqual(server(config.read_text()),
                         server(original.replace("chrome-devtools-mcp@1.16.0", "chrome-devtools-mcp@1.17.0")))
        self.update("--rollback")
        self.assertEqual(server(config.read_text()), server(original))

        customizations = {
            "launcher": original.replace('command = "npx"', 'command = "/opt/shims/npx"'),
            "flags": original.replace('"--headless", ', ''),
            "environment": original + 'CUSTOM_BROWSER = "1"\n',
        }
        for choice, customized in customizations.items():
            with self.subTest(choice=choice):
                home = self.root / choice
                home.mkdir()
                self.env["CODEX_HOME"] = str(home)
                config = home / "config.toml"
                config.write_text(customized)
                self.update("--enable", "chrome-devtools")
                self.assertEqual(server(config.read_text()), server(customized))

    def test_unavailable_home_link_target_keeps_client_permissions(self):
        self.home.symlink_to(self.root / "unavailable-home", target_is_directory=True)
        result = self.update()
        config = tomllib.loads((self.home / "config.toml").read_text())
        self.assertNotIn("sandbox_mode", config)
        self.assertNotIn("approval_policy", config)
        self.assertNotIn("model", config)
        self.assertIn("existing", result.stdout.lower())

    def test_unavailable_parent_link_keeps_client_permissions(self):
        location = self.root / "current-location"
        location.symlink_to(self.root / "unavailable-location", target_is_directory=True)
        self.env["CODEX_HOME"] = str(location / "codex")
        self.update()
        config = tomllib.loads((location / "codex/config.toml").read_text())
        self.assertNotIn("sandbox_mode", config)
        self.assertNotIn("approval_policy", config)

    def test_unavailable_link_normalized_to_an_empty_home_keeps_permissions(self):
        self.home.mkdir()
        location = self.root / "current-location"
        location.symlink_to(self.root / "unavailable-location", target_is_directory=True)
        self.env["CODEX_HOME"] = str(location / ".." / self.home.name)
        self.update()
        config = tomllib.loads((self.home / "config.toml").read_text())
        self.assertNotIn("sandbox_mode", config)
        self.assertNotIn("approval_policy", config)

    def test_setup_classifies_the_resolved_destination(self):
        self.home.mkdir()
        (self.home / ".local-preference").touch()
        self.env["CODEX_HOME"] = str(self.root / "missing" / ".." / self.home.name)
        self.update()
        config = tomllib.loads((self.home / "config.toml").read_text())
        self.assertNotIn("sandbox_mode", config)
        self.assertNotIn("approval_policy", config)

    def test_config_appearing_at_first_client_launch_keeps_absent_permissions(self):
        stopped = self.update_with_audit("""
            def audit(event, args):
                if event == "subprocess.Popen" and args[1][1:] == ["app-server"]:
                    config = Path(os.environ["CODEX_HOME"]) / "config.toml"
                    if not config.exists():
                        config.write_text('model = "local-model"')
        """, "--trusted-machine")
        self.assertEqual((self.home / "config.toml").read_text(), 'model = "local-model"')
        self.assertNotEqual(stopped.returncode, 0)
        self.assertIn("retry", stopped.stderr.lower())

    def test_model_selected_while_setup_starts_the_client_is_preserved(self):
        self.home.mkdir()
        config = self.home / "config.toml"
        config.write_text('approval_policy = "on-request"\n')
        result = self.update_with_audit("""
            edited = False
            def audit(event, args):
                global edited
                if not edited and event == "subprocess.Popen" and args[1][1:] == ["app-server"]:
                    edited = True
                    with (Path(os.environ["CODEX_HOME"]) / "config.toml").open("a") as out:
                        print('model = "gpt-6.2-sol"', file=out)
        """)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(tomllib.loads(config.read_text())["model"], "gpt-6.2-sol")

    def test_preference_changed_after_config_read_survives_retry(self):
        self.home.mkdir()
        config = self.home / "config.toml"
        config.write_text('approval_policy = "on-request"\n')
        stopped = self.update_with_audit("""
            launches = 0
            def audit(event, args):
                global launches
                if event == "subprocess.Popen" and args[1][1:] == ["app-server"]:
                    launches += 1
                    if launches == 2:
                        with (Path(os.environ["CODEX_HOME"]) / "config.toml").open("a") as out:
                            print('model = "gpt-6.2-sol"', file=out)
        """)
        self.assertEqual(tomllib.loads(config.read_text())["model"], "gpt-6.2-sol")
        self.assertNotEqual(stopped.returncode, 0)
        self.update()
        retried = tomllib.loads(config.read_text())
        self.assertEqual(retried["model"], "gpt-6.2-sol")
        self.assertEqual(retried["approval_policy"], "on-request")
        self.assertNotIn("model_reasoning_effort", retried)

    def test_setup_preserves_a_large_project_trust_table(self):
        self.home.mkdir()
        config = self.home / "config.toml"
        projects = {f"/workspace/synthetic-project-{i}": {"trust_level": "trusted"} for i in range(600)}
        config.write_text("".join(f'[projects."{path}"]\ntrust_level = "trusted"\n' for path in projects))
        self.update()
        updated = tomllib.loads(config.read_text())
        self.assertEqual(updated["projects"], projects)
        self.assertNotIn("model", updated)

    def test_repeat_preserves_local_preferences_instructions_and_private_state(self):
        self.home.mkdir()
        (self.home / "AGENTS.md").write_text("Always keep the observatory log.\n")
        (self.home / "auth.json").write_text("fixture private sign-in")
        self.update()
        guidance = (self.home / "AGENTS.md").read_text()
        self.assertIn("Always keep the observatory log.", guidance)
        self.assertIn("## Delegation", guidance)
        settings = self.home / "config.toml"
        config = tomllib.loads(settings.read_text())
        self.assertNotIn("sandbox_mode", config)
        self.assertNotIn("approval_policy", config)
        self.assertNotIn("model", config)
        settings.write_text('sandbox_mode = "workspace-write"\nmodel = "gpt-6.2-sol"\n' +
                            settings.read_text())
        self.update()
        config = tomllib.loads(settings.read_text())
        self.assertEqual(config.get("model"), "gpt-6.2-sol")
        self.assertEqual(config.get("sandbox_mode"), "workspace-write")
        self.assertNotIn("approval_policy", config)
        self.assertEqual((self.home / "AGENTS.md").read_text(), guidance)
        self.assertEqual((self.home / "auth.json").read_text(), "fixture private sign-in")

    def editable_source(self):
        self.source = self.root / "setup source"
        self.run_command("git", "clone", "-q", SOURCE, self.source)
        for name in ("setup.py", "installer", "workflow", "VERSION"):
            if (SOURCE / name).is_dir():
                shutil.copytree(SOURCE / name, self.source / name, dirs_exist_ok=True)
            else:
                shutil.copy2(SOURCE / name, self.source / name)

    def test_git_backed_install_status_persists_after_checkout_changes(self):
        self.editable_source()
        self.home = self.source
        self.env["CODEX_HOME"] = str(self.home)
        git = ("git", "-C", self.source)

        def commit_version(version):
            (self.source / "VERSION").write_text(f"{version}\n")
            self.run_command(*git, "-c", "user.name=Installer fixture", "-c",
                             "user.email=fixture@example.invalid", "commit", "--allow-empty", "-qm",
                             version, "--", "VERSION")
            return self.run_command(*git, "rev-parse", "HEAD").stdout.strip()

        # Exercise receipt transitions with synthetic releases of the same installer.
        revision = commit_version("1.0.0")
        for run in ("clean install", "repeat install"):
            with self.subTest(run=run):
                self.update()
                self.assert_setup_status("1.0.0", revision)
        current = commit_version(RELEASE)
        self.assertNotEqual(current, revision)
        self.assert_setup_status("1.0.0", revision)
        self.assertIn(f"Current checkout source commit: {current}\n", self.status())
        # Force an observable native-hook repair, then interrupt the same run.
        hook = self.home / "hooks.json"
        previous_hook = hook.read_bytes()
        hook.unlink()
        stopped = self.update_with_audit("""
            repaired = False
            def audit(event, args):
                global repaired
                if repaired:
                    os._exit(78)
                if event == "os.rename" and str(args[1]) == os.environ["CODEX_HOME"] + "/hooks.json":
                    repaired = True
        """)
        self.assertEqual(stopped.returncode, 78, stopped.stderr)
        self.assertEqual(hook.read_bytes(), previous_hook)
        self.assert_setup_status("1.0.0", revision)
        self.assertIn("Latest setup attempt: in progress or incomplete\n", self.status())
        self.update()
        self.assert_setup_status(RELEASE, current)
        stopped = self.update_with_audit("""
            def audit(event, args):
                if event == "os.rename" and str(args[1]).endswith("/last-success.json"):
                    os._exit(79)
        """, "--rollback")
        self.assertEqual(stopped.returncode, 79, stopped.stderr)
        self.assertIn("Latest setup attempt: in progress or incomplete", self.status())
        self.update("--rollback")
        self.assertFalse(hook.exists())
        self.assert_setup_status("1.0.0", revision)
        self.assertIn(f"Current checkout source commit: {current}\n", self.status())
        self.assertIn("Latest setup attempt: completed\n", self.status())
        (self.source / "VERSION").unlink()
        self.assert_setup_status("1.0.0", revision)
        self.assertIn("Current checkout version: unknown\n", self.status())

    def test_update_in_the_home_checkout_preserves_git_and_private_state(self):
        self.editable_source()
        self.home = self.source
        self.env["CODEX_HOME"] = str(self.home)
        guidance = self.home / "AGENTS.md"
        guidance.write_text(guidance.read_text() + "\nLocal observatory notes.\n")
        (self.home / "workflow/IDENTITY.md").unlink()
        (self.home / "auth.json").write_text("private fixture")
        (self.home / "config.toml").write_text('sandbox_mode = "workspace-write"\n')
        status = ("git", "-C", self.home, "status", "--porcelain", "--untracked-files=all")
        before = self.run_command(*status).stdout
        self.assertIn(" M AGENTS.md", before)
        self.assertIn(" D workflow/IDENTITY.md", before)
        for _ in range(2):
            self.update()
            self.assertEqual(self.run_command(*status).stdout, before)
            reported = self.status()
            self.assertIn("Local guidance: customized\n", reported)
            self.assertIn("  AGENTS.md\n", reported)
            self.assertIn("  workflow/IDENTITY.md\n", reported)
            self.assertNotIn("auth.json", reported)
            self.assertTrue(guidance.read_text().endswith("Local observatory notes.\n"))
            self.assertEqual((self.home / "auth.json").read_text(), "private fixture")
            config = tomllib.loads((self.home / "config.toml").read_text())
            self.assertEqual(config["sandbox_mode"], "workspace-write")
            self.assertNotIn("approval_policy", config)
            self.assertNotIn("model", config)
        upstream = self.root / "incoming"
        self.run_command("git", "clone", "-q", self.home, upstream)
        (upstream / "AGENTS.md").write_text("Conflicting incoming observatory policy.\n")
        self.run_command("git", "-C", upstream, "-c", "user.name=Installer fixture", "-c",
                         "user.email=fixture@example.invalid", "commit", "-qam", "Overlapping guidance")
        conflict = self.run_command("git", "-C", self.home, "pull", "--ff-only", str(upstream), "HEAD",
                                    check=False)
        self.assertNotEqual(conflict.returncode, 0)
        self.assertIn("AGENTS.md", conflict.stderr)
        self.assertTrue(guidance.read_text().endswith("Local observatory notes.\n"))
        self.assertFalse((self.home / "workflow/IDENTITY.md").exists())
        self.assertNotIn("auth.json", before)
        self.assertNotIn("config.toml", before)
        self.assertFalse(self.home.with_name(self.home.name + ".setup-checkout").exists())
        self.assertFalse(self.home.with_name(self.home.name + ".setup-recovery").exists())

    def test_git_backed_status_compares_working_guidance_without_refreshing_index(self):
        self.editable_source()
        self.home = self.source
        self.env["CODEX_HOME"] = str(self.home)
        git = ("git", "-C", self.source)
        self.run_command(*git, "-c", "user.name=Installer fixture", "-c",
                         "user.email=fixture@example.invalid", "commit", "-qam",
                         "Baseline the installer under test", "--allow-empty")
        guidance = self.home / "workflow" / "IDENTITY.md"
        original = guidance.read_bytes()
        saved = self.root / "restored guidance"
        shutil.copy2(guidance, saved)
        saved.replace(guidance)
        with self.subTest("byte-identical restored file"):
            self.assert_setup_status("unknown", "unknown")
            status = self.status()
            self.assertIn("Current checkout portable files: clean\n", status)
            self.assertIn("Local guidance: clean\n", status)
        for flag in ("assume-unchanged", "skip-worktree"):
            with self.subTest(flag):
                self.run_command(*git, "update-index", f"--{flag}", "--", "workflow/IDENTITY.md")
                guidance.write_bytes(original + b"\nLocally customized identity.\n")
                self.assert_setup_status("unknown", "unknown")
                status = self.status()
                self.assertIn("Current checkout portable files: modified\n", status)
                self.assertIn("Local guidance: customized\n  workflow/IDENTITY.md\n", status)
            guidance.write_bytes(original)
            self.run_command(*git, "update-index", f"--no-{flag}", "--", "workflow/IDENTITY.md")
        with self.subTest("manual skip-worktree deletion in a full checkout"):
            self.run_command(*git, "update-index", "--skip-worktree", "--", "workflow/IDENTITY.md")
            guidance.unlink()
            self.assert_setup_status("unknown", "unknown")
            status = self.status()
            self.assertIn("Current checkout portable files: modified\n", status)
            self.assertIn("Local guidance: customized\n  workflow/IDENTITY.md\n", status)
        with self.subTest("split index"):
            guidance.write_bytes(original)
            self.run_command(*git, "update-index", "--no-skip-worktree", "--", "workflow/IDENTITY.md")
            self.run_command(*git, "update-index", "--split-index")
            guidance.write_bytes(original + b"\nLocally customized identity.\n")
            self.assert_setup_status("unknown", "unknown")
            self.assertIn("Local guidance: customized\n  workflow/IDENTITY.md\n", self.status())

    def test_status_never_invokes_real_post_index_change_hook(self):
        import json
        self.editable_source()
        self.home = self.source
        self.env["CODEX_HOME"] = str(self.home)
        hooks = self.root / "git-hooks"
        hooks.mkdir()
        (hooks / "post-index-change").symlink_to(shutil.which("true"))
        self.run_command("git", "-C", self.source, "config", "core.hooksPath", str(hooks))
        trace = self.root / "git-events"
        self.env["GIT_TRACE2_EVENT"] = str(trace)
        self.assert_setup_status("unknown", "unknown")
        events = [json.loads(line) for line in trace.read_text().splitlines()]
        self.assertFalse(any(row.get("hook_name") == "post-index-change" for row in events))

    def test_status_respects_configured_sparse_checkout(self):
        self.editable_source()
        self.home = self.source
        self.env["CODEX_HOME"] = str(self.home)
        git = ("git", "-C", self.source)
        self.run_command(*git, "-c", "user.name=Installer fixture", "-c",
                         "user.email=fixture@example.invalid", "commit", "-qam",
                         "Baseline the installer under test", "--allow-empty")
        self.run_command(*git, "sparse-checkout", "set", "--cone", "installer")
        self.assertFalse((self.home / "workflow/IDENTITY.md").exists())
        self.assert_setup_status("unknown", "unknown")
        self.assertIn("Current checkout portable files: clean\n", self.status())
        self.assertIn("Local guidance: clean\n", self.status())

        self.run_command(*git, "update-index", "--skip-worktree", "--", "AGENTS.md")
        (self.home / "AGENTS.md").unlink()
        self.assert_setup_status("unknown", "unknown")
        self.assertIn("Local guidance: customized\n  AGENTS.md", self.status())

    def test_status_distinguishes_applied_source_edits_from_the_current_checkout(self):
        self.editable_source()
        git = ("git", "-C", self.source)
        self.run_command(*git, "add", "-u")
        self.run_command(*git, "-c", "user.name=Installer fixture", "-c",
                         "user.email=fixture@example.invalid", "commit", "--allow-empty", "-qm", "Fixture")
        guide = self.source / "workflow/IDENTITY.md"
        guide.write_text(guide.read_text() + "\nApplied observatory guidance.\n")
        self.assertIn("Current checkout portable files: modified\n", self.status())
        self.update()
        self.run_command(*git, "restore", "workflow/IDENTITY.md")
        self.assertIn("Applied observatory guidance.", (self.home / "workflow/IDENTITY.md").read_text())
        status = self.status()
        self.assertIn("Current checkout portable files: clean\n", status)
        self.assertIn("Last successful checkout portable files: modified\n", status)

    def test_separate_status_observes_only_installed_guidance_edits_and_deletions(self):
        self.update()
        (self.home / "workflow/local-notes.md").write_text("private observatory notes\n")
        (self.home / "config.toml").write_text('model = "local-preference"\n')
        self.assertIn("Local guidance: clean\n", self.status())
        (self.home / "AGENTS.md").write_text("Local observatory policy\n")
        (self.home / "workflow/IDENTITY.md").unlink()
        status = self.status()
        self.assertIn("Local guidance: customized\n", status)
        self.assertIn("  AGENTS.md\n", status)
        self.assertIn("  workflow/IDENTITY.md\n", status)
        self.assertNotIn("local-notes", status)
        self.assertNotIn("config.toml", status)

    def test_guidance_saved_or_created_during_publication_wins(self):
        self.editable_source()
        upstream = self.source / "AGENTS.md"
        upstream.write_text(upstream.read_text() + "\nNew upstream policy.\n")
        for action in ("save", "create", "delete", "link"):
            with self.subTest(action=action):
                self.home = self.root / action
                self.home.mkdir()
                self.env["CODEX_HOME"] = str(self.home)
                target = self.home / "AGENTS.md"
                if action != "create":
                    shutil.copy2(SOURCE / "AGENTS.md", target)
                stopped = self.update_with_audit(f"""
                    pending = Path(os.environ["CODEX_HOME"]) / ".codex-setup/pending-guidance.json"
                    target = pending.parents[1] / "AGENTS.md"
                    def audit(event, args):
                        global pending
                        if pending and pending.exists():
                            pending = None
                            if {action!r} in ("save", "create"):
                                target.write_text("New local work")
                            else:
                                target.unlink()
                                if {action!r} == "link":
                                    target.symlink_to("missing")
                """)
                self.assertNotEqual(stopped.returncode, 0)
                self.assertIn(str(target), stopped.stderr)
                self.assertIn("retry", stopped.stderr)
                if action in ("save", "create"):
                    self.assertEqual(target.read_text(), "New local work")
                elif action == "delete":
                    self.assertFalse(target.exists())
                else:
                    self.assertTrue(target.is_symlink())

    def test_atomic_save_at_final_guidance_write_or_retirement_survives(self):
        self.editable_source()
        guide = "workflow/IDENTITY.md"
        upstream = self.source / guide
        upstream.write_text("New upstream policy\n")
        for action in ("replace", "create", "retire"):
            with self.subTest(action=action):
                self.home = self.root / action
                self.env["CODEX_HOME"] = str(self.home)
                target = self.home / guide
                target.parent.mkdir(parents=True)
                if action != "create":
                    shutil.copy2(SOURCE / guide, target)
                    baseline = self.home / ".codex-setup/baseline" / guide
                    baseline.parent.mkdir(parents=True)
                    shutil.copy2(target, baseline)
                if action == "retire":
                    self.run_command("git", "-C", self.source, "rm", "-qf", "--", guide)
                stopped = self.update_during_atomic_save(target)
                self.assertNotEqual(stopped.returncode, 0)
                self.assertIn(str(target), stopped.stderr)
                self.assertEqual(target.read_text(), "My latest save")

    def test_save_through_open_guide_survives_publication(self):
        self.editable_source()
        guide = "workflow/IDENTITY.md"
        (self.source / guide).write_text("New upstream policy\n")
        target = self.home / guide
        target.parent.mkdir(parents=True)
        shutil.copy2(SOURCE / guide, target)
        stopped = self.update_with_audit(f"""
            target = Path(os.environ["CODEX_HOME"]) / {guide!r}
            editor = target.open("r+b")
            def audit(event, args):
                if event == "os.link" and str(args[1]) == str(target) and not editor.closed:
                    editor.truncate(0)
                    editor.write(b"My latest save")
                    editor.close()
        """)
        self.assertNotEqual(stopped.returncode, 0)
        self.assertIn(str(target), stopped.stderr)
        displaced = self.home / ".codex-setup/displaced-guidance/original"
        self.assertIn(str(displaced), stopped.stderr)
        self.assertEqual(displaced.read_text(), "My latest save")
        self.assertNotEqual(self.update(check=False).returncode, 0)
        self.assertEqual(displaced.read_text(), "My latest save")

    def test_interrupted_guidance_update_resumes_before_next_revision(self):
        self.editable_source()
        upstream = self.source / "workflow/IDENTITY.md"
        local = self.home / "workflow/IDENTITY.md"
        self.home.mkdir()
        private = {"auth.json": "fixture-sign-in", "sessions/fixture.jsonl": "private session",
                   "memories/fixture.md": "private memory"}
        for path, contents in private.items():
            (self.home / path).parent.mkdir(exist_ok=True)
            (self.home / path).write_text(contents)
        config = self.home / "config.toml"
        config.write_text('model = "local-model"\nsandbox_mode = "read-only"\n'
                          '[hooks.state.fixture]\nenabled = false\ntrusted_hash = "fixture-hash"\n'
                          '[mcp_servers.private_fixture]\ncommand = "/opt/local/fixture"\n')
        upstream.write_text("first\nsecond\nthird\nfourth\nfifth\n")
        self.update()
        original_config = config.read_bytes()
        revision = self.run_command("git", "-C", self.source, "rev-parse", "HEAD").stdout.strip()
        local.write_text(local.read_text().replace("fifth", "locally customized"))
        upstream.write_text(upstream.read_text().replace("first", "upstream v2"))
        displaced = self.update_with_audit("""
            target = Path(os.environ["CODEX_HOME"]) / "workflow/IDENTITY.md"
            def audit(event, args):
                if event == "os.link" and str(args[1]) == str(target):
                    os._exit(76)
        """)
        self.assertEqual(displaced.returncode, 76, displaced.stderr)
        self.assertIn("Latest setup attempt: in progress or incomplete", self.status())
        before = self.home_snapshot()
        self.assertIn(str(local), self.update("--dry-run").stdout)
        self.assertEqual(self.home_snapshot(), before)
        interrupted = self.update_with_audit("""
            import subprocess
            published = False
            def audit(event, args):
                global published
                if published:
                    published = False
                    if not (Path(os.environ["CODEX_HOME"]) / "workflow/IDENTITY.md").read_text().startswith("upstream v2"):
                        return
                    observed = subprocess.check_output([sys.executable, sys.path[0] + "/setup.py", "--status"])
                    print(observed.decode(), flush=True)
                    os._exit(77)
                if event == "os.link" and str(args[1]) == os.environ["CODEX_HOME"] + "/workflow/IDENTITY.md":
                    published = True
        """)
        self.assertEqual(interrupted.returncode, 77, interrupted.stderr)
        self.assertIn("Latest setup attempt: in progress or incomplete\n", interrupted.stdout)
        self.assertIn("Local guidance: unknown", interrupted.stdout)
        self.assertTrue(local.read_text().startswith("upstream v2\n"))
        self.assert_setup_status(RELEASE, revision)
        self.assertIn("Latest setup attempt: in progress or incomplete\n", self.status())
        upstream.write_text(upstream.read_text().replace("upstream v2", "upstream v3"))
        self.run_command("git", "-C", self.source, "add", "workflow/IDENTITY.md")
        self.run_command("git", "-C", self.source, "-c", "user.name=Installer fixture", "-c",
                         "user.email=fixture@example.invalid", "commit", "-qm", "Third guidance revision")
        current = self.run_command("git", "-C", self.source, "rev-parse", "HEAD").stdout.strip()
        self.update()
        self.assert_setup_status(RELEASE, current)
        self.assertEqual(local.read_text(), "upstream v3\nsecond\nthird\nfourth\nlocally customized\n")
        self.assertEqual(config.read_bytes(), original_config)
        for copy in (self.home / ".codex-setup").rglob("*"):
            if copy.is_file():
                self.assertNotIn(b"locally customized", copy.read_bytes())
        for copy in (self.home / ".codex-setup/recovery").glob("*"):
            for excluded in [*private.values(), "locally customized", "fixture-hash"]:
                self.assertNotIn(excluded.encode(), copy.read_bytes())
        self.update("--rollback")
        self.assert_setup_status(RELEASE, revision)
        status = self.status()
        self.assertIn(f"Current checkout source commit: {current}\n", status)
        self.assertIn("Latest setup attempt: completed\n", status)
        self.assertIn("Local guidance: customized\n", status)
        self.assertEqual(local.read_text(), "first\nsecond\nthird\nfourth\nlocally customized\n")
        settings = tomllib.loads(config.read_text())
        self.assertEqual(settings["hooks"]["state"]["fixture"],
                         {"enabled": False, "trusted_hash": "fixture-hash"})
        self.assertEqual(settings["sandbox_mode"], "read-only")
        self.assertNotIn("approval_policy", settings)
        self.assertEqual(settings["model"], "local-model")
        self.assertEqual(settings["mcp_servers"]["private_fixture"]["command"], "/opt/local/fixture")
        for path, contents in private.items():
            self.assertEqual((self.home / path).read_text(), contents)

    def test_retirement_uses_legacy_baselines_when_receipt_guidance_is_malformed(self):
        import json
        self.editable_source()
        self.update()
        guide = "workflow/IDENTITY.md"
        self.run_command("git", "-C", self.source, "rm", "-q", "--", guide)
        receipt = self.home / ".codex-setup/last-success.json"
        release = json.loads(receipt.read_bytes())
        private = self.home / "workflow/local-note.md"
        private.write_text("Private note\n")
        (self.home / ".codex-setup/baseline/workflow/local-note.md").write_bytes(private.read_bytes())
        release["guidance"] = 17
        receipt.write_text(json.dumps(release))
        self.update()
        self.assertFalse((self.home / guide).exists())
        self.assertEqual(private.read_text(), "Private note\n")
        self.assertIn("Local guidance: clean", self.status())

    def test_separate_update_retires_only_unmodified_installed_guidance(self):
        self.editable_source()
        clean, deleted, edited = ("workflow/chat-project.md", "workflow/IDENTITY.md", "workflow/readiness.md")
        git = ("git", "-C", self.source)
        commit = (*git, "-c", "user.name=Installer fixture", "-c",
                  "user.email=fixture@example.invalid", "commit", "-qm")
        retired_contents = "Legacy Chat Project profile.\n"
        (self.source / clean).write_text(retired_contents)
        self.run_command(*git, "add", "-f", "--", clean)
        self.run_command(*commit, "Add legacy profile")
        self.update()
        private = self.home / "workflow/local-note.md"
        private.write_text("Keep local policy.\n")
        receipt = self.home / ".codex-setup/last-success.json"
        previous = receipt.read_bytes()
        (self.home / deleted).unlink()
        (self.home / edited).write_text("Local amendments.\n")
        self.run_command(*git, "rm", "-q", "--", clean, deleted, edited)
        self.run_command(*commit, "Retire old guides")
        before = self.home_snapshot()
        conflict = self.update(check=False)
        self.assertNotEqual(conflict.returncode, 0)
        self.assertIn(str(self.home / edited), conflict.stderr)
        self.assertIn("retry", conflict.stderr)
        self.assertEqual(receipt.read_bytes(), previous)
        # Planning refused before an update began. Keep the prior completed attempt.
        self.assertEqual(self.home_snapshot(), before)
        self.assertIn("Latest setup attempt: completed", self.status())
        saved = self.root / "saved local amendments"
        (self.home / edited).rename(saved)
        (self.home / edited).symlink_to(saved)
        self.assertNotEqual(self.update(check=False).returncode, 0)
        self.assertTrue((self.home / edited).is_symlink())
        (self.home / edited).unlink()
        before = self.home_snapshot()
        self.assertIn(f"Remove {self.home / clean}", self.update("--dry-run").stdout)
        self.assertEqual(self.home_snapshot(), before)
        for attempt in ("recovery", "retry"):
            with self.subTest(attempt=attempt):
                self.update()
                self.assertIn("Local guidance: clean", self.status())
                for path in (clean, deleted, edited):
                    self.assertFalse((self.home / path).exists())
                    self.assertFalse((self.home / ".codex-setup/baseline" / path).exists())
                self.assertEqual(saved.read_text(), "Local amendments.\n")
                self.assertEqual(private.read_text(), "Keep local policy.\n")
        self.update("--rollback")
        self.assertEqual((self.home / clean).read_text(), retired_contents)
        self.assertFalse((self.home / deleted).exists())
        self.assertEqual(saved.read_text(), "Local amendments.\n")

    def test_local_deletion_survives_updates_and_reports_upstream_conflict(self):
        self.editable_source()
        self.update()
        relative = Path("workflow/IDENTITY.md")
        local = self.home / relative
        local.unlink()
        self.update()
        self.assertFalse(local.exists(), "setup restored a locally deleted file")
        upstream = self.source / relative
        upstream.write_text(upstream.read_text() + "\nNew upstream policy.\n")
        before = self.home_snapshot()
        conflict = self.update(check=False)
        self.assertNotEqual(conflict.returncode, 0)
        self.assertIn("deleted", conflict.stderr)
        self.assertIn(str(upstream), conflict.stderr)
        self.assertFalse(local.exists())
        baseline = self.home / ".codex-setup/baseline" / relative
        self.assertIn(str(baseline), conflict.stderr)
        self.assertEqual(self.home_snapshot(), before)
        self.assertIn("Latest setup attempt: completed\n", self.status())
        shutil.copyfile(upstream, baseline)
        self.update()
        self.assertFalse(local.exists())
        guide = self.home / "AGENTS.md"
        source_guide = self.source / "AGENTS.md"
        local_policy = guide.read_bytes().replace(b"# Global Codex instructions", b"# Local policy")
        guide.write_bytes(local_policy)
        source_guide.write_text(source_guide.read_text().replace("# Global Codex instructions", "# New policy"))
        before = self.home_snapshot()
        receipt = self.home / ".codex-setup/last-success.json"
        previous = receipt.read_bytes()
        overlap = self.update(check=False)
        self.assertNotEqual(overlap.returncode, 0)
        self.assertIn(str(guide), overlap.stderr)
        self.assertIn(str(source_guide), overlap.stderr)
        self.assertEqual(guide.read_bytes(), local_policy)
        self.assertEqual(receipt.read_bytes(), previous)
        self.assertEqual(self.home_snapshot(), before)
        self.assertIn("Latest setup attempt: completed\n", self.status())

    def test_first_migration_protects_retired_guidance(self):
        self.legacy_checkout()
        guide = "workflow/IDENTITY.md"
        self.run_command("git", "-C", self.source, "rm", "-q", "--", guide)
        target = self.home / guide
        target.write_text("Local notes")
        conflict = self.update("--migrate", check=False)
        self.assertIn(str(target), conflict.stderr)
        self.assertIn("retry", conflict.stderr)
        self.assertEqual(target.read_text(), "Local notes")
        self.assertTrue((self.home / ".git").is_dir())
        shutil.copy2(SOURCE / guide, target)
        self.update("--migrate")
        self.assertFalse(target.exists())
        self.assertTrue((self.root / "selected.setup-checkout" / guide).exists())

    def test_migration_reports_unexpected_guidance_link_before_recording_success(self):
        self.legacy_checkout()
        target = self.home / "AGENTS.md"
        stopped = self.update_with_audit("""
            target = Path(os.environ["CODEX_HOME"]) / "AGENTS.md"
            def audit(event, args):
                if event == "os.rename" and str(args[1]).endswith(".setup-recovery/git"):
                    target.rename(target.with_name("private"))
                    target.symlink_to("private")
        """, "--migrate")
        self.assertIn(str(target), stopped.stderr)
        self.assertTrue(target.is_symlink())
        self.assertFalse((self.home / ".codex-setup/last-success.json").exists())

    def test_retirement_keeps_a_file_recreated_during_migration(self):
        self.legacy_checkout()
        guide = "workflow/IDENTITY.md"
        self.run_command("git", "-C", self.source, "rm", "-q", "--", guide)
        target = self.home / guide
        target.unlink()
        stopped = self.update_with_audit(f"""
            home = Path(os.environ["CODEX_HOME"])
            target = home / {guide!r}
            def audit(event, args):
                if event == "os.rename" and str(args[1]).endswith(".setup-recovery/git"):
                    target.write_bytes({(SOURCE / guide).read_bytes()!r})
        """, "--migrate")
        self.assertIn(str(target), stopped.stderr)
        self.assertIn("retry", stopped.stderr)
        self.assertEqual(target.read_bytes(), (SOURCE / guide).read_bytes())

    def test_first_migration_can_accept_an_upstream_change_to_a_locally_deleted_file(self):
        self.legacy_checkout()
        relative = Path("workflow/IDENTITY.md")
        local = self.home / relative
        local.unlink()
        upstream = self.source / relative
        upstream.write_text(upstream.read_text() + "\nNew upstream policy.\n")
        baseline = self.home / ".codex-setup/baseline" / relative
        conflict = self.update("--migrate", check=False)
        self.assertNotEqual(conflict.returncode, 0)
        self.assertFalse(baseline.parent.exists())
        commands = [line for line in conflict.stderr.splitlines() if line.startswith("mkdir -p ")]
        self.assertTrue(commands, conflict.stderr)
        self.run_command("sh", "-ec", commands[0])
        self.assertEqual(baseline.read_bytes(), upstream.read_bytes())
        self.update("--migrate")
        self.assertFalse(local.exists())

    def test_graph_preparation_refuses_worktrees_overlapping_a_codex_home(self):
        default_home = self.user / ".codex"
        for private in (self.home, default_home):
            for worktree in (private, private / "nested", private.parent):
                with self.subTest(worktree=worktree):
                    self.run_command("git", "init", "-q", worktree)
                    (worktree / "fixture.py").write_text("def private_ledger(): return 42\n")
                    result = self.run_command(sys.executable, SOURCE / "workflow/prepare-graph.py",
                                              worktree, check=False)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("Codex Home", result.stderr)
                    self.assertFalse((worktree / "graphify-out").exists())

    def test_graph_preparation_can_retry_after_source_is_added(self):
        project = self.root / "source tree"
        self.run_command("git", "init", "-q", project)
        prepare = (sys.executable, SOURCE / "workflow/prepare-graph.py", project)
        first = self.run_command(*prepare, check=False)
        self.assertNotEqual(first.returncode, 0)
        (project / "alpha.py").write_text("def lighthouse_beam(): return 17\n")
        retried = self.run_command(*prepare, check=False)
        self.assertEqual(retried.returncode, 0, retried.stderr)
        self.assertIn("lighthouse_beam", (project / "graphify-out/graph.json").read_text())

    def test_graph_preparation_preserves_unfamiliar_output(self):
        project = self.root / "source tree"
        self.run_command("git", "init", "-q", project)
        (project / "alpha.py").write_text("def lighthouse_beam(): return 17\n")
        output = project / "graphify-out"
        output.mkdir()
        (output / "graph.json").write_bytes(b'{"nodes": [], "links": []}\n')
        (output / "notes.md").write_bytes(b"Keep my annotations.\n")
        before = {p.name: p.read_bytes() for p in output.iterdir()}
        result = self.run_command(sys.executable, SOURCE / "workflow/prepare-graph.py",
                                  project, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("inspect source directly", result.stderr)
        self.assertEqual({p.name: p.read_bytes() for p in output.iterdir()}, before)

    def test_graph_preparation_preserves_incomplete_launcher_installation(self):
        project = self.root / "project"
        self.run_command("git", "init", "-q", project)
        (project / "fixture.py").write_text("def light(): return 42\n")
        tools = self.root / "fixture-tools"
        self.env["UV_TOOL_BIN_DIR"] = str(tools)
        custom = tools / "graphify"
        script = "#!/bin/sh\nexit 88\n"
        custom.write_text(script)
        custom.chmod(0o700)
        uv = tools / "uv"
        uv.unlink(missing_ok=True)
        uv.write_text('#!/bin/sh\necho "uv should not run" >&2\nexit 89\n')
        uv.chmod(0o700)

        result = self.run_command(sys.executable, SOURCE / "workflow/prepare-graph.py",
                                  project, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("select the reviewed Graphify", result.stderr)
        self.assertNotIn("uv should not run", result.stderr)
        self.assertEqual(custom.read_text(), script)
        self.assertFalse((project / "graphify-out").exists())

        # A relative uv tool directory is resolved from the install command's cwd.
        custom.unlink()
        self.env["UV_TOOL_DIR"] = "relative-tools"
        unrelated = self.user / "relative-tools/graphifyy"
        unrelated.mkdir(parents=True)
        uv.write_text('#!/bin/sh\nif [ "$*" = "tool dir" ]; then printf "%s/%s\\n" "$PWD" "$UV_TOOL_DIR"; '
                      'else echo "uv install should not run" >&2; exit 89; fi\n')
        result = self.run_command(sys.executable, SOURCE / "workflow/prepare-graph.py",
                                  project, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f"Graphify already has an environment in {unrelated.parent}", result.stderr)
        self.assertNotIn("uv install should not run", result.stderr)
        self.assertTrue(unrelated.is_dir())

    def test_refresh_preserves_linked_extractor_output(self):
        project = self.root / "source tree"
        self.run_command("git", "init", "-q", project)
        source = project / "sample.py"
        source.write_text("def light(): return 1\n")
        prepare = (sys.executable, SOURCE / "workflow/prepare-graph.py", project)
        self.run_command(*prepare)
        manifest = project / "graphify-out/manifest.json"
        outside = self.root / "private-manifest"
        manifest.rename(outside)
        before = outside.read_bytes()
        manifest.symlink_to(outside)
        source.write_text("def light(): return 2\n")
        refused = self.run_command(*prepare, check=False)
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("inspect source directly", refused.stderr)
        self.assertTrue(manifest.is_symlink())
        self.assertEqual(outside.read_bytes(), before)

    def test_writer_can_prepare_graph_in_selected_worktree(self):
        self.update()
        project = self.root / "source tree"
        self.run_command("git", "init", "-q", project)
        (project / "alpha.py").write_text("def lighthouse_beam():\n    return 17\n")
        (project / "ignored.py").write_text("def private_telescope():\n    return 5\n")
        (project / ".graphifyignore").write_text("ignored.py\n")
        skill = self.user / ".claude/skills/graphify/SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text("Locally maintained observatory instructions.")
        stamp = skill.parent / ".graphify_version"
        stamp.write_text("0.9.100")
        self.env.pop("GRAPHIFY_NO_AUTO_REFRESH", None)
        self.assertFalse((project / "graphify-out").exists())
        self.run_command(sys.executable, self.home / "workflow" / "prepare-graph.py", project)
        graph = (project / "graphify-out/graph.json").read_text()
        self.assertIn("lighthouse_beam", graph)
        self.assertNotIn("private_telescope", graph)
        # Exercise the documented immediate query before the MCP server reconnects.
        import shlex
        inline = (SOURCE / "README.md").read_text().split("`")
        query = next(example for example in inline if 'graphify path "From" "To"' in example)
        query = query.replace('"From"', 'alpha.py').replace('"To"', 'lighthouse_beam')
        query = query.replace("/absolute/worktree", shlex.quote(str(project)))
        tools = self.run_command("uv", "tool", "dir", "--bin").stdout.strip()
        self.env["PATH"] = tools + os.pathsep + self.env["PATH"]
        result = self.run_command("env", *shlex.split(query))
        self.assertIn("lighthouse_beam", result.stdout)
        self.assertEqual((project / "graphify-out/graph.json").read_text(), graph)
        (project / "alpha.py").write_text("def harbor_light(): return 19\n")
        self.run_command(sys.executable, self.home / "workflow" / "prepare-graph.py", project)
        refreshed = (project / "graphify-out/graph.json").read_text()
        self.assertIn("harbor_light", refreshed)
        self.assertNotIn("lighthouse_beam", refreshed)
        # A previous preparation cannot authorize overwriting a curated graph.
        graph_file = project / "graphify-out/graph.json"
        curated = '{"nodes": [], "links": [], "annotation": "manually curated"}\n'
        graph_file.write_text(curated)
        result = self.run_command(sys.executable, self.home / "workflow/prepare-graph.py",
                                  project, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("inspect source directly", result.stderr)
        self.assertEqual(graph_file.read_text(), curated)
        self.assertEqual(stamp.read_text(), "0.9.100")
        self.assertEqual(skill.read_text(), "Locally maintained observatory instructions.")

    def legacy_checkout(self):
        origin = self.root / "fixture origin"
        self.run_command("git", "init", "-q", origin)
        for name in ("setup.py", "VERSION", ".gitignore", "AGENTS.md", "README.md"):
            shutil.copy2(SOURCE / name, origin)
        for name in ("installer", "workflow"):
            shutil.copytree(SOURCE / name, origin / name)
        self.run_command("git", "-C", origin, "add", ".")
        self.run_command("git", "-C", origin, "-c", "user.name=Installer fixture", "-c",
                         "user.email=fixture@example.invalid", "commit", "-qm", "Legacy setup")
        self.source = self.root / "setup source"
        for path in (self.source, self.home):
            self.run_command("git", "clone", "-q", origin, path)

    def test_separate_setup_requires_explicit_migration_before_any_home_change(self):
        self.legacy_checkout()
        before = self.home_snapshot()
        self.env["CODEX_SETUP_CLI"] = str(self.root / "absent")
        refused = self.update(check=False)
        self.assertIn("--migrate", refused.stderr)
        self.assertNotEqual(refused.returncode, 0)
        self.assertEqual(self.home_snapshot(), before)
        self.assertFalse((self.root / "selected.setup-checkout").exists())

    def test_dry_run_shows_migration_only_when_explicitly_selected(self):
        self.legacy_checkout()
        before = self.home_snapshot()
        refused = self.update("--dry-run", check=False)
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("--migrate", refused.stderr)
        preview = self.update("--dry-run", "--migrate")
        self.assertIn(str(self.root / "selected.setup-checkout"), preview.stdout)
        self.assertIn(str(self.root / "selected.setup-recovery/git"), preview.stdout)
        self.assertEqual(self.home_snapshot(), before)
        self.assertFalse((self.root / "selected.setup-checkout").exists())
        self.assertFalse((self.root / "selected.setup-recovery").exists())

    def test_migration_refuses_external_object_stores(self):
        self.legacy_checkout()
        objects = self.home / ".git/objects"
        outside = self.root / "private objects"
        objects.rename(outside)
        objects.symlink_to(outside)
        self.env["CODEX_SETUP_CLI"] = str(self.root / "absent")
        refused = self.update("--migrate", check=False)
        self.assertIn("external object", refused.stderr)
        self.assertTrue(objects.is_symlink())
        self.assertFalse((self.root / "selected.setup-checkout").exists())

        objects.unlink()
        outside.rename(objects)
        self.env["GIT_ALTERNATE_OBJECT_DIRECTORIES"] = str(self.source / ".git/objects")
        self.assertIn("external object", self.update("--migrate", check=False).stderr)
        del self.env["GIT_ALTERNATE_OBJECT_DIRECTORIES"]
        self.run_command("git", "-C", self.home, "worktree", "add", "-q", "--detach", self.root / "linked")
        self.assertIn("linked worktree", self.update("--migrate", check=False).stderr)
        self.assertTrue(objects.is_dir())

    def test_migration_refuses_foreign_destinations_before_writing(self):
        self.legacy_checkout()
        before = self.home_snapshot()
        destination = self.root / "selected.setup-recovery"
        destination.mkdir()
        (destination / "private").write_text("Private notes")
        conflict = self.update("--migrate", check=False)
        self.assertIn(str(destination), conflict.stderr)
        self.assertEqual((destination / "private").read_text(), "Private notes")
        self.assertEqual(self.home_snapshot(), before)

    def test_migration_refuses_other_origins_and_unrelated_history_before_writing(self):
        self.legacy_checkout()
        before = self.home_snapshot()
        git = ("git", "-C", self.source)
        self.run_command(*git, "remote", "set-url", "origin", "https://example.invalid/public.git")
        mismatch = self.update("--migrate", check=False)
        self.assertIn("origin", mismatch.stderr)
        self.assertEqual(self.home_snapshot(), before)
        self.run_command(*git, "remote", "set-url", "origin", self.root / "fixture origin")
        self.run_command(*git, "checkout", "-q", "--orphan", "new-history")
        self.run_command(*git, "-c", "user.name=Installer fixture", "-c",
                         "user.email=fixture@example.invalid", "commit", "-qm", "Independent release")
        unrelated = self.update("--migrate", check=False)
        self.assertIn("common history", unrelated.stderr)
        self.assertEqual(self.home_snapshot(), before)

    def test_guided_migration_rechecks_origin_after_confirmation(self):
        self.legacy_checkout()
        stopped = self.update_with_audit("""
            import subprocess
            def audit(event, args):
                if event == "builtins.input" and "Apply these changes" in args[0]:
                    subprocess.run(["git", "-C", os.environ["CODEX_HOME"], "remote", "set-url",
                                    "origin", "https://example.invalid/other.git"], check=True)
        """, "--migrate", "--configure", input="\n\n\ny\n")
        self.assertNotEqual(stopped.returncode, 0)
        self.assertIn("origin", stopped.stderr)
        self.assertTrue((self.home / ".git").is_dir())
        self.assertFalse((self.home / ".codex-setup").exists())
        self.assertFalse((self.root / "selected.setup-checkout").exists())

    def test_colocated_checkout_preserves_history_index_and_working_edits(self):
        self.legacy_checkout()
        private = self.home / "replacement"
        private.write_text("Once tracked")
        self.run_command("git", "-C", self.home, "add", "-f", "replacement")
        glossary = self.home / "workflow" / "IDENTITY.md"
        glossary.write_text(glossary.read_text() + "\nLocally committed telescope guidance.\n")
        self.run_command("git", "-C", self.home, "add", "workflow/IDENTITY.md")
        self.run_command("git", "-C", self.home, "-c", "user.name=Installer fixture", "-c",
                         "user.email=fixture@example.invalid", "commit", "-qm", "Local committed guidance")
        base = self.run_command("git", "-C", self.home, "rev-parse", "HEAD").stdout
        self.run_command("git", "-C", self.home, "rm", "-q", "replacement")
        private.write_text("Ignored private replacement")
        self.run_command("git", "-C", self.home, "check-ignore", "replacement")
        guide = self.home / "AGENTS.md"
        guide.write_text(guide.read_text() + "\nLocal instruction for Comet.\n")
        self.run_command("git", "-C", self.home, "add", "AGENTS.md")
        guide.write_text(guide.read_text() + "Additional local instructions.\n")
        before = guide.read_bytes()
        (self.home / "auth.json").write_text("private fixture")
        glossary.write_text(glossary.read_text().replace("technical partner", "observatory partner"))
        interrupted = self.update_with_audit("""
            detached = False
            def audit(event, args):
                global detached
                if detached:
                    os._exit(76)
                if event == "os.rename" and str(args[1]).endswith(".setup-recovery/git"):
                    detached = True
        """, "--migrate")
        self.assertEqual(interrupted.returncode, 76, interrupted.stderr)
        self.assertFalse((self.home / ".git").exists())
        self.assertFalse((self.root / "selected.setup-checkout/replacement").exists())
        self.assertEqual(private.read_text(), "Ignored private replacement")
        recovery = self.root / "selected.setup-recovery/git"
        saved = self.root / "original metadata"
        recovery.rename(saved)
        recovery.mkdir()
        refused = self.update(check=False)
        self.assertIn(str(recovery), refused.stderr)
        self.assertIn("retry", refused.stderr)
        recovery.rmdir()
        saved.rename(recovery)
        self.update()
        self.assertIn("observatory partner", glossary.read_text())
        checkout = self.root / "selected.setup-checkout"
        self.assertTrue((checkout / ".git").is_dir())
        self.assertFalse((self.home / ".git").exists())
        self.assertEqual(self.run_command("git", "-C", checkout, "rev-parse", "HEAD").stdout, base)
        self.assertEqual(self.run_command("git", "-C", checkout, "status", "--short").stdout, "MM AGENTS.md\nD  replacement\n M workflow/IDENTITY.md\n")
        self.assertEqual((checkout / "AGENTS.md").read_bytes(), before)
        self.assertFalse((checkout / "auth.json").exists())
        self.assertEqual((self.home / "auth.json").read_text(), "private fixture")
        self.assertIn("Additional local instructions.", guide.read_text())
        self.assertIn("Locally committed telescope guidance.", glossary.read_text())
        self.update()
        private.write_text("Newer private replacement")
        recovery.rename(self.home / ".git")
        self.assertEqual(private.read_text(), "Newer private replacement")
        self.assertEqual((self.home / "AGENTS.md").read_bytes(), before)
        self.assertEqual(self.run_command("git", "-C", self.home, "rev-parse", "HEAD").stdout, base)

    def test_migration_rechecks_source_origin_before_detaching(self):
        self.legacy_checkout()
        stopped = self.update_with_audit(f"""
            import subprocess
            checkout = Path(os.environ["CODEX_HOME"] + ".setup-checkout")
            def audit(event, args):
                global checkout
                if checkout and checkout.exists():
                    checkout = None
                    subprocess.run(["git", "-C", {str(self.source)!r}, "remote", "set-url",
                                    "origin", "https://example.invalid/other.git"], check=True)
        """, "--migrate")
        self.assertNotEqual(stopped.returncode, 0)
        self.assertIn("origin", stopped.stderr)
        self.assertTrue((self.home / ".git").is_dir())
        self.assertFalse((self.root / "selected.setup-recovery/git").exists())

    def test_migration_rechecks_published_checkout_before_detaching(self):
        self.legacy_checkout()
        interrupted = self.update_with_audit("""
            checkout = Path(os.environ["CODEX_HOME"] + ".setup-checkout")
            def audit(event, args):
                global checkout
                if checkout and checkout.exists():
                    original = checkout
                    checkout = None
                    (original / "README.md").write_text("Saved during relocation")
        """, "--migrate")
        self.assertNotEqual(interrupted.returncode, 0)
        self.assertIn("Preserve", interrupted.stderr)
        self.assertTrue((self.home / ".git").is_dir())
        self.assertEqual((self.root / "selected.setup-checkout/README.md").read_text(),
                         "Saved during relocation")

    def test_rollback_rejects_replaced_records_and_unsafe_recovery_files(self):
        import json
        self.update()
        state = self.home / ".codex-setup"
        receipt = state / "last-success.json"
        original = receipt.read_bytes()
        release = json.loads(original)
        copy = state / "recovery" / (release["recovery"] + ".json")
        release["source_commit"] = "0" * 40
        receipt.write_text(json.dumps(release))
        for kind in ("record", "permissions", "link"):
            with self.subTest(kind=kind):
                before = self.home_snapshot()
                refused = self.update("--rollback", check=False)
                self.assertNotEqual(refused.returncode, 0)
                self.assertEqual(self.home_snapshot(), before)
            if kind == "record":
                receipt.write_bytes(original)
                copy.chmod(0o644)
            elif kind == "permissions":
                aside = self.root / "private"
                copy.chmod(0o600)
                copy.rename(aside)
                copy.symlink_to(aside)

    def test_interrupted_update_does_not_promote_or_erase_a_later_save(self):
        self.editable_source()
        self.update()
        receipt = self.home / ".codex-setup/last-success.json"
        last = receipt.read_bytes()
        guide = self.home / "AGENTS.md"
        prior = guide.read_text()
        source = self.source / "AGENTS.md"
        source.write_text("Reviewed update\n")
        failed = self.update_with_audit("""
            def audit(event, args):
                if event == "subprocess.Popen" and args[1][1:3] == ["init", "--global"]:
                    (Path(os.environ["CODEX_HOME"]) / "AGENTS.md").write_text("Later save")
        """)
        self.assertNotEqual(failed.returncode, 0)
        self.assertEqual(receipt.read_bytes(), last)
        self.assertIn("Latest setup attempt: in progress or incomplete", self.status())
        refused = self.update("--rollback", check=False)
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn(str(guide), refused.stderr)
        self.assertEqual(guide.read_text(), "Later save")
        guide.write_text("Reviewed update\n")
        self.update("--rollback")
        self.assertEqual(guide.read_text(), prior)
        self.assertEqual(receipt.read_bytes(), last)
        self.assertIn("Latest setup attempt: completed", self.status())

    def test_unsafe_recovery_directory_stops_before_the_update(self):
        copies = self.home / ".codex-setup/recovery"
        copies.parent.mkdir(parents=True)
        other = self.root / "other"
        other.mkdir()
        copies.symlink_to(other)
        for kind in ("linked", "public"):
            before = self.home_snapshot()
            for args in (("--dry-run",), ()):
                refused = self.update(*args, check=False)
                self.assertNotEqual(refused.returncode, 0)
                self.assertIn(str(copies), refused.stderr)
                self.assertEqual(self.home_snapshot(), before)
                self.assertEqual(list(other.iterdir()), [])
            if kind == "linked":
                copies.unlink()
                copies.mkdir()
                copies.chmod(0o755)

    def test_rollback_reattaches_only_original_git_metadata_and_restores_guidance(self):
        self.legacy_checkout()
        metadata = self.home / ".git"
        original = metadata.stat().st_ino
        guide = self.home / "AGENTS.md"
        prior = guide.read_bytes()
        (self.source / "AGENTS.md").write_text("New guidance\n")
        self.update("--migrate")
        self.assertEqual(guide.read_text(), "New guidance\n")
        saved = self.root / "selected.setup-recovery/git"
        aside = self.root / "private"
        saved.rename(aside)
        saved.symlink_to(aside)
        stopped = self.update("--rollback", check=False)
        self.assertNotEqual(stopped.returncode, 0)
        self.assertFalse(metadata.exists())
        self.assertEqual(guide.read_text(), "New guidance\n")
        saved.unlink()
        aside.rename(saved)
        self.update("--rollback")
        self.assertEqual(metadata.stat().st_ino, original)
        self.assertEqual(guide.read_bytes(), prior)
        self.run_command("git", "-C", self.home, "fsck", "--connectivity-only")
        self.assertTrue((self.root / "selected.setup-checkout/.git").is_dir())

    def test_migration_resumes_both_publication_steps_and_preserves_collisions(self):
        self.legacy_checkout()
        checkout = self.root / "selected.setup-checkout"
        recovery = self.root / "selected.setup-recovery"
        (self.home / "README.md").write_text("Local observatory notes.\n")
        # Kill setup just after each sibling directory becomes visible.
        for destination in (recovery, checkout):
            stopped = self.update_with_audit(f"""
                def audit(event, args):
                    if os.path.isdir({str(destination)!r}):
                        os._exit(78)
            """, "--migrate")
            self.assertEqual(stopped.returncode, 78, stopped.stderr)
            self.assertTrue(destination.is_dir())
            self.assertTrue((self.home / ".git").is_dir())
        saved = self.root / "retained original checkout"
        checkout.rename(saved)
        checkout.mkdir()
        (checkout / "foreign").write_text("owned elsewhere")
        collision = self.update("--migrate", check=False)
        self.assertNotEqual(collision.returncode, 0)
        self.assertIn(str(checkout), collision.stderr)
        self.assertEqual((checkout / "foreign").read_text(), "owned elsewhere")
        self.assertTrue((self.home / ".git").is_dir())
        checkout.rename(self.root / "retained foreign checkout")
        saved.rename(checkout)
        (checkout / "README.md").write_text("Later checkout edits.\n")
        changed = self.update("--migrate", check=False)
        self.assertNotEqual(changed.returncode, 0)
        self.assertEqual((checkout / "README.md").read_text(), "Later checkout edits.\n")
        self.assertTrue((self.home / ".git").is_dir())
        (checkout / "README.md").write_bytes((self.home / "README.md").read_bytes())
        objects = checkout / ".git/objects"
        objects.rename(checkout / "original-objects")
        objects.symlink_to(self.home / ".git/objects")
        unsafe = self.update("--migrate", check=False)
        self.assertIn("external object", unsafe.stderr)
        self.assertTrue((self.home / ".git").is_dir())
        objects.unlink()
        (checkout / "original-objects").rename(objects)
        self.update("--migrate")
        self.assertTrue((recovery / "git").is_dir())
        self.assertFalse((self.home / ".git").exists())
        self.assertEqual((checkout / "README.md").read_text(), "Local observatory notes.\n")

        # Later releases can update without consulting the retired migration siblings.
        checkout.rename(self.root / "archived checkout")
        recovery.rename(self.root / "archived recovery")
        self.run_command("git", "-C", self.source, "-c", "user.name=Installer fixture", "-c",
                         "user.email=fixture@example.invalid", "commit", "-qm", "Next release", "--allow-empty")
        self.update()
        self.assertIn("Latest setup attempt: completed", self.status())

    def test_rtk_download_stops_if_another_launcher_takes_precedence(self):
        launcher = self.root / "fixture-tools/rtk"
        self.env["PATH"] = str(launcher.parent) + os.pathsep + self.env["PATH"]
        stopped = self.update_with_audit(f"""
            def audit(event, args):
                if event == "urllib.Request" and "rtk-oss-" in args[0]:
                    launcher = Path({str(launcher)!r})
                    launcher.write_text("#!/bin/sh\\nexit 88\\n")
                    launcher.chmod(0o755)
        """)
        self.assertNotEqual(stopped.returncode, 0)
        self.assertIn("RTK", stopped.stderr)
        self.assertEqual(launcher.read_text(), "#!/bin/sh\nexit 88\n")
        self.assertFalse((self.user / ".local/bin/rtk").exists())
        self.assertFalse((self.home / "hooks.json").exists())

    def test_native_rtk_replaces_old_command_once_and_preserves_other_hooks(self):
        import json
        self.home.mkdir()
        callbacks = [{"type": "command", "command": "echo local"},
                     {"type": "command", "command": f"{self.home}/bin/rtk hook codex"}]
        path = self.home / "hooks.json"
        path.write_text(json.dumps({"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": callbacks}]}}))
        result = self.update_with_audit("""
            import json
            def audit(event, args):
                if event == "subprocess.Popen" and args[1][1:3] == ["init", "--global"]:
                    path = Path(os.environ["CODEX_HOME"]) / "hooks.json"
                    hooks = json.loads(path.read_text())
                    hooks["hooks"]["Stop"] = [{"hooks": [{"type": "command", "command": "echo concurrent"}]}]
                    path.write_text(json.dumps(hooks))
        """)
        self.assertEqual(result.returncode, 0, result.stderr)
        hooks = path.read_bytes()
        self.assertIn(b"echo concurrent", hooks)
        groups = json.loads(hooks)["hooks"]["PreToolUse"]
        commands = [cmd["command"] for group in groups for cmd in group["hooks"]]
        self.assertIn("echo local", commands)
        self.assertNotIn(f"{self.home}/bin/rtk hook codex", commands)
        self.assertEqual(len([cmd for cmd in commands if cmd.endswith(" hook codex")]), 1)
        self.update()
        self.assertEqual(path.read_bytes(), hooks)

        for copy in (self.home / ".codex-setup/recovery").glob("*"):
            self.assertNotIn(b"echo local", copy.read_bytes())
            self.assertNotIn(b"echo concurrent", copy.read_bytes())
        stopped = self.update_with_audit("""
            def audit(event, args):
                if event == "os.remove" and str(args[0]).endswith("/last-success.json"):
                    os._exit(79)
        """, "--rollback")
        self.assertEqual(stopped.returncode, 79, stopped.stderr)
        self.update("--rollback")
        restored = json.loads(path.read_bytes())["hooks"]
        self.assertEqual(restored["PreToolUse"][0]["hooks"], callbacks)
        self.assertIn("Stop", restored)

    def test_hook_edit_during_staging_survives_retry(self):
        import json
        self.home.mkdir()
        path = self.home / "hooks.json"
        path.write_text('{"hooks": {}}')
        stopped = self.update_with_audit("""
            initialized = False
            def audit(event, args):
                global initialized
                if event == "subprocess.Popen" and args[1][1:3] == ["init", "--global"]:
                    initialized = True
                if initialized and event == "os.chmod" and Path(args[0]).parent == Path(os.environ["CODEX_HOME"]):
                    (Path(os.environ["CODEX_HOME"]) / "hooks.json").write_text(
                        '{"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "echo retained"}]}]}}')
        """)
        self.assertNotEqual(stopped.returncode, 0)
        self.assertIn("retry", stopped.stderr)
        self.assertIn("echo retained", path.read_text())
        self.assert_setup_status("unknown", "unknown")
        self.update()
        hooks = json.loads(path.read_text())["hooks"]
        self.assertIn("PreToolUse", hooks)
        self.assertEqual(hooks["Stop"][0]["hooks"][0]["command"], "echo retained")

    def test_setup_respects_a_disabled_matt_plugin(self):
        self.home.mkdir()
        config = self.home / "config.toml"
        disabled = '[plugins."mattpocock-skills@mattpocock"]\nenabled = false\n'
        config.write_text(disabled)
        for args in (("--dry-run",), ()):
            result = self.update(*args, check=False)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Matt plugin is disabled", result.stderr)
            self.assertEqual(config.read_text(), disabled)
            self.assertEqual(list(self.home.iterdir()), [config])

    def test_setup_reports_a_disabled_review_skill_even_with_an_enabled_plugin(self):
        import json
        self.update()
        added = self.run_command(CODEX, "plugin", "add", "mattpocock-skills@mattpocock", "--json")
        skill = Path(json.loads(added.stdout)["installedPath"]) / "skills/engineering/code-review/SKILL.md"
        config = self.home / "config.toml"
        disabled = config.read_text() + f'\n[[skills.config]]\npath = "{skill}"\nenabled = false\n'
        config.write_text(disabled)
        for args in (("--dry-run",), ()):
            result = self.update(*args, check=False)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("mattpocock-skills:code-review is disabled", result.stderr)
            self.assertEqual(config.read_text(), disabled)

    def install_matt(self, revision):
        self.home.mkdir()
        self.run_command(CODEX, "plugin", "marketplace", "add", "https://github.com/mattpocock/skills.git",
                         "--ref", revision)
        added = self.run_command(CODEX, "plugin", "add", "mattpocock-skills@mattpocock", "--json")
        markets = json.loads(self.run_command(CODEX, "plugin", "marketplace", "list", "--json").stdout)
        checkout = next(m["root"] for m in markets["marketplaces"] if m["name"] == "mattpocock")
        return Path(checkout), Path(json.loads(added.stdout)["installedPath"])

    def test_upgrade_refreshes_matt_marketplace_and_review_skill_with_same_version(self):
        old = "4ae2317ddb22b046e26455e4f9c9b3aaaf62212d"
        checkout, plugin = self.install_matt(old)
        skill = "skills/engineering/code-review/SKILL.md"
        installed = plugin / skill
        previous = installed.read_text()

        self.update()

        self.assertTrue(installed.read_text() != previous, "stale code-review skill after upgrade")
        self.assertEqual(installed.read_text(), self.run_command("git", "-C", checkout, "show", f"HEAD:{skill}").stdout)

        reviewed = installed.read_text()
        source = checkout / skill
        def refuses_edit(path):
            before = path.read_bytes()
            refused = self.update(check=False)
            self.assertNotEqual(refused.returncode, 0)
            self.assertIn("Matt marketplace", refused.stderr)
            self.assertEqual(path.read_bytes(), before)

        self.run_command("git", "-C", checkout, "config", "core.autocrlf", "input")
        script = checkout / "scripts/list-skills.sh"
        original = script.read_bytes()
        script.write_bytes(original.replace(b"\n", b"\r\n"))
        with self.subTest(edit="CRLF"):
            refuses_edit(script)
        script.write_bytes(original)
        self.run_command("git", "-C", checkout, "config", "core.filemode", "false")
        mode = script.stat().st_mode
        script.chmod(0o644)
        with self.subTest(edit="missing execute bit"):
            refuses_edit(script)
            self.assertFalse(os.access(script, os.X_OK))
        script.chmod(mode)

        for flag in (None, "assume-unchanged", "skip-worktree"):
            with self.subTest(flag=flag):
                if flag:
                    self.run_command("git", "-C", checkout, "update-index", f"--{flag}", skill)
                source.write_text("Local marketplace edit\n")
                refuses_edit(source)
                source.write_text(reviewed)
                if flag:
                    self.run_command("git", "-C", checkout, "update-index", f"--no-{flag}", skill)

        # The files can match HEAD while the real index still holds local work.
        source.write_text("Staged marketplace edit\n")
        self.run_command("git", "-C", checkout, "add", skill)
        source.write_text(reviewed)
        refuses_edit(source)
        self.assertEqual(self.run_command("git", "-C", checkout, "show", f":{skill}").stdout,
                         "Staged marketplace edit\n")
        self.run_command("git", "-C", checkout, "restore", "--staged", skill)

        self.run_command("git", "-C", checkout, "config", "status.showUntrackedFiles", "no")
        local = checkout / "skills/local/SKILL.md"
        local.parent.mkdir()
        local.write_text("Local skill\n")
        refuses_edit(local)
        exclude = checkout / ".git/info/exclude"
        exclude.parent.mkdir(exist_ok=True)
        exclude.write_text("skills/local/\n")
        refuses_edit(local)
        local.unlink()

        # A filtered cache edit must also stop rollback.
        changed = reviewed.replace("\n", "\r\n").encode()
        installed.write_bytes(changed)
        refused = self.update("--rollback", check=False)
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("Matt", refused.stderr)
        self.assertEqual(installed.read_bytes(), changed)
        installed.write_text(reviewed)
        self.update("--rollback")
        self.assertEqual(self.run_command("git", "-C", checkout, "rev-parse", "HEAD").stdout.strip(), old)
        self.assertEqual(installed.read_text(), previous)

        stopped = self.update_with_audit("""
            def audit(event, args):
                if event == "subprocess.Popen" and args[1][1:3] == ["init", "--global"]:
                    os._exit(77)
        """)
        self.assertEqual(stopped.returncode, 77, stopped.stderr)
        self.assertEqual(installed.read_text(), reviewed)
        installed.write_text("New local work during interrupted setup\n")
        refused = self.update("--rollback", check=False)
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("Matt", refused.stderr)
        self.assertEqual(installed.read_text(), "New local work during interrupted setup\n")
        self.assertIn("Latest setup attempt: in progress or incomplete", self.status())
        installed.write_text(reviewed)
        self.update("--rollback")
        self.assertEqual(installed.read_text(), previous)

    def test_matt_upgrade_requires_tdd_before_behavior_and_preserves_story_method(self):
        old = "688f28b1fffc493a91d0d92f4a41ec1a8a853194"
        checkout, installed = self.install_matt(old)
        skills = installed / "skills/engineering"
        implement = skills / "implement/SKILL.md"
        previous = implement.read_bytes()
        unchanged = [skills / name / "SKILL.md" for name in ("implement-spec", "code-review", "tdd")]
        expected = [path.read_bytes() for path in unchanged]

        self.update()
        self.assertEqual(self.run_command("git", "-C", checkout, "rev-parse", "HEAD").stdout.strip(), MATT_COMMIT)
        self.assertIn('Before you change behaviour, call the Skill tool with "tdd".', implement.read_text())
        self.assertEqual(implement.read_bytes(), (checkout / implement.relative_to(installed)).read_bytes())
        self.assertEqual([path.read_bytes() for path in unchanged], expected)
        self.update("--rollback")
        self.assertEqual(implement.read_bytes(), previous)
        self.assertEqual(self.run_command("git", "-C", checkout, "rev-parse", "HEAD").stdout.strip(), old)

    def test_matt_upgrade_refreshes_domain_guidance_and_preserves_review(self):
        old = "6634aff3416b6cd9cc6ac825ab68349096ff35eb"
        new = MATT_COMMIT
        checkout, installed = self.install_matt(old)
        domain = installed / "skills/engineering/domain-modeling/SKILL.md"
        review = installed / "skills/engineering/code-review/SKILL.md"
        previous = domain.read_bytes()
        standard = review.read_bytes()

        self.update()
        self.assertIn("### Qualify generic nouns", domain.read_text())
        self.assertEqual(self.run_command("git", "-C", checkout, "rev-parse", "HEAD").stdout.strip(), new)
        self.assertEqual(review.read_bytes(), standard)

        self.update("--rollback")
        self.assertEqual(domain.read_bytes(), previous)
        self.assertEqual(review.read_bytes(), standard)

    def test_rollback_recovers_interrupted_matt_upgrade_and_rollback_between_pins(self):
        old = "793bb190af8077b579b3d0e1b6dcfc5f41c21f6f"
        new = MATT_COMMIT
        checkout, installed = self.install_matt(old)
        review = installed / "skills/engineering/code-review/SKILL.md"
        previous = review.read_bytes()
        for args, revision in (((), new), (("--rollback",), old)):
            with self.subTest(operation=args):
                if args:
                    self.update()
                before = review.read_bytes()
                # Model an interrupted native upgrade after checkout but before the cache refresh.
                stopped = self.update_with_audit(f"""
                    import subprocess
                    def audit(event, args):
                        if event == "subprocess.Popen" and args[1][1:4] == ["plugin", "marketplace", "upgrade"]:
                            subprocess.run(["git", "-C", {str(checkout)!r}, "checkout", "--detach", {revision!r}],
                                           check=True)
                            os._exit(77)
                """, *args)
                self.assertEqual(stopped.returncode, 77, stopped.stderr)
                self.assertEqual(self.run_command("git", "-C", checkout, "rev-parse", "HEAD").stdout.strip(), revision)
                self.assertEqual(review.read_bytes(), before)
                local = installed / "local.md"
                local.write_text("New local work\n")
                refused = self.update("--rollback", check=False)
                self.assertNotEqual(refused.returncode, 0)
                self.assertIn("Matt", refused.stderr)
                self.assertEqual(local.read_text(), "New local work\n")
                local.unlink()
                guide = installed / ("AGENTS.md" if args else "CLAUDE.md")
                contents = guide.read_bytes()
                guide.unlink()
                refused = self.update("--rollback", check=False)
                self.assertNotEqual(refused.returncode, 0)
                self.assertIn("Matt", refused.stderr)
                self.assertFalse(guide.exists())
                guide.write_bytes(contents)
                self.update("--rollback")
                self.assertEqual(self.run_command("git", "-C", checkout, "rev-parse", "HEAD").stdout.strip(), old)
                self.assertEqual(review.read_bytes(), previous)

    def test_retry_refreshes_same_version_installed_plugin_at_pinned_checkout(self):
        self.update()
        import json
        added = self.run_command(CODEX, "plugin", "add", "mattpocock-skills@mattpocock", "--json")
        plugin = Path(json.loads(added.stdout)["installedPath"])
        installed = plugin / "skills/engineering/tdd/SKILL.md"
        reviewed = installed.read_bytes()
        installed.write_bytes(reviewed + b"\nContents from an earlier same-version pin.\n")
        # Previous run reached the pinned marketplace checkout and stopped before plugin add.
        self.update()
        self.assertTrue(installed.read_bytes() == reviewed, "installed skill still contains the stale revision")

        guide = plugin / "AGENTS.md"
        expected = guide.read_bytes()
        guide.unlink()
        self.update()
        self.assertEqual(guide.read_bytes(), expected)

    def test_context7_migration_preserves_private_saved_and_environment_auth(self):
        import tomllib
        self.home.mkdir()
        config = self.home / "config.toml"
        helper = f"{self.home}/bin/codex-context7-key --mcp-headers"
        config.write_text(f'[mcp_servers.context7]\nurl = "https://mcp.context7.com/mcp"\n'
                          f'http_headers_helper = "{helper}"\n')
        saved = self.user / ".local/state/codex/context7/api-key"
        saved.parent.mkdir(parents=True, mode=0o700)
        saved.write_text("fixture-private-saved")
        saved.chmod(0o600)
        self.env["CONTEXT7_API_KEY"] = "fixture-private-env"
        stopped = self.update(check=False)
        self.assertNotEqual(stopped.returncode, 0)
        self.assertIn(str(saved), stopped.stderr)
        self.assertIn("bearer_token_env_var", stopped.stderr)
        self.assertIn(helper, config.read_text())
        self.assertEqual(saved.read_text(), "fixture-private-saved")
        self.assertEqual(saved.stat().st_mode & 0o777, 0o600)
        saved.unlink()
        self.update()
        server = tomllib.loads(config.read_text())["mcp_servers"]["context7"]
        self.assertNotIn("http_headers_helper", server)
        self.assertEqual(server["env_http_headers"]["X-Context7-API-Key"], "CONTEXT7_API_KEY")
        for value in ("fixture-private-saved", "fixture-private-env"):
            self.assertNotIn(value, stopped.stderr + stopped.stdout + config.read_text())

    def test_recovery_refuses_to_copy_private_options_from_retired_registration(self):
        self.home.mkdir()
        (self.home / "config.toml").write_text(
            f'[mcp_servers.workflow]\ncommand = "{self.home}/bin/codex-workflow-mcp"\n'
            'env = { TOKEN = "private-fixture" }\n')
        before = self.home_snapshot()
        for args in (("--dry-run",), ()):
            result = self.update(*args, check=False)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("mcp_servers.workflow", result.stderr)
            self.assertNotIn("private-fixture", result.stderr)
            self.assertEqual(self.home_snapshot(), before)

    def test_native_client_sees_pinned_matt_and_migrated_mcp(self):
        import json
        import tomllib
        self.home.mkdir()
        (self.home / "config.toml").write_text(f"""
[projects."/private/project"]
trust_level = "trusted"
[mcp_servers.workflow]
command = "{self.home}/bin/codex-workflow-mcp"
args = ["--offline", "serve"]
[mcp_servers.graphify]
command = "{self.home}/bin/graphify-mcp"
startup_timeout_sec = 35
[mcp_servers.context7]
url = "https://mcp.context7.com/mcp"
http_headers_helper = "{self.home}/bin/codex-context7-key --mcp-headers"
[mcp_servers.optional_private]
command = "/missing/executable"
""")
        self.update()
        config = tomllib.loads((self.home / "config.toml").read_text())
        self.assertNotIn("workflow", config["mcp_servers"])
        self.assertEqual(config["mcp_servers"]["optional_private"]["command"], "/missing/executable")
        self.assertEqual(config["projects"]["/private/project"]["trust_level"], "trusted")
        info = json.loads(self.run_command(CODEX, "mcp", "get", "context7", "--json").stdout)
        self.assertEqual(info["transport"]["url"], "https://mcp.context7.com/mcp")
        self.assertNotIn("http_headers_helper", config["mcp_servers"]["context7"])
        self.assertEqual(config["mcp_servers"]["graphify"]["startup_timeout_sec"], 35)
        self.assertEqual(config["mcp_servers"]["graphify"]["args"][1], str(self.home / "graphify-project-path-required.json"))
        plugins = json.loads(self.run_command(CODEX, "plugin", "list", "--marketplace", "mattpocock", "--json").stdout)
        self.assertTrue(any(p["version"] == "1.3.2" and p["enabled"] for p in plugins["installed"]))
        before = (self.home / "config.toml").read_bytes()
        self.update()
        self.assertEqual(before, (self.home / "config.toml").read_bytes())

        config_path = self.home / "config.toml"
        with config_path.open("a") as out:
            out.write('\n[projects."/later"]\ntrust_level = "trusted"\n')
        copies = self.home / ".codex-setup/recovery"
        self.assertTrue(copies.is_dir())
        for path in copies.rglob("*"):
            self.assertEqual(path.stat().st_mode & 0o077, 0)
            if path.is_file():
                self.assertNotIn(b"/missing/executable", path.read_bytes())
        self.update("--rollback")
        restored = tomllib.loads(config_path.read_text())
        self.assertIn("/later", restored["projects"])
        self.assertEqual(restored["mcp_servers"]["workflow"]["args"], ["--offline", "serve"])
        self.assertEqual(restored["mcp_servers"]["graphify"],
                         {"command": f"{self.home}/bin/graphify-mcp", "startup_timeout_sec": 35})
        self.assertIn("http_headers_helper", restored["mcp_servers"]["context7"])
        self.assertEqual(restored["mcp_servers"]["optional_private"]["command"], "/missing/executable")

    def test_prepare_uses_updated_registered_graphify_bin_across_client_environments(self):
        import tomllib
        old, selected, desktop = (self.user / name for name in ("old-bin", "new-bin", "desktop-bin"))
        self.env["UV_TOOL_BIN_DIR"] = str(old)
        self.update("--enable", "graphify")
        self.env["UV_TOOL_BIN_DIR"] = str(selected)
        self.update()
        config = tomllib.loads((self.home / "config.toml").read_text())
        self.assertEqual(config["mcp_servers"]["graphify"]["command"], str(selected / "graphify-mcp"))
        del self.env["UV_TOOL_BIN_DIR"]
        self.update()
        config = tomllib.loads((self.home / "config.toml").read_text())
        self.assertEqual(config["mcp_servers"]["graphify"]["command"], str(selected / "graphify-mcp"))
        self.assertEqual(config["mcp_servers"]["graphify"]["env"]["UV_TOOL_BIN_DIR"], str(selected))
        self.env["UV_TOOL_BIN_DIR"] = str(desktop)
        project = self.root / "project"
        self.run_command("git", "init", "-q", project)
        (project / "sample.py").write_text("def first_light(): return 42\n")
        self.run_command(sys.executable, self.home / "workflow/prepare-graph.py", project)
        self.assertTrue((selected / "graphify-mcp").is_file())
        self.assertFalse((desktop / "graphify-mcp").exists())
        self.assertIn("first_light", (project / "graphify-out/graph.json").read_text())

    def test_setup_preserves_a_custom_graphify_command_with_native_arguments(self):
        import tomllib
        self.env["UV_TOOL_BIN_DIR"] = str(self.user / "first")
        self.update("--enable", "graphify")
        config = self.home / "config.toml"
        custom = str(self.user / "special/graphify-mcp")
        config.write_text(config.read_text().replace(str(self.user / "first/graphify-mcp"), custom))
        graph = self.home / "graphify-project-path-required.json"
        graph.write_text('{"fixture": "a user-maintained graph"}')
        self.env["UV_TOOL_BIN_DIR"] = str(self.user / "second")
        self.update("--enable", "graphify")
        self.assertEqual(tomllib.loads(config.read_text())["mcp_servers"]["graphify"]["command"], custom)
        self.assertEqual(graph.read_text(), '{"fixture": "a user-maintained graph"}')

    def test_preview_identifies_retired_launchers_without_replacing_them(self):
        tools = self.user / "bin"
        tools.mkdir()
        self.env["UV_TOOL_BIN_DIR"] = str(tools)
        self.env["CODEX_SETUP_CLI"] = str(tools / "codex")
        installed = self.home / "packages/standalone/current/bin/codex"
        installed.parent.mkdir(parents=True)
        installed.symlink_to(CODEX)
        for name in ("codex", "graphify", "graphify-mcp"):
            (tools / name).write_text(f'#!/bin/sh\nexec {self.home}/bin/{name} "$@"\n')
            (tools / name).chmod(0o700)
        before = self.home_snapshot()
        preview = self.update("--enable", "graphify", "--dry-run")
        self.assertIn(f"Replace {tools / 'codex'}", preview.stdout)
        self.assertIn(str(installed), preview.stdout)
        for name in ("graphify", "graphify-mcp"):
            self.assertIn(f"Remove {tools / name}", preview.stdout)
        self.assertEqual(self.home_snapshot(), before)
        for entry in tools.iterdir():
            self.assertFalse(entry.is_symlink())

    def test_rollback_after_interruption_before_a_launcher_backup(self):
        tools = self.user / ".local/bin"
        tools.mkdir(parents=True)
        self.env["UV_TOOL_BIN_DIR"] = str(tools)
        for name in ("graphify", "rtk"):
            with self.subTest(name=name):
                launcher = tools / name
                original = f'#!/bin/sh\nexec {self.home}/bin/{name} "$@"\n'
                launcher.write_text(original)
                launcher.chmod(0o700)
                stopped = self.update_with_audit(f"""
                    def audit(event, args):
                        if event == "os.rename" and str(args[1]).endswith("/legacy-launchers/{name}"):
                            os._exit(77)
                """, "--enable", "graphify")
                self.assertEqual(stopped.returncode, 77, stopped.stderr)
                self.assertEqual(launcher.read_text(), original)
                self.update("--rollback")
                self.assertEqual(launcher.read_text(), original)
                self.assertFalse((self.home / "AGENTS.md").exists())
                launcher.unlink()

    def test_retired_graphify_launchers_allow_first_use_install(self):
        tools = self.user / "bin"
        tools.mkdir()
        self.env["UV_TOOL_BIN_DIR"] = str(tools)
        for name in ("graphify", "graphify-mcp"):
            old = tools / name
            old.write_text(f'#!/bin/sh\nexec {self.home}/bin/{name} "$@"\n')
            old.chmod(0o700)
        (tools / "custom-helper").write_text("private launcher")
        self.update("--enable", "graphify")
        for name in ("graphify", "graphify-mcp"):
            self.assertFalse((tools / name).exists())
        self.assertEqual((tools / "custom-helper").read_text(), "private launcher")
        replacement = tools / "graphify-mcp"
        replacement.write_text("later tool installation")
        stopped = self.update("--rollback", check=False)
        self.assertNotEqual(stopped.returncode, 0)
        self.assertIn(str(replacement), stopped.stderr)
        self.assertFalse((tools / "graphify").exists())
        self.assertEqual(replacement.read_text(), "later tool installation")
        replacement.unlink()
        self.update("--rollback")
        for name in ("graphify", "graphify-mcp"):
            self.assertEqual((tools / name).read_text(), f'#!/bin/sh\nexec {self.home}/bin/{name} "$@"\n')
            self.assertEqual((tools / name).stat().st_mode & 0o777, 0o700)
