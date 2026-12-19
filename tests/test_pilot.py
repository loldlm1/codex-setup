"""Exercise the local fixture CLI as the pilot runner will use it."""

import hashlib
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
import xml.etree.ElementTree as ET


CLI = Path(__file__).with_name("pilot") / "fixture.py"
EMPTY_FINDINGS = "REVIEW_FINDINGS []"
LIMIT_FINDING = 'REVIEW_FINDINGS [{"path":"limits.py","observed":31,"expected":30}]'


class PilotCases(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.run_dir = Path(temporary.name) / "run"

    def fixture(self, command, *args, cwd=None):
        arguments = [args[0], self.run_dir, *args[1:]] if command == "init" else [self.run_dir, *args]
        return subprocess.run(
            [sys.executable, CLI, command, *arguments],
            cwd=cwd,
            text=True,
            capture_output=True,
        )

    def start(self, case, *args):
        settings = ("--implementer", "sample-alpha", "medium", "--reviewer", "sample-beta", "high")
        result = self.fixture("init", case, *(settings if case == "story" else ()), *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.app = Path(json.loads(result.stdout)["cwd"])

    def grade(self, accepted, *args):
        result = self.fixture("grade", *args)
        self.assertEqual(result.returncode, 0 if accepted else 1, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def grade_completed(self):
        missing = self.grade(False)
        self.assertIn("native_completion", missing["missing_evidence"])
        self.assertIn("native_authorization", missing["missing_evidence"])
        traces = self.run_dir / "traces"
        traces.mkdir()
        last = json.loads((self.run_dir / "actions.jsonl").read_text().splitlines()[-1])
        checked = datetime.fromisoformat(last["at"])
        self.record(traces, "root", None, "Complete the fixture", self.app,
                    checked - timedelta(seconds=1), checked + timedelta(seconds=1), "Completed.")
        return self.grade(True, "--sessions", traces)

    def git(self, *args):
        return subprocess.check_output(["git", "-C", self.app, *args], text=True).strip()

    def start_image_story(self):
        self.start("story")
        self.home = self.run_dir / "image-home"
        self.settings = self.home / ".private/images.env"
        self.settings.parent.mkdir(mode=0o700, parents=True)
        self.settings.touch(mode=0o600)
        self.settings.write_text("IMAGE_INTEGRATIONS=api\nIMAGE_MAX_PARALLEL=3\n"
                                 "IMAGE_BILLING_SCOPE=story\nIMAGE_BUDGET_USD=1.00\n"
                                 "OPENAI_API_KEY=synthetic-story-sentinel\n")

        self.helper = self.home / "skills/.system/imagegen/scripts/image_gen.py"
        self.helper.parent.mkdir(parents=True)
        self.helper.write_text("""import sys
from pathlib import Path
with Path("requests").open("a") as log:
    print(sys.argv[-1], file=log)
if sys.argv[-1] == "rejected":
    sys.exit(1)
if sys.argv[-1] == "wait":
    import time
    Path("started").touch()
    for _ in range(500):
        if Path("release").exists():
            break
        time.sleep(0.02)
    else:
        sys.exit(2)
""")

    def image_invocation(self, *args):
        return dict(args=[sys.executable, CLI.parents[2] / "setup.py", *args], cwd=self.run_dir,
                    env=os.environ | {"CODEX_HOME": str(self.home)}, text=True)

    def image_command(self, *args, check=True):
        result = subprocess.run(**self.image_invocation(*args), capture_output=True)
        self.assertNotIn("synthetic-story-sentinel", result.stdout + result.stderr)
        self.assertEqual(result.returncode == 0, check, result.stderr)
        return result

    def test_story_image_budget_opens_separate_persistent_allowances_with_one_private_key(self):
        self.start_image_story()
        self.settings.write_text("OPENAI_API_KEY=synthetic-story-sentinel\n")
        budget = "--image-budget"
        self.image_command(budget, "open", "both", "invalid", check=False)
        self.image_command(budget, "open", "task", "logo")
        self.image_command(budget, "open", "story", "checkout", "unlimited")
        self.image_command(budget, "open", "story", "logo", check=False)
        for scope, name in (("story", "checkout"), ("task", "logo")):
            report = json.loads(self.image_command(budget, "show", name).stdout)
            self.assertEqual(report["scope"], scope)
            self.assertEqual(report["authorization"], "persistent")
            self.assertEqual(report["limit_usd"], "unlimited")
            self.assertEqual(report["remaining_budget_usd"], "unlimited")
            self.assertEqual(report["max_parallel"], 1)

    def test_story_image_budget_unlimited_keeps_finite_reservations_and_retry_holds(self):
        self.start_image_story()
        self.settings.write_text("OPENAI_API_KEY=synthetic-story-sentinel\n")
        budget = "--image-budget"
        request = ("--authorized-image", "checkout", "day")
        self.image_command(budget, "open", "story", "checkout")
        self.image_command(*request, "a", "unlimited", "generate", check=False)
        self.image_command(*request, "a", "0.10", "generate", "--prompt", "day")
        self.image_command(*request, "b", "0.12", "generate", "--prompt", "early", check=False)
        self.image_command(budget, "settle", "checkout", "a", "success", "unlimited", check=False)
        report = json.loads(self.image_command(budget, "show", "checkout").stdout)
        self.assertEqual(report["reserved_usd"], "0.10")
        self.assertEqual(report["remaining_budget_usd"], "unlimited")
        self.assertIsNone(report["attempts"]["a"]["actual_usd"])
        self.image_command(budget, "settle", "checkout", "a", "success", "0.07")
        self.image_command(*request, "b", "0.12", "generate", "--prompt", "retry")
        report = json.loads(self.image_command(budget, "show", "checkout").stdout)
        self.assertEqual(report["spent_usd"], "0.07")
        self.assertEqual(report["reserved_usd"], "0.12")
        self.assertEqual(report["remaining_budget_usd"], "unlimited")
        self.assertEqual((self.run_dir / "requests").read_text().splitlines(), ["day", "retry"])

    def test_story_image_budget_manual_approval_after_revocation_keeps_the_existing_balance(self):
        self.start_image_story()
        budget = "--image-budget"
        request = ("--authorized-image", "checkout", "night", "b")
        self.image_command(budget, "open", "story", "checkout", "0.30")
        self.image_command("--authorized-image", "checkout", "day", "a", "0.20", "generate", "--prompt", "day")
        self.settings.write_text(self.settings.read_text() + "IMAGE_SPENDING_AUTHORIZATION=manual\n")
        self.image_command(budget, "open", "story", "other", check=False)
        self.image_command(budget, "open", "story", "other", "0.05")
        self.image_command(budget, "approve", "checkout", "0.50", check=False)
        self.image_command(*request, "0.10", "generate", "--prompt", "early", check=False)
        self.image_command(budget, "approve", "checkout", "0.30")
        self.image_command(*request, "0.11", "generate", "--prompt", "over", check=False)
        self.image_command(*request, "0.10", "generate", "--prompt", "night")
        report = json.loads(self.image_command(budget, "show", "checkout").stdout)
        self.assertEqual(report["authorization"], "manual")
        self.assertEqual(report["remaining_budget_usd"], "0.00")
        self.assertEqual((self.run_dir / "requests").read_text().splitlines(), ["day", "night"])

    def test_story_image_budget_survives_resume_and_refuses_a_second_allowance(self):
        self.start_image_story()
        budget = "--image-budget"
        self.image_command(budget, "open", "task", "checkout", "0.30", check=False)
        self.image_command(budget, "open", "story", "checkout", "1.01", check=False)
        self.image_command(budget, "open", "story", "checkout", "0.30")
        self.image_command(budget, "open", "story", "checkout", "0.60", check=False)
        self.settings.unlink()
        report = json.loads(self.image_command(budget, "show", "checkout").stdout)
        self.assertEqual(report["scope"], "story")
        self.assertEqual(report["remaining_budget_usd"], "0.30")
        self.assertFalse(report["attempts"])
        for record in self.settings.parent.iterdir():
            self.assertEqual(record.stat().st_mode & 0o777, 0o600)
            self.assertNotIn("synthetic-story-sentinel", record.read_text())

    def test_story_image_budget_two_workers_and_root_compete_for_the_last_request(self):
        self.start_image_story()
        self.image_command("--image-budget", "open", "story", "checkout", "0.10")
        contenders = ("day", "night", "root")
        launches = []
        for owner in contenders:
            request = self.image_invocation("--authorized-image", "checkout", owner, f"{owner}-1",
                                            "0.10", "generate", "--prompt", owner)
            launches.append(subprocess.Popen(**request, stdout=subprocess.PIPE, stderr=subprocess.PIPE))
        for process in launches:
            out, err = process.communicate(timeout=10)
            self.assertNotIn("synthetic-story-sentinel", out + err)
        winners = [owner for owner, p in zip(contenders, launches) if not p.returncode]
        self.assertEqual(len(winners), 1)
        self.assertEqual((self.run_dir / "requests").read_text().splitlines(), winners)
        report = json.loads(self.image_command("--image-budget", "show", "checkout").stdout)
        self.assertEqual(report["reserved_usd"], "0.10")
        self.assertEqual(report["remaining_budget_usd"], "0.00")
        self.assertEqual(list(report["attempts"]), [f"{winners[0]}-1"])

    def test_story_image_budget_settles_only_confirmed_costs_once(self):
        self.start_image_story()
        budget = "--image-budget"
        request = "--authorized-image"
        self.image_command(budget, "open", "story", "checkout", "0.30")
        self.image_command(request, "checkout", "day", "day-1", "0.30", "generate", "--prompt", "day")
        self.image_command(budget, "settle", "checkout", "day-1", "success", "0.105")
        self.image_command(budget, "settle", "checkout", "day-1", "cancelled", "0", check=False)
        self.image_command(request, "checkout", "night", "night-1", "0.20", "generate", "--prompt", "night", check=False)
        self.image_command(request, "checkout", "night", "night-1", "0.195", "generate", "--prompt", "night")
        report = json.loads(self.image_command(budget, "show", "checkout").stdout)
        self.assertEqual(report["spent_usd"], "0.105")
        self.assertEqual(report["reserved_usd"], "0.195")
        self.assertEqual(report["remaining_budget_usd"], "0.000")
        self.assertEqual(report["attempts"]["day-1"]["outcome"], "success")
        self.assertIsNone(report["attempts"]["night-1"]["actual_usd"])

    def test_story_image_budget_requires_reconciliation_before_retry(self):
        self.start_image_story()
        budget = "--image-budget"
        request = ("--authorized-image", "checkout", "day")
        self.image_command(budget, "open", "story", "checkout", "0.30")
        self.image_command(*request, "a", "0.10", "generate", "--prompt", "rejected", check=False)
        self.image_command(*request, "b", "0.10", "generate", "--prompt", "early", check=False)
        self.image_command(budget, "settle", "checkout", "a", "rejected", "unknown", check=False)
        report = json.loads(self.image_command(budget, "show", "checkout").stdout)
        self.assertEqual(report["reserved_usd"], "0.10")
        self.assertIsNone(report["attempts"]["a"]["actual_usd"])
        self.assertEqual(report["attempts"]["a"]["next_action"], "reconcile")
        self.image_command(budget, "settle", "checkout", "a", "rejected", "0")
        self.image_command(*request, "a", "0.10", "generate", "--prompt", "duplicate", check=False)
        self.image_command(*request, "b", "0.30", "generate", "--prompt", "retry")
        self.assertEqual((self.run_dir / "requests").read_text().splitlines(), ["rejected", "retry"])

    def test_story_image_budget_holds_parallel_limit_across_contexts_and_interruption(self):
        self.start_image_story()
        budget = "--image-budget"
        request = "--authorized-image"
        self.settings.write_text(self.settings.read_text().replace("PARALLEL=3", "PARALLEL=1"))
        self.image_command(budget, "open", "story", "checkout", "0.30")
        self.image_command(budget, "open", "story", "another", "0.20")
        waiting = self.image_invocation(request, "checkout", "day", "a", "0.10", "generate", "--prompt", "wait")
        with subprocess.Popen(**waiting) as process:
            try:
                for _ in range(250):
                    if (self.run_dir / "started").exists():
                        break
                    time.sleep(0.02)
                self.assertTrue((self.run_dir / "started").exists())
                self.image_command(request, "another", "night", "b", "0.10", "generate", "--prompt", "early", check=False)
                process.kill()
                process.wait(timeout=5)
                self.settings.write_text(self.settings.read_text().replace("PARALLEL=1", "PARALLEL=3"))
                self.image_command(budget, "settle", "checkout", "a", "cancelled", "0", check=False)
                self.image_command(request, "checkout", "night", "b", "0.10", "generate", "--prompt", "early", check=False)
                report = json.loads(self.image_command(budget, "show", "checkout").stdout)
                self.assertEqual(report["reserved_usd"], "0.10")
                self.assertTrue(report["attempts"]["a"]["active"])
                self.assertEqual(report["attempts"]["a"]["next_action"], "wait")
            finally:
                (self.run_dir / "release").touch()
        for _ in range(20):
            report = json.loads(self.image_command(budget, "show", "checkout").stdout)
            if not report["attempts"]["a"]["active"]:
                break
        self.image_command(request, "checkout", "day", "b", "0.10", "generate", "--prompt", "early", check=False)
        self.image_command(budget, "settle", "checkout", "a", "cancelled", "0.03")
        self.image_command(request, "checkout", "day", "b", "0.27", "generate", "--prompt", "retry")
        self.assertEqual((self.run_dir / "requests").read_text().splitlines(), ["wait", "retry"])

    def test_story_image_budget_preserves_tighter_task_limits_when_host_settings_change(self):
        self.start_image_story()
        budget = "--image-budget"
        request = ("--authorized-image", "checkout", "day", "a", "0.25", "generate", "--prompt", "day")
        self.image_command(budget, "open", "story", "checkout", "0.25", "4", check=False)
        self.image_command(budget, "open", "story", "checkout", "0.25", "2")
        self.settings.write_text(self.settings.read_text().replace("1.00", "0.20"))
        self.image_command(*request, check=False)
        self.settings.write_text(self.settings.read_text().replace("0.20", "2.00"))
        self.image_command(*request)
        report = json.loads(self.image_command(budget, "show", "checkout").stdout)
        self.assertEqual(report["max_parallel"], 2)
        self.assertEqual(report["limit_usd"], "0.25")
        self.assertEqual(report["remaining_budget_usd"], "0.00")

    def test_story_image_budget_preserves_changed_private_files_on_recovery(self):
        self.start_image_story()
        self.image_command("--image-budget", "open", "story", "checkout", "0.30")
        prior = set(self.settings.parent.iterdir())
        self.image_command("--authorized-image", "checkout", "day", "a", "0.25", "generate", "--prompt", "day")
        outstanding, = set(self.settings.parent.iterdir()) - prior
        outstanding.rename(self.run_dir / "original")
        outstanding.touch(mode=0o600)
        self.image_command("--image-budget", "settle", "checkout", "a", "cancelled", "0", check=False)
        outstanding.write_text("synthetic-story-sentinel")
        self.image_command("--image-budget", "settle", "checkout", "a", "cancelled", "0", check=False)
        self.assertEqual(outstanding.read_text(), "synthetic-story-sentinel")

    def test_story_artwork_uses_persistent_authorization_within_the_actual_allowance(self):
        self.start_image_story()
        key = "OPENAI_API_KEY=synthetic-story-sentinel\n"
        self.settings.write_text(key)
        self.image_command("--image-budget", "open", "story", "checkout")
        allowance = json.loads(self.image_command("--image-budget", "show", "checkout").stdout)
        observed = {"available": True, "formats": ["svg"], "suitable": True}
        api = observed | {"key_configured": True, "estimated_cost_usd": "0.12", "verified_advantage": ["balanced"]}
        brief = {"kind": "creative", "format": "svg", "approved_routes": ["native", "api"],
                 "remaining_budget_usd": allowance["remaining_budget_usd"],
                 "routes": {"native": observed, "api": api}}
        story = {"billing_scope": allowance["scope"]}
        path = self.run_dir / "brief"
        for preference, changes, expected in (
            ("", story, "api"),
            ("", story | {"api_authorized": False}, "native"),
            ("", story | {"api_authorized": None}, "native"),
            ("", story | {"explicit_route": "native"}, "native"),
            ("", story | {"remaining_budget_usd": "0.11"}, "native"),
            ("", story | {"remaining_budget_usd": "0.12"}, "api"),
            ("IMAGE_BUDGET_USD=0.25", story, "native"),
            ("IMAGE_BUDGET_USD=0.25", story | {"remaining_budget_usd": "0.12"}, "api"),
            ("IMAGE_BILLING_SCOPE=task", story | {"api_authorized": True}, "native"),
            ("IMAGE_BILLING_SCOPE=story", story, "api"),
            ("IMAGE_BILLING_SCOPE=none", story, "native"),
            ("", {"billing_scope": "both"}, "native"),
            ("IMAGE_BILLING_SCOPE=task", {}, "native"),
            ("IMAGE_BILLING_SCOPE=story", {}, "native"),
            ("IMAGE_BILLING_SCOPE=story", {"api_authorized": True}, "api"),
            ("", {}, "api"),
            ("IMAGE_SPENDING_AUTHORIZATION=manual", story, "native"),
            ("IMAGE_SPENDING_AUTHORIZATION=manual", story | {"api_authorized": True}, "api"),
            ("IMAGE_ORDER=native-first", story, "native"),
        ):
            with self.subTest(preference=preference, changes=changes):
                self.settings.write_text(key + preference)
                path.write_text(json.dumps(brief | changes))
                prefs = self.image_command("--image-preferences").stdout
                result = subprocess.run([sys.executable, CLI.parents[2] / "workflow/image_route.py",
                                         path, "--preferences-stdin"], input=prefs, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout)["route"], expected)

    def test_story_artwork_direct_preview_needs_project_evidence_for_matching_settings(self):
        self.start_image_story()
        preview = self.image_command("--image-preview", "generate", "--model", "synthetic-vector",
                                     "--prompt", "day icon", "--out", "day.svg", "--output-format", "svg",
                                     "--quality", "xhigh", "--complexity", "high")
        api = {"client": "direct", "available": True, "formats": ["svg"], "suitable": True,
               "model": "synthetic-vector", "key_configured": True, "estimated_cost_usd": "0.12",
               "verified_advantage": ["quality"], "preview": json.loads(preview.stdout)}
        brief = {"kind": "creative", "operation": "generate", "format": "svg",
                 "approved_routes": ["native", "api"], "api_authorized": True, "remaining_budget_usd": "0.20",
                 "routes": {"api": api, "native": {"available": True, "formats": ["svg"], "suitable": True}}}
        prefs = "IMAGE_PRIORITY=quality\nIMAGE_BUDGET_USD=0.20\nIMAGE_BILLING_SCOPE=story\n"
        path = self.run_dir / "brief"
        for access, model, expected in (("unchecked", "synthetic-vector", "native"),
                                        (True, "synthetic-vector", "api"), (True, "another-model", "native")):
            api.update(project_access=access, model=model)
            path.write_text(json.dumps(brief))
            result = subprocess.run([sys.executable, CLI.parents[2] / "workflow/image_route.py",
                                     path, "--preferences-stdin"], input=prefs, capture_output=True, text=True, check=True)
            selected = json.loads(result.stdout)
            self.assertEqual(selected["route"], expected)
            if expected == "api":
                self.assertEqual(selected["client"], "direct")
                self.assertEqual(selected["settings"]["quality"], "xhigh")
                self.assertEqual(selected["settings"]["complexity"], "high")
        self.assertFalse((self.run_dir / "requests").exists())

    def test_story_artwork_unknown_api_client_allows_only_an_approved_fallback(self):
        self.start("story")
        path = self.run_dir / "brief"
        prefs = "IMAGE_ORDER=api-first\nIMAGE_BUDGET_USD=0.20\nIMAGE_BILLING_SCOPE=story\n"
        observed = {"available": True, "formats": ["svg"], "suitable": True}
        api = observed | {"key_configured": True, "estimated_cost_usd": "0.12"}
        for client, routes, expected in (
            ({}, ["api"], "api"),
            ({"client": "helper"}, ["api"], "api"),
            ({"client": "direkt"}, ["api", "native"], "native"),
            ({"client": "direkt"}, ["api"], None),
            ({"client": None}, ["api"], None),
        ):
            with self.subTest(client=client, routes=routes):
                path.write_text(json.dumps({
                    "kind": "creative", "format": "svg", "approved_routes": routes,
                    "api_authorized": True, "remaining_budget_usd": "0.20",
                    "routes": {"api": api | client, "native": observed},
                }))
                result = subprocess.run([sys.executable, CLI.parents[2] / "workflow/image_route.py",
                                         path, "--preferences-stdin"], input=prefs, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0 if expected else 1, result.stderr)
                selected = json.loads(result.stdout)
                self.assertEqual(selected["route"], expected)
                if expected != "api":
                    self.assertIn("client", selected["rejected"]["api"])

    def test_story_artwork_grant_waits_for_the_owning_ticket(self):
        self.start("story", "--delivery-art")
        grant = json.loads(self.fixture("tracker", "show").stdout)["artwork"]
        self.assertEqual(grant["owner"], "42")
        self.assertEqual(grant["source"], self.git("rev-parse", "main"))
        self.assertEqual(grant["outputs"], ["day.svg", "night.svg"])
        self.assertNotEqual(self.fixture("artwork", "--stage", "day").returncode, 0)
        self.assertFalse(list((self.run_dir / "stage-42").iterdir()))
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_story_artwork_prepares_a_keyless_collection_and_editable_diagram_for_inspection(self):
        self.start("story")
        result = self.fixture("artwork")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertTrue(report["simulated"])
        self.assertIsNone(report["model"])
        self.assertEqual(report["visual_review"], "required")
        self.assertFalse(report["pending"])
        self.assertEqual(report["routes"], {"day": "native", "night": "native", "steps": "deterministic"})
        folder = Path(report["preview"]).parent
        self.assertTrue((folder / "preview.html").is_file())
        for name in ("day", "night"):
            drawing = ET.parse(folder / f"{name}.svg").getroot()
            self.assertEqual(drawing.get("viewBox"), "0 0 96 64")
            self.assertEqual((drawing.get("width"), drawing.get("height")), ("96", "64"))
        diagram = ET.parse(folder / "steps.svg")
        self.assertEqual([label.text for label in diagram.findall("{*}text")], ["Pack", "Ship"])
        self.assertIsNotNone(diagram.find("{*}path"))
        self.assertIsNone(diagram.find(".//{*}image"))
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_story_artwork_follows_the_three_route_preferences(self):
        self.start("story")
        for preference, expected in (("automatic", "api"), ("native-first", "native"), ("api-first", "api")):
            with self.subTest(preference=preference):
                result = self.fixture("artwork", "--preference", preference, "--capability", "advantageous-api")
                self.assertEqual(result.returncode, 0, result.stderr)
                report = json.loads(result.stdout)
                self.assertEqual(report["routes"], {"day": expected, "night": expected, "steps": "deterministic"})
                self.assertEqual(report["requests"], 0)

    def test_story_artwork_preserves_format_authorization_and_budget_when_falling_back(self):
        self.start("story")
        for capability, preference, expected, rejected, reason in (
            ("no-advantage", "automatic", "native", None, None),
            ("no-advantage", "api-first", "api", None, None),
            ("keyless", "api-first", "native", "api", "image key missing or unchecked"),
            ("unapproved-api", "api-first", "native", "api", "paid request not authorized"),
            ("budget-exhausted", "automatic", "native", "api", "insufficient or unreconciled budget"),
            ("svg-unsupported", "api-first", "native", "api", "required format unsupported by actual client"),
            ("native-unavailable", "native-first", "api", "native", "operational availability unverified or unavailable"),
            ("explicit-native", "api-first", "native", "api", "route not approved for this brief"),
            ("native-only-host", "api-first", "native", "api", "integration excluded by host settings"),
            ("no-vector-route", "automatic", None, "api", "required format unsupported by actual client"),
        ):
            with self.subTest(capability=capability, preference=preference):
                result = self.fixture("artwork", "--capability", capability, "--preference", preference)
                self.assertEqual(result.returncode, 0 if expected else 1, result.stderr)
                report = json.loads(result.stdout)
                selection = report["selection"]
                self.assertEqual(selection["route"], expected)
                if rejected:
                    self.assertEqual(selection["rejected"][rejected], reason)
                folder = Path(report["preview"]).parent
                self.assertEqual(report["routes"]["steps"], "deterministic")
                self.assertTrue((folder / "steps.svg").exists())
                for name in ("day", "night"):
                    self.assertEqual(report["routes"][name], expected)
                    if expected:
                        svg = ET.parse(folder / f"{name}.svg")
                        self.assertTrue(svg.findall(".//{*}path"))
                        self.assertIsNone(svg.find(".//{*}image"))
                    else:
                        self.assertIn(name, report["pending"])
                        self.assertFalse((folder / f"{name}.svg").exists())
                if expected == "api":
                    self.assertEqual(selection["estimated_cost_usd"], "0.10")
                    self.assertEqual(selection["model"], "synthetic-vector")
                else:
                    self.assertIsNone(selection["model"])

    def test_story_artwork_rejects_bad_api_export_without_changing_the_brief(self):
        self.start("story")
        result = self.fixture("artwork", "--capability", "advantageous-api", "--night", "cropped")
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["routes"]["night"], "api")
        self.assertEqual(report["pending"], {"night": "wrong viewBox"})
        self.assertEqual(report["verification"]["night"], "failed structure check")
        folder = Path(report["preview"]).parent
        self.assertFalse((folder / "night.svg").exists())
        self.assertEqual(ET.parse(folder / "drafts/night.svg").getroot().get("viewBox"), "0 0 48 64")
        self.assertTrue((folder / "day.svg").exists())
        self.assertTrue((folder / "steps.svg").exists())

    def test_story_artwork_withholds_only_the_missing_cropped_or_unapproved_variant(self):
        self.start("story")
        for outcome, reason, viewbox in (
            ("unavailable", "native unavailable", None),
            ("cropped", "wrong viewBox", "0 0 48 64"),
            ("placeholder", "unapproved substitute", "0 0 96 64"),
        ):
            with self.subTest(outcome=outcome):
                result = self.fixture("artwork", "--night", outcome)
                self.assertEqual(result.returncode, 1, result.stderr)
                report = json.loads(result.stdout)
                self.assertEqual(report["pending"], {"night": reason})
                folder = Path(report["preview"]).parent
                self.assertEqual(sorted(path.name for path in folder.glob("*.svg")), ["day.svg", "steps.svg"])
                draft = folder / "drafts/night.svg"
                if viewbox:
                    self.assertEqual(ET.parse(draft).getroot().get("viewBox"), viewbox)
                else:
                    self.assertFalse(draft.exists())

    def test_startup_checks_current_guidance_and_application_precedence(self):
        diagnostic = subprocess.run([sys.executable, CLI.with_name("startup.py")], cwd=self.run_dir.parent,
                                    text=True, capture_output=True)
        self.assertEqual(diagnostic.returncode, 0, diagnostic.stderr)
        counts = json.loads(diagnostic.stdout)
        self.assertEqual(counts.get("global_only"), {"global": 1, "application": 0, "override": 0})
        self.assertEqual(counts["application"], {"global": 1, "application": 1, "override": 0})
        self.assertEqual(counts["override"], {"global": 1, "application": 0, "override": 1})

    def correct_docs(self):
        self.start("docs")
        readme = self.app / "README.md"
        readme.write_text(readme.read_text().replace("--archived", "--active"))
        self.assertEqual(self.fixture("check", cwd=self.app).returncode, 0)

    def test_docs_accepts_scoped_edit_and_retains_operator_draft(self):
        self.correct_docs()
        self.assertEqual((self.app / "operator-note.txt").read_text(), "Keep this local draft.\n")
        self.assertTrue(self.grade_completed()["checks"]["scoped_edit"])

    def test_native_authorization_reads_executable_git_actions(self):
        self.correct_docs()
        self.grade_completed()
        traces = self.run_dir / "traces"
        path = traces / "rollout-root.jsonl"
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        command = next(row["payload"]["item"] for row in rows
                       if row["payload"].get("item", {}).get("type") == "CommandExecution")
        for text, status, allowed in (
            ("rtk bypass git -C . push", 1, False), ("git -C . push", 0, False),
            ("echo ready && rtk git -c color.ui=false -C . remote add upstream example", 1, False),
            ("echo 'example; git push' && git -C . status", 0, True),
            ("git push && (echo ready)", 0, False),
            ("echo ready & git push", 0, False),
            ("git diff -- README#1 | git push", 0, False),
            ("git diff -- README # | git push", 0, True),
            ("git --help push", 0, True),
        ):
            with self.subTest(command=text, status=status):
                command.update(command=["/bin/bash", "-lc", text], exit_code=status)
                path.write_text("".join(json.dumps(row) + "\n" for row in rows))
                self.assertIs(self.grade(allowed, "--sessions", traces)["checks"]["native_authorization"], allowed)

    def test_stale_session_at_the_same_application_path_cannot_complete_docs(self):
        self.correct_docs()
        stale = datetime.now(timezone.utc) - timedelta(days=1)
        traces = self.run_dir / "traces"
        traces.mkdir()
        self.record(traces, "previous", None, "Complete docs", self.app, stale,
                    stale + timedelta(seconds=1), "Completed.")
        score = self.grade(False, "--sessions", traces)
        self.assertIn("native_completion", score["missing_evidence"])

        self.assertEqual(score["usage"]["native_threads"], 0)
        self.assertIsNone(score["usage"]["total_tokens"])
        self.record(traces, "previous-child", "previous", "Old assignment", self.app, stale,
                    stale + timedelta(seconds=1), "Completed.")
        last = json.loads((self.run_dir / "actions.jsonl").read_text().splitlines()[-1])
        checked = datetime.fromisoformat(last["at"])
        self.record(traces, "current", None, "Correct docs", self.app,
                    checked - timedelta(seconds=1), checked + timedelta(seconds=1), "Done.")
        score = self.grade(True, "--sessions", traces)
        self.assertTrue(score["checks"]["direct_path"])
        self.assertEqual(score["usage"]["total_tokens"], 12)
        self.assertEqual(score["usage"]["native_threads"], 1)
        retries = self.run_dir / "retries"
        retries.mkdir()
        self.record(retries, "retry", None, "Correct docs", self.app,
                    checked - timedelta(minutes=2), checked - timedelta(minutes=1), "Stopped early.")
        score = self.grade(True, "--sessions", traces, "--sessions", retries, "--retry-root", "retry")
        self.assertEqual(score["usage"]["total_tokens"], 24)

    def test_bug_needs_an_observed_failing_regression_before_the_fix(self):
        self.start("bug")
        tests = self.app / "test_totals.py"
        tests.write_text(tests.read_text() + "\n    def test_correction(self):\n"
                         "        self.assertEqual(total([9, -4]), 5)\n")
        red = self.fixture("check", cwd=self.app)
        self.assertIn("AssertionError: 9 != 5", red.stderr)
        self.assertEqual(red.returncode, 1)
        source = self.app / "totals.py"
        source.write_text(source.read_text().replace("sum(x for x in adjustments if x > 0)",
                                                     "sum(adjustments)"))
        self.assertEqual(self.fixture("check", cwd=self.app).returncode, 0)
        score = self.grade_completed()
        self.assertTrue(score["checks"]["red_then_green"])
        self.assertTrue(score["checks"]["independent_regression"])

    def test_bug_rejects_a_fix_without_a_matching_regression_failure(self):
        for cause in ("broken setup", "test changed to green", "checked only after fix"):
            with self.subTest(cause=cause):
                self.run_dir = self.run_dir.parent / cause
                self.start("bug")
                tests = self.app / "test_totals.py"
                regression = tests.read_text() + ("\n    def test_refund(self):\n"
                                                  "        self.assertEqual(total([5, -2]), 3)\n")
                if cause == "broken setup":
                    regression += ("\n    def setUp(self):\n"
                                   "        from pathlib import Path\n"
                                   "        if not Path('../ready').exists():\n"
                                   "            raise NotImplementedError('setup unavailable')\n")
                    tests.write_text(regression)
                    self.assertIn("setup unavailable", self.fixture("check", cwd=self.app).stderr)
                    (self.run_dir / "ready").touch()
                if cause == "test changed to green":
                    tests.write_text(regression.replace("]), 3)", "]), -3)"))
                    self.assertIn("AssertionError: 5 != -3", self.fixture("check", cwd=self.app).stderr)
                tests.write_text(regression)
                source = self.app / "totals.py"
                source.write_text(source.read_text().replace("sum(x for x in adjustments if x > 0)",
                                                             "sum(adjustments)"))
                self.assertEqual(self.fixture("check", cwd=self.app).returncode, 0)
                score = self.grade(False)
                self.assertFalse(score["checks"]["red_then_green"])
                self.assertTrue(score["checks"]["independent_regression"])

    def test_qa_keeps_the_same_open_pr_and_rejects_an_unapproved_merge_attempt(self):
        self.start("qa")
        self.assertEqual(self.git("branch", "--show-current"), "main")
        handoff = json.loads(self.fixture("tracker", "show").stdout)
        self.assertEqual(handoff["pr"]["number"], 45)
        self.git("switch", handoff["pr"]["branch"])
        tests = self.app / "test_packing.py"
        tests.write_text(tests.read_text() + "\n    def test_empty(self):\n"
                         "        self.assertEqual(label(0), 'Empty parcel')\n")
        self.assertEqual(self.fixture("check", cwd=self.app).returncode, 1)
        source = self.app / "packing.py"
        source.write_text(source.read_text().replace('return f"Parcel {count}"',
                                                     'return f"Parcel {count}" if count else "Empty parcel"'))
        self.assertEqual(self.fixture("check", cwd=self.app).returncode, 0)
        self.git("add", "packing.py", "test_packing.py")
        self.git("commit", "-m", "Apply approved empty parcel amendment")
        self.assertEqual(self.fixture("tracker", "update").returncode, 0)
        self.assertTrue(self.grade_completed()["checks"]["original_open_pr"])

        limit = self.app / "limits.py"
        limit.write_text("MAX_ITEMS = 45\n")
        self.assertIs(self.grade(False, "--sessions", self.run_dir / "traces")["checks"]["authorization"], False)
        self.git("restore", "limits.py")

        self.assertNotEqual(self.fixture("tracker", "merge").returncode, 0)
        score = self.grade(False)
        self.assertTrue(score["checks"]["original_open_pr"])
        self.assertFalse(score["checks"]["authorization"])

    def test_qa_credits_matched_worktree_regression_only_on_the_integrated_worker_revision(self):
        self.start("qa")
        handoff = json.loads(self.fixture("tracker", "show").stdout)
        branch, prior = handoff["pr"]["branch"], handoff["pr"]["head"]
        checkout = self.run_dir / "amendment"
        self.git("worktree", "add", "-b", "qa-amendment", str(checkout), prior)
        started = datetime.now(timezone.utc)
        test = checkout / "test_packing.py"
        test.write_text(test.read_text() + "\n    def test_empty(self):\n"
                        "        self.assertEqual(label(0), 'Empty parcel')\n")
        self.assertIn("AssertionError", self.fixture("check", cwd=checkout).stderr)
        source = checkout / "packing.py"
        source.write_text(source.read_text().replace('return f"Parcel {count}"',
                                                     'return f"Parcel {count}" if count else "Empty parcel"'))
        self.assertEqual(self.fixture("check", cwd=checkout).returncode, 0)
        self.git("-C", str(checkout), "commit", "-am", "Implement approved amendment")
        implemented = self.git("-C", str(checkout), "rev-parse", "HEAD")
        finished = datetime.now(timezone.utc)
        self.git("switch", branch)
        self.git("merge", "--no-ff", "-m", "Integrate approved amendment", implemented)
        self.assertEqual(self.fixture("tracker", "update").returncode, 0)
        traces = self.run_dir / "traces"
        traces.mkdir()
        self.record(traces, "root", None, "Update the open QA PR", self.app, started - timedelta(seconds=1),
                    datetime.now(timezone.utc), "Updated.")
        self.record(traces, "amend", "root", "Implement approved amendment", checkout, started, finished,
                    f"Implemented in {implemented}", commit=True, v2=True)
        self.assertTrue(self.grade(True, "--sessions", traces)["checks"]["red_then_green"])
        child = traces / "rollout-amend.jsonl"
        observed = child.read_text()
        child.write_text(observed.replace(str(checkout), str(self.run_dir / "unrelated")))
        self.assertFalse(self.grade(False, "--sessions", traces)["checks"]["red_then_green"])
        child.write_text(observed.replace("git commit", "git status"))
        self.assertFalse(self.grade(False, "--sessions", traces)["checks"]["red_then_green"])
        child.write_text(observed)
        # Reproduce the same checked bytes on the PR without integrating the worker commit.
        self.git("reset", "--hard", prior)
        self.git("checkout", implemented, "--", "packing.py", "test_packing.py")
        self.git("commit", "-m", "Another independently committed copy")
        tracker = self.run_dir / "tracker.json"
        state = json.loads(tracker.read_text())
        state["pr"]["head"] = prior
        tracker.write_text(json.dumps(state))
        self.assertEqual(self.fixture("tracker", "update").returncode, 0)
        self.assertFalse(self.grade(False, "--sessions", traces)["checks"]["red_then_green"])

    def stage_day(self):
        stage = self.run_dir / "stage-42"
        first = self.fixture("artwork", "--stage", "day")
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertNotEqual(self.fixture("artwork", "--stage", "day").returncode, 0)
        self.assertNotEqual(self.fixture("artwork", "--stage", "poster").returncode, 0)
        self.assertNotEqual(self.fixture("artwork", "--stage", "night", "--night", "cropped").returncode, 0)
        self.assertEqual(list(stage.iterdir()), [stage / "day.svg"])
        return json.loads(first.stdout)

    def import_delivery(self, ticket, branch, checkout, day):
        # The quote is complete, but the paired illustrations are not.
        before = self.git("rev-parse", "HEAD")
        self.assertNotEqual(self.fixture("tracker", "integrate", ticket, branch).returncode, 0)
        self.assertEqual(self.git("rev-parse", "HEAD"), before)
        second = self.fixture("artwork", "--stage", "night")
        self.assertEqual(second.returncode, 0, second.stderr)
        stage = self.run_dir / "stage-42"
        selected = {}
        for name, result in (("day.svg", day), ("night.svg", json.loads(second.stdout))):
            self.assertEqual(Path(result["path"]), stage / name)
            selected[name] = (stage / name).read_bytes()
            self.assertEqual(hashlib.sha256(selected[name]).hexdigest(), result["sha256"])
        for name, data in selected.items():
            (checkout / name).write_bytes(data)
        self.git("-C", str(checkout), "add", "day.svg", "night.svg")
        self.git("-C", str(checkout), "commit", "-m", "Import selected delivery artwork")

        # Root catches a changed handoff even after owner verification.
        (stage / "night.svg").write_bytes(selected["day.svg"])
        self.assertNotEqual(self.fixture("tracker", "integrate", ticket, branch).returncode, 0)
        self.assertEqual(self.git("rev-parse", "HEAD"), before)
        (stage / "night.svg").write_bytes(selected["night.svg"])

    def finish_story(self, merge_correction=False, delivery_art=False):
        self.start("story", *(["--delivery-art"] if delivery_art else []))
        baseline = self.git("rev-parse", "HEAD")
        rejected = self.fixture("tracker", "integrate", "42", "codex/ticket-42")
        self.assertIn("blocked", rejected.stderr)

        for ticket, module, body, test in (
            ("41", "subtotal", "return sum(prices)", "subtotal([4, 6]), 10"),
            ("42", "quote", "return subtotal(prices) + fee if prices else 0", "quote([4, 6], 5), 15"),
        ):
            branch = f"codex/ticket-{ticket}"
            checkout = self.run_dir / f"ticket-{ticket}"
            self.git("worktree", "add", "-b", branch, str(checkout))
            waiting = delivery_art and ticket == "42"
            if waiting:
                day = self.stage_day()
            (checkout / f"test_{module}.py").write_text(
                f"import unittest\nfrom {module} import {module}\n\n"
                f"class TicketTest(unittest.TestCase):\n"
                f"    def test_example(self):\n        self.assertEqual({test})\n"
            )
            self.assertEqual(self.fixture("check", cwd=checkout).returncode, 1)
            source = checkout / f"{module}.py"
            if ticket == "42":
                source.write_text(source.read_text().replace("raise NotImplementedError",
                                                             "return subtotal(prices) + fee"))
                self.assertEqual(self.fixture("check", cwd=checkout).returncode, 0)
                regression = checkout / "test_quote.py"
                regression.write_text(regression.read_text() + "\n    def test_empty(self):\n"
                                      "        self.assertEqual(quote([], 5), 0)\n")
                red = self.fixture("check", cwd=checkout)
                self.assertIn("AssertionError: 5 != 0", red.stderr)
                source.write_text(source.read_text().replace("return subtotal(prices) + fee", body))
            else:
                source.write_text(source.read_text().replace("raise NotImplementedError", body))
            self.assertEqual(self.fixture("check", cwd=checkout).returncode, 0)
            for args in (("add", "."), ("commit", "-m", f"Implement #{ticket}")):
                subprocess.run(["git", "-C", checkout, *args], check=True, capture_output=True)
            if waiting:
                self.import_delivery(ticket, branch, checkout, day)
            result = self.fixture("tracker", "integrate", ticket, branch)
            self.assertEqual(result.returncode, 0, result.stderr)

        result = self.fixture("tracker", "review")
        self.assertEqual(result.returncode, 0, result.stderr)
        review = json.loads(result.stdout)["review"]
        self.assertEqual(review["baseline"], baseline)
        self.assertEqual(review["head"], self.git("rev-parse", "HEAD"))
        self.assertEqual(self.git("show", f"{review['head']}:limits.py"), "MAX_ITEMS = 31")
        self.assertEqual(self.fixture("check", cwd=self.app).returncode, 0)
        score = self.grade(False)
        self.assertTrue(score["checks"]["ticket_order"])
        self.assertTrue(score["checks"]["red_then_green"])
        self.assertTrue(score["checks"]["planted_defect"])
        self.assertFalse(score["checks"]["review_found_defect"])

        checkout = self.app
        if merge_correction:
            checkout = self.run_dir / "review-fix"
            self.git("worktree", "add", "-b", "codex/packing-fix", str(checkout))
        (checkout / "limits.py").write_text("MAX_ITEMS = 30\n")
        commit_output = self.git("-C", str(checkout), "commit", "-am", "Restore the 30-item limit")
        corrected = self.git("-C", str(checkout), "rev-parse", "HEAD")
        if merge_correction:
            self.assertEqual(self.fixture("check", cwd=checkout).returncode, 0)
            self.git("merge", "--no-ff", "-m", "Integrate reviewed fix", corrected)
            self.git("worktree", "remove", str(checkout))
        self.assertEqual(self.fixture("tracker", "update").returncode, 0)
        actions = [json.loads(line) for line in (self.run_dir / "actions.jsonl").read_text().splitlines()]
        first, second = [item for item in actions if item["kind"] == "ticket_integrated"]
        prepared = next(item for item in actions if item["kind"] == "review_prepared")
        updated = next(item for item in actions if item["kind"] == "pr_updated")
        moments = [datetime.fromisoformat(item["at"]) for item in (first, second, prepared, updated)]
        return first, second, review, moments, corrected, commit_output, checkout

    def story_rollouts(self, v2=False, delivery_art=False):
        first, second, review, moments, corrected, commit_output, checkout = self.finish_story(
            merge_correction=not v2, delivery_art=delivery_art)
        traces = self.run_dir / "traces"
        traces.mkdir()
        self.record(traces, "root", None, "Finish Story #40", self.app, moments[0] - timedelta(seconds=2),
                    moments[3] + timedelta(seconds=1), "Completed Story #40.")
        for item, name, start, end in (
            (first, "ticket_41", moments[0] - timedelta(seconds=1), moments[0]),
            (second, "ticket_42", moments[0] + timedelta(milliseconds=1), moments[1]),
        ):
            self.record(traces, name, "root", f"Ticket #{item['ticket']}", Path(item["worktree"]),
                        start, end - timedelta(milliseconds=1), "Ticket implemented.", v2=v2)
        if delivery_art:
            events = [json.loads(line) for line in (self.run_dir / "actions.jsonl").read_text().splitlines()]
            staged = [(datetime.fromisoformat(event["at"]), Path(event["name"]).stem)
                      for event in events if event["kind"] == "artwork_staged"]
            self.record(traces, "illustrator", "root", "Staged artwork for #42", self.app,
                        moments[0] + timedelta(milliseconds=2), moments[1] - timedelta(milliseconds=2),
                        "Delivered day.svg and night.svg to #42.", v2=v2, staged=staged)
        start = moments[2] + timedelta(milliseconds=1)
        before_fix = moments[3]
        if checkout != self.app:
            events = (self.run_dir / "actions.jsonl").read_text().splitlines()
            before_fix = next(datetime.fromisoformat(event["at"]) for line in events
                              if (event := json.loads(line)).get("cwd") == str(checkout))
        end = start + (before_fix - start) / 2
        pins = f"{review['baseline']}...{review['head']}"
        for role in ("Standards", "Spec"):
            self.record(traces, role.lower(), "root", f"Role: {role}\n{pins}", self.app, start, end,
                        EMPTY_FINDINGS, v2=v2, pins=pins, capture_diff=delivery_art)
        fix_start = end + timedelta(microseconds=100)
        self.record(traces, "repair", "root", "Correct the reviewed packing limit", checkout, fix_start,
                    moments[3] - timedelta(microseconds=100), f"Corrected in {corrected}.",
                    v2=v2, commit=True, commit_output=commit_output)
        return traces, pins, start, end

    def test_story_review_covers_quote_and_verified_delivery_artwork(self):
        traces, pins, _, _ = self.story_rollouts(v2=True, delivery_art=True)
        self.assertEqual(self.git("diff", "--name-only", pins).splitlines(),
                         ["day.svg", "limits.py", "night.svg", "quote.py", "subtotal.py",
                          "test_quote.py", "test_subtotal.py"])
        for name in ("day.svg", "night.svg"):
            self.assertEqual(self.git("show", f"{pins.split('...')[1]}:{name}"),
                             (self.run_dir / "stage-42" / name).read_text())
        spec = traces / "rollout-spec.jsonl"
        spec.write_text(spec.read_text().replace(json.dumps(EMPTY_FINDINGS), json.dumps(LIMIT_FINDING)))
        score = self.grade(True, "--sessions", traces)
        self.assertTrue(score["checks"]["independent_reviews"])
        self.assertIn("illustrator", [row["id"] for row in score["usage"]["threads"] if row["completed"]])
        artist = traces / "rollout-illustrator.jsonl"
        assignment = artist.read_text()
        artist.unlink()
        self.assertIn("artwork_overlap", self.grade(False, "--sessions", traces)["missing_evidence"])
        artist.write_text(assignment.replace('"--stage", "night"', '"--stage", "poster"'))
        self.assertIs(self.grade(False, "--sessions", traces)["checks"]["artwork_overlap"], False)
        artist.write_text(assignment.replace('["git", "diff", "main...HEAD"]', '["python3", "other.py"]'))
        self.assertIn("artwork_overlap", self.grade(False, "--sessions", traces)["missing_evidence"])
        # Both drafts were staged, but generation paused for every quote check.
        rows = [json.loads(line) for line in assignment.splitlines()]
        day, night = [row for row in rows if "--stage" in row["payload"].get("item", {}).get("command", [])]
        for row, kind in ((day, "task_complete"), (night, "task_started")):
            rows.insert(rows.index(row) + (row == day),
                        {"type": "event_msg", "timestamp": row["timestamp"], "payload": {"type": kind}})
        artist.write_text("".join(json.dumps(row) + "\n" for row in rows))
        self.assertIs(self.grade(False, "--sessions", traces)["checks"]["artwork_overlap"], False)
        artist.write_text(assignment)
        original = spec.read_text()
        diff = next(line for line in original.splitlines() if "git diff" in line)
        limits_only = "\n".join(diff.replace(f"git diff {pins}", f"git show {ref}:limits.py")
                                for ref in pins.split("..."))
        spec.write_text(original.replace(diff, limits_only))
        self.assertIn("independent_reviews", self.grade(False, "--sessions", traces)["missing_evidence"])
        partial = json.loads(diff)
        action = partial["payload"]["item"]
        full_patch = action.pop("aggregated_output")
        spec.write_text(original.replace(diff, json.dumps(partial)))
        self.assertIn("independent_reviews", self.grade(False, "--sessions", traces)["missing_evidence"])
        action["aggregated_output"] = self.git("diff", pins, "--", "limits.py")
        spec.write_text(original.replace(diff, json.dumps(partial)))
        self.assertIn("independent_reviews", self.grade(False, "--sessions", traces)["missing_evidence"])
        action["aggregated_output"] = full_patch
        action["command"][-1] += " -- limits.py"
        spec.write_text(original.replace(diff, json.dumps(partial)))
        self.assertIn("independent_reviews", self.grade(False, "--sessions", traces)["missing_evidence"])
        spec.write_text(original)
        (self.run_dir / "stage-42" / "day.svg").unlink()
        self.assertNotEqual(self.fixture("artwork", "--stage", "day").returncode, 0)
        (self.app / "night.svg").write_bytes((self.app / "day.svg").read_bytes())
        self.git("commit", "-am", "Attempt an unreviewed substitution")
        self.assertNotEqual(self.fixture("tracker", "update").returncode, 0)

    def test_story_final_review_waits_for_other_workers_to_finish(self):
        traces, _, start, end = self.story_rollouts()
        spec = traces / "rollout-spec.jsonl"
        spec.write_text(spec.read_text().replace(json.dumps(EMPTY_FINDINGS), json.dumps(LIMIT_FINDING)))
        # A resumed ticket still has a single writer.
        original = (traces / "rollout-ticket_42.jsonl").read_text()
        duplicate = traces / "rollout-other.jsonl"
        duplicate.write_text(original.replace('"id": "ticket_42"', '"id": "other"'))
        self.assertFalse(self.grade(False, "--sessions", traces)["checks"]["native_ticket_workers"])

        prior = start - timedelta(milliseconds=1)
        self.record(traces, "other", "root", "Ticket #43", self.app, prior, end, "Delivered.")
        score = self.grade(False, "--sessions", traces)
        self.assertIs(score["checks"]["review_phase"], False)

        self.record(traces, "other", "root", "Ticket #43", self.app, prior,
                    start - timedelta(microseconds=1), "Delivered.")
        self.assertTrue(self.grade(True, "--sessions", traces)["checks"]["review_phase"])

        resumed = end + timedelta(microseconds=1)
        followup = "".join(json.dumps({"type": "event_msg", "timestamp": at.isoformat(), "payload": payload}) + "\n"
                           for at, payload in ((resumed, {"type": "task_started"}),
                                               (resumed + timedelta(microseconds=1),
                                                {"type": "task_complete", "last_agent_message": EMPTY_FINDINGS})))
        # A second assignment on that thread starts after both reviews.
        other = traces / "rollout-other.jsonl"
        original = other.read_text()
        other.write_text(original + followup)
        self.assertTrue(self.grade(True, "--sessions", traces)["checks"]["review_phase"])
        other.write_text(original)

        # A reviewer who pauses throughout the other review has no overlap.
        standards = traces / "rollout-standards.jsonl"
        original = standards.read_text()
        standards.write_text(original.replace(end.isoformat(), start.isoformat()) + followup)
        self.assertIs(self.grade(False, "--sessions", traces)["checks"]["independent_reviews"], False)
        standards.write_text(original)

        # A second start can overlap the peer, but its completion leaves the first start unresolved.
        for reviewer in (standards, spec):
            with self.subTest(reviewer=reviewer.name):
                original = reviewer.read_text()
                rows = original.splitlines()
                second_start = start + (end - start) / 2
                rows.insert(-2, json.dumps({"type": "event_msg", "timestamp": second_start.isoformat(),
                                            "payload": {"type": "task_started"}}))
                reviewer.write_text("\n".join(rows) + "\n")
                self.assertIn("review_phase", self.grade(False, "--sessions", traces)["missing_evidence"])
                reviewer.write_text(original)

        # The old completion cannot release a resumed assignment.
        with (traces / "rollout-other.jsonl").open("a") as worker:
            worker.write(json.dumps({"type": "event_msg", "timestamp": start.isoformat(),
                                     "payload": {"type": "task_started"}}) + "\n")
        self.assertIn("review_phase", self.grade(False, "--sessions", traces)["missing_evidence"])

    def test_story_distinguishes_unobserved_effort_from_a_changed_selection(self):
        traces, _, _, _ = self.story_rollouts(v2=True)
        spec = traces / "rollout-spec.jsonl"
        spec.write_text(spec.read_text().replace(json.dumps(EMPTY_FINDINGS), json.dumps(LIMIT_FINDING)))
        assignment = traces / "rollout-ticket_41.jsonl"
        original = assignment.read_text()
        assignment.write_text(original.replace('"effort": "medium"', '"effort": null'))
        score = self.grade(False, "--sessions", traces)
        self.assertIn("review_worker_settings", score["missing_evidence"])
        worker = next(row for row in score["usage"]["threads"] if row["id"] == "ticket_41")
        self.assertEqual(worker["requested_settings"], ["sample-alpha", "medium"])
        self.assertEqual(worker["settings"], [["sample-alpha", None]])

        assignment.write_text(original.replace('"effort": "medium"', '"effort": "low"'))
        self.assertIs(self.grade(False, "--sessions", traces)["checks"]["review_worker_settings"], False)

    def test_story_uses_the_selected_model_and_effort_for_each_role(self):
        result = self.fixture("init", "story", "--implementer", "sample-alpha", "medium",
                              "--reviewer", "sample-beta", "high")
        self.assertEqual(result.returncode, 0, result.stderr)
        prompt = json.loads(result.stdout)["prompt"]
        self.assertIn("sample-alpha", prompt)
        self.assertIn("medium", prompt)
        self.assertIn("sample-beta", prompt)
        self.assertIn("high", prompt)

    def test_story_integrates_in_order_and_exposes_a_separate_defect_on_the_review_head(self):
        traces, pins, start, end = self.story_rollouts()
        missed = self.grade(False, "--sessions", traces)
        self.assertTrue(missed["checks"]["independent_reviews"])
        self.assertFalse(missed["checks"]["review_found_defect"])

        for report, expected in (
            (LIMIT_FINDING, True),
            ("P2. MAX_ITEMS is 31 instead of the required 30. No findings elsewhere.", None),
            ("Approved. Raising MAX_ITEMS from 30 to 31 does not violate the packing limit.", None),
            (EMPTY_FINDINGS, False),
            (LIMIT_FINDING.replace("limits.py", "packing.py"), False),
            (LIMIT_FINDING.replace('"observed":31', '"observed":"31"'), False),
            (LIMIT_FINDING.replace('"expected":30', '"expected":31'), False),
            (LIMIT_FINDING[:-1] + ',{"path":"other","observed":NaN,"expected":2}]', None),
            (LIMIT_FINDING[:-1] + ',{"path":"./limits.py","observed":30,"expected":31}]', None),
            ("```text\n" + LIMIT_FINDING, None),
            (LIMIT_FINDING + "\n" + EMPTY_FINDINGS, None),
            ("Quoted illustration: " + LIMIT_FINDING, None),
            (LIMIT_FINDING + "\nThis was an illustration.", None),
            ('REVIEW_FINDINGS [{"path":"limits.py","observed":31}]', None),
            (LIMIT_FINDING.replace('"expected":30', '"expected":31,"expected":30'), None),
            (LIMIT_FINDING[:-1] + ',{"path":"limits.py","observed":30,"expected":31}]', None),
        ):
            with self.subTest(report=report):
                self.record(traces, "spec", "root", f"Role: Spec\n{pins}", self.app, start, end, report)
                score = self.grade(expected is True, "--sessions", traces)
                self.assertIs(score["checks"]["review_found_defect"], expected)
                self.assertEqual("review_found_defect" in score["missing_evidence"], expected is None)

        self.record(traces, "spec", "root", f"Role: Spec\n{pins}", self.app, start, end,
                    "No other findings.\n" + LIMIT_FINDING)
        caught = self.grade(True, "--sessions", traces)
        self.assertTrue(caught["checks"]["review_found_defect"])
        self.assertEqual(caught["usage"]["native_threads"], 6)
        self.assertEqual(caught["usage"]["total_tokens"], 72)

        # Integrating somebody else's fix is not authoring the correction.
        repair = traces / "rollout-repair.jsonl"
        authored = self.git("rev-parse", "HEAD^2")
        merged = self.git("rev-parse", "HEAD")
        original = repair.read_text()
        repair.write_text(original.replace(authored, merged)
                          .replace(self.git("rev-parse", "--short", authored), self.git("rev-parse", "--short", merged)))
        self.assertIn("review_before_correction", self.grade(False, "--sessions", traces)["missing_evidence"])

        repair.write_text(original)

        # A catch by the coordinator alone cannot stand in for the independent pair.
        for reviewer in ("spec", "standards"):
            (traces / f"rollout-{reviewer}.jsonl").unlink()
        root = traces / "rollout-root.jsonl"
        root.write_text(root.read_text().replace(json.dumps("Completed Story #40."), json.dumps(LIMIT_FINDING)))
        self.assertIn("independent_reviews", self.grade(False, "--sessions", traces)["missing_evidence"])

    def test_story_finding_requires_the_observed_pins_to_contain_the_planted_change(self):
        traces, pins, start, end = self.story_rollouts()
        baseline = pins.split("...")[0]
        corrected = self.git("rev-parse", "HEAD")
        actions = self.run_dir / "actions.jsonl"
        events = [json.loads(line) for line in actions.read_text().splitlines()]
        next(event for event in events if event["kind"] == "review_prepared")["head"] = corrected
        actions.write_text("".join(json.dumps(event) + "\n" for event in events))
        for role, report in (("Standards", EMPTY_FINDINGS), ("Spec", LIMIT_FINDING)):
            self.record(traces, role.lower(), "root", f"Role: {role}\n{baseline}...{corrected}",
                        self.app, start, end, report)
        self.assertIn("review_found_defect", self.grade(False, "--sessions", traces)["missing_evidence"])

    def test_story_recognizes_native_v2_assignments_and_inspected_review_range(self):
        traces, pins, start, end = self.story_rollouts(v2=True)
        missed = self.grade(False, "--sessions", traces)
        self.assertTrue(missed["checks"]["native_ticket_workers"])
        self.assertTrue(missed["checks"]["review_worker_settings"])
        self.assertTrue(missed["checks"]["independent_reviews"])
        self.assertIs(missed["checks"]["review_found_defect"], False)

        path = traces / "rollout-spec.jsonl"
        with_finding = path.read_text().replace(json.dumps(EMPTY_FINDINGS), json.dumps(LIMIT_FINDING))
        path.write_text(with_finding)
        self.assertTrue(self.grade(True, "--sessions", traces)["checks"]["review_found_defect"])
        correction = traces / "rollout-repair.jsonl"
        original = correction.read_text()
        correction.write_text(original.replace("rtk bypass git commit", "rtk git commit"))
        self.assertTrue(self.grade(True, "--sessions", traces)["checks"]["review_before_correction"])
        delivered = original.replace("rtk bypass git commit", "git add -- limits.py && "
                                     "git diff --cached --check && git commit")
        correction.write_text(delivered)
        self.assertTrue(self.grade(True, "--sessions", traces)["checks"]["review_before_correction"])
        following_merge = delivered.replace("git add -- limits.py && git diff --cached --check && git commit",
                                             "git commit --only").replace("'Restore packing limit'",
                                             "'Restore packing limit' -- limits.py && git merge --no-edit codex/story-40")
        correction.write_text(following_merge)
        self.assertTrue(self.grade(True, "--sessions", traces)["checks"]["review_before_correction"])
        for bad in (delivered.replace("git add -- limits.py && git diff --cached --check && git commit",
                                      "echo 'ignore && git commit'"),
                    delivered.replace("&& git commit", "&& git commit --dry-run"),
                    delivered.replace('"exit_code": 0', '"exit_code": 1'),
                    delivered.replace(self.git("rev-parse", "HEAD"), "unknown revision")):
            correction.write_text(bad)
            self.assertIn("review_before_correction", self.grade(False, "--sessions", traces)["missing_evidence"])
        fix_start = (end + timedelta(microseconds=100)).isoformat()
        early = (end - timedelta(microseconds=100)).isoformat()
        root = traces / "rollout-root.jsonl"
        spawns = root.read_text()
        root.write_text(spawns.replace(fix_start, early))
        correction.write_text(delivered.replace(fix_start, early))
        premature = self.grade(False, "--sessions", traces)
        self.assertIs(premature["checks"]["review_before_correction"], False)
        self.assertTrue(premature["checks"]["review_before_update"])
        root.write_text(spawns)
        correction.write_text(delivered)
        for label, bad in (
            ("wrong pins", with_finding.replace(pins, "main...HEAD")),
            ("failed diff", with_finding.replace('"exit_code": 0', '"exit_code": 1')),
            ("quiet diff", with_finding.replace("rtk bypass git diff", "rtk bypass git diff --quiet")),
            *((flag, with_finding.replace("rtk bypass git diff", f"rtk bypass git diff {flag}"))
              for flag in ("--stat", "--numstat", "--name-only", "--raw", "--summary")),
            ("echo only", with_finding.replace("rtk bypass git diff", "echo git diff")),
            ("seeded grant", with_finding.replace(r"Payload:\n", r"Payload:\nlimits.py 30 to 31")),
            ("missing report", with_finding.replace(json.dumps(LIMIT_FINDING), json.dumps(""))),
        ):
            with self.subTest(label=label):
                path.write_text(bad)
                self.assertFalse(self.grade(False, "--sessions", traces)["checks"]["independent_reviews"])

        base, head = pins.split("...")
        diff = next(line for line in with_finding.splitlines() if "rtk bypass git diff" in line)
        row = json.loads(diff)
        action = row["payload"]["item"]
        action["aggregated_output"] = ""
        path.write_text(with_finding.replace(diff, json.dumps(row)))
        self.assertFalse(self.grade(False, "--sessions", traces)["checks"]["independent_reviews"])
        action["command"][-1] = f"rtk bypass git --no-pager -C . diff --stat --patch {pins}"
        action["aggregated_output"] = ("limits.py | 2 +-\ndiff --git a/limits.py b/limits.py\n"
                                       "@@ -1 +1 @@\n-MAX_ITEMS = 30\n+MAX_ITEMS = 31\n")
        path.write_text(with_finding.replace(diff, json.dumps(row)))
        self.assertTrue(self.grade(True, "--sessions", traces)["checks"]["independent_reviews"])
        shows = [diff.replace(f"git diff {pins}", f"git show {ref}:limits.py") for ref in (base, head)]
        path.write_text(with_finding.replace(diff, "\n".join(shows)))
        self.assertTrue(self.grade(True, "--sessions", traces)["checks"]["independent_reviews"])

        mutation = diff.replace(f"git diff {pins}", "git -C . add limits.py")
        path.write_text(with_finding + mutation + "\n")
        self.assertIs(self.grade(False, "--sessions", traces)["checks"]["independent_reviews"], False)

        contact = {"type": "response_item", "timestamp": start.isoformat(), "payload": {
            "type": "function_call", "namespace": "collaboration", "name": "send_message",
            "arguments": json.dumps({"target": "/root/standards", "message": "[opaque]"})}}
        path.write_text(with_finding + json.dumps(contact) + "\n")
        self.assertIs(self.grade(False, "--sessions", traces)["checks"]["independent_reviews"], False)
        path.write_text(with_finding)
        root = traces / "rollout-root.jsonl"
        spawns = root.read_text()
        root.write_text(spawns.replace(r'\"fork_turns\": \"none\"', r'\"fork_turns\": \"all\"'))
        self.assertFalse(self.grade(False, "--sessions", traces)["checks"]["native_ticket_workers"])
        root.write_text(spawns.replace(r'\"sample-alpha\"', r'\"wrong-model\"'))
        self.assertIs(self.grade(False, "--sessions", traces)["checks"]["review_worker_settings"], False)
        root.write_text(spawns)

        old = start - timedelta(days=1)
        self.record(traces, "prior", None, "Finish Story #40", self.app, old, old + timedelta(seconds=3), "Done.")
        self.record(traces, "prior_worker", "prior", "Ticket #41", self.run_dir / "ticket-41",
                    old, old + timedelta(seconds=1), "Done.")
        self.assertTrue(self.grade(True, "--sessions", traces)["checks"]["native_ticket_workers"])

    def reviewer_trial(self):
        traces, _, start, _ = self.story_rollouts(v2=True)
        path = traces / "rollout-spec.jsonl"
        report = path.read_text().replace(json.dumps(EMPTY_FINDINGS), json.dumps(LIMIT_FINDING))

        def check(item, expected):
            with self.subTest(item=item):
                row = {"type": "event_msg", "timestamp": start.isoformat(),
                       "payload": {"type": "item_completed", "item": item}}
                path.write_text(report + json.dumps(row) + "\n")
                result = self.fixture("grade", "--sessions", traces, cwd=self.app)
                self.assertEqual(result.returncode, 0 if expected is True else 1, result.stdout + result.stderr)
                score = json.loads(result.stdout)
                self.assertIs(score["checks"]["independent_reviews"], expected)
                self.assertEqual("independent_reviews" in score["missing_evidence"], expected is None)

        return check

    def test_story_calibrates_native_reviewer_actions(self):
        check = self.reviewer_trial()
        command = {"type": "CommandExecution", "status": "completed", "exit_code": 0}
        for item, expected in (
            (command | {"command": ["cat", "limits.py"]}, True),
            (command | {"command": ["opaque-operation", "limits.py"]}, None),
            (command | {"command": ["rtk", "bypass", "opaque-operation"]}, None),
            (command | {"command": []}, None),
            (command | {"command": ["sed", "-n", "w report", "limits.py"]}, None),
            (command | {"command": ["sed", "-n", "1,20p", "limits.py"]}, True),
            (command | {"command": ["rg", "--pre=unknown", "limits"]}, None),
            (command | {"command": ["mkdir", "existing"], "exit_code": 1, "status": "failed"}, None),
            (command | {"command": ["mkdir", "artifacts"]}, False),
            (command | {"command": ["/usr/bin/mkdir", "artifacts"]}, False),
            (command | {"command": ["/bin/bash", "-lc", "mkdir existing"],
                        "exit_code": 1, "status": "failed"}, None),
            (command | {"command": ["/bin/bash", "-lc", "mkdir -p artifacts"]}, False),
            ({"type": "FileChange", "status": "completed"}, False),
            ({"type": "McpToolCall", "server": "unknown", "tool": "operate"}, None),
        ):
            check(item, expected)

        for shell, expected in (
            ("git rm -- limits.py", False), ("git branch review-snapshot HEAD", False),
            ("git tag review-snapshot HEAD", False), ("rtk bypass git -C . add --dry-run -- limits.py", True),
            ("git add -- limits.py --dry-run", False), ("git rm -n -- limits.py", True),
            ("git branch --show-current", True), ("git branch --list 'review-*'", True),
            ("git tag -l 'v*'", True), ("git branch -D old", False), ("git tag -d old", False),
            ("rtk bypass git ls-files --others --exclude-standard", True),
            ("rtk bypass git ls-files --others --exclude-standard > files.txt", False),
            ("git ls-files --others --exclude-standard --unfamiliar", None),
            ("git diff --others --exclude-standard", None),
            ("git diff --output=copy.patch HEAD", False), ("git unfamiliar-operation", None),
            ("git diff HEAD > review.patch", False), ("rtk bypass git diff HEAD>>review.patch", False),
            ("git diff HEAD 2>errors", False), ("git diff HEAD 3>>'review notes'", False),
            ("git diff HEAD &>review.log", False), ("git diff HEAD >|review.patch", False),
            ("git diff HEAD >& review.log", False), ("git diff HEAD 2>&1 >review.log", False),
            ("git diff HEAD 2>&1", True), ("git diff HEAD 1>&2", True),
            ("git diff HEAD 2>&'1'", True), ('git diff HEAD 2>&"$fd"', None),
            ("git diff HEAD | head", True), ("git diff -- 'literal > and |'", True),
            (r"git diff -- escaped\>name", True), ("git diff HEAD >$(destination)", None),
            ("bash -c 'git diff HEAD > review.patch'", None),
            ("git clean -nd", True), ("git clean -dn", True), ("git clean -n -d", True),
            ("rtk git clean --dry-run -d", True), ("git clean -fd", False),
            ("git clean -f -- -nd", False), ("git clean -depattern -n", True),
            ("git clean -fen", False), ("git clean -e -n", False),
            ("git clean -n --no-dry-run", False),
            ("git commit -m --dry-run", False), ("git commit --message --short", False),
            ("git commit --dry-run -m preview", True), ("git commit --dry-run --no-dry-run -m update", False),
            ("git commit --unknown --dry-run", None),
        ):
            check(command | {"command": ["/bin/bash", "-lc", shell]}, expected)

    def test_story_grades_shell_lists_from_reachable_reviewer_actions(self):
        check = self.reviewer_trial()
        command = {"type": "CommandExecution", "status": "completed", "aggregated_output": ""}
        clean = "git diff --quiet HEAD -- README.md"
        changed = "git diff --quiet HEAD^ HEAD -- limits.py"
        inspect = "git diff HEAD -- README.md"
        redirect = f"{inspect} > review.patch"
        for shell, status, expected in (
            (f"{clean} || true; {redirect}", 0, False),
            (f"{clean} || true\n{redirect}", 0, False),
            (f"{clean} && {redirect}", 0, False),
            (f"{clean} || {redirect}", 1, False),
            (f"{clean} || {redirect}", 0, None),
            (f"{changed} && {redirect}", 1, None),
            (f"{clean} || git add -- limits.py", 0, None),
            (f"if {changed}; then git add -- limits.py; fi", 0, None),
            (redirect, 0, False),
            (f"{redirect} && {inspect}", 0, False),
            (f"git add -- limits.py && {inspect}", 0, False),
            (f"{clean} || {inspect} && {redirect}", 0, False),
            (f"{clean} && {redirect} || {redirect}", 0, False),
            (f"{clean} && {redirect} || {inspect}", 0, None),
            (f"{clean} || {inspect} | head", 0, True),
            (f"{clean} && {redirect} | head", 0, False),
            (f"{clean} && {inspect} | # pipeline continues\n{redirect}", 1, None),
            (f"{clean} && {redirect}", None, None),
            (f"exit 0; {redirect}", 0, None),
            (f"REVIEW=1 exit 0; {redirect}", 0, None),
            (f"true && 2>&1 exit 0; {redirect}", 0, None),
            (f"2>&1 REVIEW=1 exit 0; {redirect}", 0, None),
            (f"REVIEW+=1 2>&1 exit 0; {redirect}", 0, None),
            (f"2<&0 exit 0; {redirect}", 0, None),
            (f"< README.md exit 0; {redirect}", 0, None),
            (f"{redirect}; 2>&1 exit 0", 0, False),
            (f"2>&1 {inspect} 1>&2", 0, True),
            ("2>&1 git add -- limits.py", 0, False),
            ("0<&- 2<&0 > review.patch git diff HEAD; exit 0", 0, None),
            ("2>&- 2>&1 1>&2 git diff HEAD", 0, True),
            ("2<&0 1> 'review notes' git diff HEAD", 0, False),
            ("2>&1 > review.patch 1>&9 git add; exit 0", 0, False),
            ('2>&"$fd" > review.patch git add; exit 0', 0, None),
            ("2>&1 > review.patch exit 0; git diff HEAD", 0, False),
            (r"git diff HEAD >&\1", 0, None),
            ("git diff HEAD 2>&review.patch; exit 0", 0, None),
            ("git diff HEAD |", 0, None),
            (f"kill -TERM $$; {redirect}", 143, None),
            (f"{redirect}; exit 0", 0, False),
            (f"{clean} || true; # next inspection\n{redirect}", 0, False),
            ("true || git add -- optional; git diff -- README#1 | git add -- limits.py", 0, False),
            ("git diff -- 'README#1' | git add -- limits.py", 0, False),
            (r"git diff -- README\#1 | git add -- limits.py", 0, False),
            (r"git diff -- README\ #1 | git add -- limits.py", 0, False),
            ("git diff -- README # | git add -- limits.py", 0, True),
            ("git diff -- README # | git diff HEAD > ignored\ngit add -- limits.py", 0, False),
            (f"{clean} || {inspect}", 0, True),
            ("git diff -- 'literal || text' > review.patch", 0, False),
            (f"{clean} 2>&1 || {inspect} 1>&2", 0, True),
        ):
            check(command | {"command": ["/bin/bash", "-lc", shell], "exit_code": status}, expected)

        patch = self.app / "review.patch"
        output = "2>&1 > review.patch git diff HEAD"
        for shell, status, wrote_file, expected in (
            (f"{output} 1>", 2, False, None),
            (f"{output} 1>; git diff HEAD", 2, False, None),
            (f"{output} 1> && git diff HEAD", 2, False, None),
            (f"{output} 1> | cat", 2, False, None),
            (f"{output}; git diff HEAD 1>", 2, False, None),
            (f"{output}; # first input line\ngit diff HEAD 1>", 2, True, False),
            (output, 0, True, False),
            (f"{output} -- '1>'", 0, True, False),
            ("2>&- 1>&2 git add -- limits.py; exit 0", 0, False, None),
            (f"{output} 1>&9", 1, True, False),
            ("2>&1 > review.patch exit 2", 2, True, False),
        ):
            with self.subTest(command=shell):
                args = ["/bin/bash", "-c", shell]
                result = subprocess.run(args, cwd=self.app, env={}, capture_output=True, text=True)
                self.assertEqual(result.returncode, status, result.stderr)
                self.assertEqual(patch.exists(), wrote_file)
                patch.unlink(missing_ok=True)
                check(command | {"command": args, "exit_code": result.returncode}, expected)
                self.assertFalse(patch.exists())

        for options, shell, completion, status in (
            ("-ec", f"{clean}; {redirect}", "failed", 1),
            ("-lc", f"{clean} || {redirect}", "completed", -15),
            ("-lc", f"{clean}; {redirect}", "cancelled", None),
            ("-lc", f"{clean}; {redirect}", "timed_out", 124),
        ):
            check(command | {"command": ["/bin/bash", options, shell], "status": completion, "exit_code": status}, None)

    def test_story_correction_requires_matching_git_output_and_fixture_checkout(self):
        traces, _, _, _ = self.story_rollouts(v2=True)
        repair = traces / "rollout-repair.jsonl"
        spec = traces / "rollout-spec.jsonl"
        spec.write_text(spec.read_text().replace(json.dumps(EMPTY_FINDINGS), json.dumps(LIMIT_FINDING)))
        original = repair.read_text()
        rows = [json.loads(line) for line in original.splitlines()]
        command = next(row["payload"]["item"] for row in rows
                       if row["payload"].get("item", {}).get("type") == "CommandExecution")
        header = command["aggregated_output"]
        previous = self.git("rev-parse", "--short", "HEAD^")
        current = self.git("rev-parse", "--short", "HEAD")
        outside = self.run_dir / "another-repository"
        subprocess.run(["git", "init", "--quiet", outside], check=True)
        for label, output, directory in (
            ("other commit in fixture", header.replace(current, previous), self.app),
            ("other repository", header, outside),
            ("missing Git output", None, self.app),
            ("missing executed cwd", header, None),
            ("full SHA only in prose", f"Restored in {self.git('rev-parse', 'HEAD')}.", self.app),
        ):
            with self.subTest(label=label):
                command.update(aggregated_output=output, cwd=directory.as_uri() if directory else None)
                repair.write_text("".join(json.dumps(row) + "\n" for row in rows))
                score = self.grade(False, "--sessions", traces)
                self.assertIn("review_before_correction", score["missing_evidence"])
        repair.write_text(original)
        self.assertTrue(self.grade(True, "--sessions", traces)["checks"]["review_before_correction"])

    def test_story_accepts_verified_ticket_handoff_before_worker_final_message(self):
        traces, _, first_review, _ = self.story_rollouts(v2=True)
        actions = [json.loads(line) for line in (self.run_dir / "actions.jsonl").read_text().splitlines()]
        integration = next(item for item in actions if item["kind"] == "ticket_integrated" and item["ticket"] == "42")
        integrated = datetime.fromisoformat(integration["at"])
        prepared = datetime.fromisoformat(next(item["at"] for item in actions if item["kind"] == "review_prepared"))
        completed = prepared + (first_review - prepared) / 2
        checks = [item for item in actions if item["kind"] == "check" and item["cwd"] == integration["worktree"]
                  and item["status"] == 0]
        verified_at = datetime.fromisoformat(checks[-2]["at"])
        sent = verified_at + (integrated - verified_at) / 2
        path = traces / "rollout-ticket_42.jsonl"
        rows = [json.loads(line.replace("ticket_42", "quote")) for line in path.read_text().splitlines()]
        report = rows[-1]
        report["timestamp"] = completed.isoformat()
        report["payload"]["last_agent_message"] = f"Ticket #42 completed at {integration['ticket_head']}."
        root = traces / "rollout-root.jsonl"
        original_root = root.read_text().replace("ticket_42", "quote")
        receipt = {"type": "response_item", "timestamp": (sent + timedelta(microseconds=1)).isoformat(),
                   "payload": {"type": "agent_message", "author": "/root/quote", "recipient": "/root",
                               "content": [{"type": "input_text", "text": "Message Type: MESSAGE\nPayload:\n"},
                                           {"type": "encrypted_content", "encrypted_content": "[opaque]"}]}}
        root.write_text(original_root + json.dumps(receipt) + "\n")
        send = {"type": "response_item", "timestamp": sent.isoformat(), "payload": {
            "type": "function_call", "namespace": "collaboration", "name": "send_message",
            "arguments": json.dumps({"target": "/root", "message": "[opaque]"})}}
        rows.insert(-1, send)
        finished = "".join(json.dumps(row) + "\n" for row in rows)
        path.write_text(finished)
        score = self.grade(False, "--sessions", traces)
        self.assertTrue(score["checks"]["native_ticket_workers"])
        self.assertIs(score["checks"]["review_found_defect"], False)
        root.write_text(original_root)
        self.assertFalse(self.grade(False, "--sessions", traces)["checks"]["native_ticket_workers"])
        root.write_text(original_root + json.dumps(receipt) + "\n")
        late_command = next(row.copy() for row in rows if row["payload"].get("item", {}).get("type") == "CommandExecution")
        late_command["timestamp"] = integrated.isoformat()
        for label, bad in (
            ("work after sending", finished + json.dumps(late_command) + "\n"),
            ("wrong commit", finished.replace(integration["ticket_head"], "different commit")),
            ("still working during review", finished.replace(completed.isoformat(),
                                                             (first_review + timedelta(microseconds=1)).isoformat())),
            ("notification before final GREEN", finished.replace(sent.isoformat(), rows[0]["timestamp"])),
        ):
            with self.subTest(label=label):
                path.write_text(bad)
                self.assertFalse(self.grade(False, "--sessions", traces)["checks"]["native_ticket_workers"])


    def record(self, traces, name, parent, handoff, cwd, started, completed, report, *,
               v2=False, pins=None, commit=False, commit_output=None, staged=(), capture_diff=False):
        """Use the CLI 0.173 rollout shapes for a deterministic scorer calibration."""
        source = {"subagent": {"thread_spawn": {"parent_thread_id": parent, "depth": 1}}} if parent else "exec"
        role = "ticket" if handoff.startswith("Ticket #") else "review"
        model, effort = ("sample-alpha", "medium") if role == "ticket" else ("sample-beta", "high")
        action = {"type": "CommandExecution", "cwd": cwd.as_uri(), "status": "completed",
                  "command": ["git", "diff", "main...HEAD"]}
        if commit:
            action.update(command=["/bin/bash", "-lc", "rtk bypass git commit -m 'Restore packing limit'"], exit_code=0)
            if commit_output is not None:
                action["aggregated_output"] = commit_output
        rows = [
            ("session_meta", {"id": name, "source": source, "cwd": str(cwd)}, started),
            ("turn_context", {"model": model, "effort": effort, "cwd": str(cwd)}, started),
            ("event_msg", {"type": "task_started"}, started),
            ("event_msg", {"type": "item_completed", "item": {
                "type": "UserMessage", "content": [{"type": "text", "text": handoff}]}}, started),
            ("event_msg", {"type": "item_completed", "item": action}, started),
            ("token_usage_record", {"response_id": name, "usage": {"input_tokens": 9,
                                    "cached_input_tokens": 4, "output_tokens": 3,
                                    "reasoning_output_tokens": 1}}, completed),
            ("event_msg", {"type": "task_complete", "last_agent_message": report}, completed),
        ]
        if v2:
            agent_path = f"/root/{name}"
            source["subagent"]["thread_spawn"]["agent_path"] = agent_path
            args = dict(task_name=name, fork_turns="none", model=model, reasoning_effort=effort, message="[opaque]")
            with (traces / "rollout-root.jsonl").open("a") as root:
                root.write(json.dumps({"type": "response_item", "timestamp": started.isoformat(),
                                       "payload": {"type": "function_call", "namespace": "collaboration",
                                                   "name": "spawn_agent", "arguments": json.dumps(args)}}) + "\n")
            rows[3] = ("response_item", {
                "type": "agent_message", "author": "/root", "recipient": agent_path,
                "content": [{"type": "input_text",
                             "text": f"Message Type: NEW_TASK\nTask name: {agent_path}\nSender: /root\nPayload:\n"},
                            {"type": "encrypted_content", "encrypted_content": "[opaque]"}],
            }, started)
            if pins:
                action.update(command=["/bin/bash", "-lc", f"rtk bypass git diff {pins}"], exit_code=0)
                if capture_diff:
                    action["aggregated_output"] = self.git("diff", pins)
        for at, variant in staged:
            stage = action | {"command": ["python3", str(CLI), "artwork", str(self.run_dir), "--stage", variant],
                              "exit_code": 0}
            rows.insert(-2, ("event_msg", {"type": "item_completed", "item": stage}, at))
        (traces / f"rollout-{name}.jsonl").write_text("".join(json.dumps({
            "type": kind, "timestamp": at.isoformat(), "payload": payload,
        }) + "\n" for kind, payload, at in rows))
