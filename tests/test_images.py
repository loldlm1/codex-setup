"""Public image CLI checks in a fresh Codex Home. No live provider requests."""
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


# Emulate the host interpreter with an in-memory HTTPS service, including in
# isolated children. Neither the production host nor TLS settings are configurable.
PROVIDER = r"""
import http.client
import io
import json
import os
from pathlib import Path
import runpy
import sys

class Response(io.BytesIO):
    status = int(Path("status").read_text()) if Path("status").exists() else 200

    def read1(self, size):
        if Path("wait-for-partial").exists():
            import time
            if self.tell() == 0:
                return self.read(Path("reply").read_bytes().index(b"event:") + 1)
            if self.tell() < len(self.getvalue()) and self.tell() > self.getvalue().index(b"event:"):
                for _ in range(50):
                    if Path("a-partial-1.png").exists():
                        break
                    time.sleep(0.02)
                else:
                    raise RuntimeError("partial did not arrive during stream")
        return self.read(size)

class Service:
    def __init__(self, host, **kwargs):
        assert host == "api.openai.com"
        assert not {"HTTPS_PROXY", "OPENAI_BASE_URL", "OPENAI_PROJECT_ID"} & os.environ.keys()

    def request(self, method, url, body, headers):
        assert method == "POST"
        assert headers["Authorization"] == "Bearer synthetic-image-key"
        assert headers["Content-Type"] == "application/json"
        assert "synthetic-image-key" not in repr(sys.argv)
        with open("requests", "a") as log:
            print(json.dumps([url, json.loads(body)]), file=log)

    def getresponse(self):
        if Path("replace-staging").exists():
            Path("stage").rename("old-stage")
            Path("stage").symlink_to("elsewhere")
        return Response(Path("reply").read_bytes())

    def close(self):
        pass

http.client.HTTPSConnection = Service
sys.argv = [arg for arg in sys.argv[1:] if arg not in ("-I", "-S")]
runpy.run_path(sys.argv[0], run_name="__main__")
"""

# Tiny synthetic images. JPEG uses one grayscale block and DC/AC zero codes.
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")
JPEG = (bytes.fromhex("ffd8 ffdb 0043 00") + b"\x01" * 64
        + bytes.fromhex("ffc0 000b 08 0001 0001 01 011100 ffc4 0026 0001") + bytes(16)
        + bytes.fromhex("1001") + bytes(16) + bytes.fromhex("ffda 0008 01 0100 00 3f00 3f ffd9"))
WEBP = base64.b64decode("UklGRhoAAABXRUJQVlA4TA0AAAAvAAAAEAcQERGIiP4HAA==")

SETUP = Path(__file__).resolve().parents[1] / "setup.py"


class Images(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.home = self.root / "selected"
        self.env = {"HOME": str(self.root), "CODEX_HOME": str(self.home)}
        (self.root / "prompt").write_text("private artwork brief")

    def cli(self, *args, check=True):
        launcher = [sys.executable]
        if "--authorized-image" in args:
            launcher += ["-c", "import runpy,sys; sys.executable='"
                         + str(self.root / "python") + "'; sys.argv.pop(0); "
                         "sys.path.insert(0,str(__import__('pathlib').Path(sys.argv[0]).parent)); "
                         "runpy.run_path(sys.argv[0], run_name='__main__')"]
        result = subprocess.run([*launcher, SETUP, *args], env=self.env, cwd=self.root,
                                capture_output=True, text=True)
        self.assertNotIn("synthetic-image-key", result.stdout + result.stderr)
        self.assertNotIn("private artwork brief", result.stdout + result.stderr)
        self.assertEqual(result.returncode == 0, check, result.stderr)
        return result.stdout if check else result.stderr

    def test_direct_preview_selects_svg_author_separately_and_makes_no_files(self):
        result = self.cli("--image-preview", "generate", "--model", "gpt-image-2.6-sunburst",
                          "--prompt-file", "prompt", "--output-format", "svg", "--out", "mark.svg",
                          "--complexity", "high", "--quality", "max", "--svg-model", "test-author",
                          "--svg-reasoning-effort", "xhigh")
        preview = json.loads(result)
        self.assertEqual(preview["project_access"], "unchecked")
        self.assertEqual(preview["settings"], {
            "model": "gpt-image-2.6-sunburst", "output_format": "svg", "n": 1,
            "complexity": "high", "quality": "max", "size": "auto",
            "svg": {"model": "test-author", "reasoning": {"effort": "xhigh"}},
        })
        self.assertEqual(list(self.root.iterdir()), [self.root / "prompt"])

    def test_direct_preview_resolves_orientation_and_names_every_output(self):
        for fmt, args, expected in (
            ("webp", ["--orientation", "portrait", "--background", "transparent",
                      "--output-compression", "0", "--quality", "xhigh", "--n", "2"],
             {"size": "1024x1536", "background": "transparent", "output_compression": 0, "quality": "xhigh", "n": 2}),
            ("jpeg", ["--size", "1536x864", "--orientation", "landscape", "--output-compression", "80",
                      "--moderation", "auto", "--background", "opaque"],
             {"size": "1536x864", "moderation": "auto", "background": "opaque", "output_compression": 80}),
            ("png", ["--orientation", "square", "--stream", "--partial-images", "2"],
             {"size": "1024x1024", "stream": True, "partial_images": 2}),
            ("gif", ["--size", "320x240", "--frame-count", "6", "--frame-duration-ms", "120"],
             {"size": "320x240", "frame_count": 6, "frame_duration_ms": 120}),
        ):
            with self.subTest(format=fmt):
                result = self.cli("--image-preview", "generate", "--model", "gpt-image-2.6-flare",
                                  "--prompt", "test", "--out", "a." + fmt, "--output-format", fmt, *args)
                preview = json.loads(result)
                self.assertEqual(preview["settings"],
                                 {"model": "gpt-image-2.6-flare", "output_format": fmt, "n": 1} | expected)
                if fmt == "webp":
                    self.assertEqual(preview["outputs"], ["a-1.webp", "a-2.webp"])
                if fmt == "png":
                    self.assertEqual(preview["partials"], ["a-partial-1.png", "a-partial-2.png"])

    def test_direct_preview_rejects_incompatible_request_before_credentials(self):
        for fmt, options in (
            ("svg", "--n 2"), ("svg", "--stream"), ("svg", "--svg-reasoning-effort low"),
            ("svg", "--output-compression 0"), ("png", "--svg-model test"),
            ("png", "--output-compression 20"), ("webp", "--output-compression 101"),
            ("jpeg", "--background transparent"), ("gif", "--background transparent"),
            ("gif", "--frame-duration-ms 15"), ("gif", "--frame-duration-ms 2001"),
            ("gif", "--stream"), ("gif", "--size 321x320"), ("png", "--frame-count 8"),
            ("png", "--partial-images 2"), ("png", "--stream --n 2"),
            ("png", "--size 1024x1536 --orientation landscape"), ("png", "--size 512x512"),
            ("png", "--size 1023x1024"), ("png", "--size 3856x2160"),
            ("png", "--size 3072x768"), ("png", "--size 3072x3072"),
            ("png", "--out other.jpg"), ("png", "--model gpt-image-1 --quality max"),
            ("png", "--model gpt-image-2 --background transparent"), ("svg", "--model gpt-image-1.5"),
            ("png", "--model gpt-image-2 --complexity medium"),
            ("gif", "--model gpt-image-2"), ("png", "--model dall-e-3"),
        ):
            with self.subTest(format=fmt, options=options):
                self.cli("--image-preview", "generate", "--model", "gpt-image-2.6-flare",
                         "--prompt-file", "prompt", "--output-format", fmt, "--out", "a." + fmt,
                         *options.split(), check=False)

    def enable_api(self, *, key_only=False):
        python = self.root / "python"
        python.write_text(f"#!{sys.executable} -I\n" + PROVIDER)
        python.chmod(0o700)
        self.env.update(HTTPS_PROXY="untrusted", OPENAI_BASE_URL="untrusted",
                        OPENAI_PROJECT_ID="unrelated", OPENAI_API_KEY="wrong-key")
        settings = self.home / ".private/images.env"
        settings.parent.mkdir(mode=0o700, parents=True)
        settings.touch(mode=0o600)
        settings.write_text("OPENAI_API_KEY=synthetic-image-key\n" +
                            ("" if key_only else "IMAGE_BILLING_SCOPE=task\nIMAGE_BUDGET_USD=5.00\n"))
        self.cli("--image-budget", "open", "task", "work")

    def send(self, *args, operation="generate", attempt="a", check=True):
        return self.cli("--authorized-image", "work", "asset-" + attempt, attempt, "0.50", "direct",
                        operation, "--model", "gpt-image-2.6-flare", "--prompt-file", "prompt", *args, check=check)

    def respond(self, *images, **fields):
        data = [{"b64_json": base64.b64encode(image).decode()} for image in images]
        (self.root / "reply").write_text(json.dumps({"data": data, **fields}))

    def test_direct_unlimited_checks_current_authorization_before_reserving(self):
        self.enable_api(key_only=True)
        settings = self.home / ".private/images.env"
        original = settings.read_text()
        self.respond(PNG, usage={"input_tokens": 2, "output_tokens": 3, "total_tokens": 5})
        for value in ("", "OPENAI_API_KEY=\n", original + "IMAGE_SPENDING_AUTHORIZATION=manual\n",
                      original + "IMAGE_BUDGET_USD=2.00\n", original + "IMAGE_BILLING_SCOPE=story\n",
                      original + "IMAGE_INTEGRATIONS=native\n"):
            settings.write_text(value)
            self.send("--out", "a.png", check=False)
        self.assertFalse((self.root / "requests").exists())
        settings.write_text(original)
        self.send("--out", "a.png")
        settings.unlink()
        report = json.loads(self.cli("--image-budget", "show", "work"))
        self.assertEqual(report["remaining_budget_usd"], "unlimited")
        self.assertEqual(report["attempts"]["a"]["evidence"]["usage"]["total_tokens"], 5)
        self.assertEqual(report["reserved_usd"], "0.50")
        self.cli("--image-budget", "settle", "work", "a", "success", "0.20")
        paid = json.loads(self.cli("--image-budget", "show", "work"))
        self.assertEqual(paid["spent_usd"], "0.20")
        self.assertEqual(paid["remaining_budget_usd"], "unlimited")

    def test_direct_generation_preserves_svg_and_records_only_safe_usage_with_reservation(self):
        self.enable_api()
        svg = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><path d="M1 1L4 7"/></svg>'
        usage = {"input_tokens": 6, "output_tokens": 20, "total_tokens": 26,
                 "input_tokens_details": {"image_tokens": 0, "text_tokens": 6}}
        author = {"input_tokens": 30, "output_tokens": 100, "reasoning_tokens": 15,
                  "total_tokens": 130, "model": "gpt-test-author"}
        self.respond(svg, model="gpt-image-2.6-flare-2026-10-10", usage=usage | {"debug": "synthetic-image-key"},
                     svg_usage=author, safety_identifier="synthetic-image-key", output_format="svg")
        self.send("--out", "a.svg", "--output-format", "svg", "--quality", "max")
        path, request = json.loads((self.root / "requests").read_text())
        self.assertEqual(path, "/v1/images/generations")
        self.assertEqual(request, {"model": "gpt-image-2.6-flare", "prompt": "private artwork brief",
                                  "size": "auto", "quality": "max", "output_format": "svg", "n": 1})
        self.assertEqual((self.root / "a.svg").read_bytes(), svg)
        self.assertEqual((self.root / "a.svg").stat().st_mode & 0o777, 0o600)
        budget = json.loads(self.cli("--image-budget", "show", "work"))
        self.assertEqual(budget["reserved_usd"], "0.50")
        row = budget["attempts"]["a"]
        self.assertIsNone(row["actual_usd"])
        self.assertEqual(row["evidence"]["usage"], usage)
        self.assertEqual(row["evidence"]["svg_usage"], author)
        self.assertEqual(row["evidence"]["model"], "gpt-image-2.6-flare-2026-10-10")

    def test_direct_svg_checks_the_selected_author_before_publication(self):
        self.enable_api()
        svg = b'<svg xmlns="http://www.w3.org/2000/svg"><path d="M1 1L4 7"/></svg>'
        for attempt, author, accepted in (
            ("other", {"model": "gpt-other", "total_tokens": 130}, False),
            ("partial", {"model": "gpt-other"}, False),
            ("alias", {"model": "gpt-author-2026-10-10", "total_tokens": 120}, True),
        ):
            with self.subTest(attempt=attempt):
                self.respond(svg, svg_usage=author)
                out = attempt + ".svg"
                self.send("--out", out, "--output-format", "svg", "--svg-model", "gpt-author",
                          attempt=attempt, check=accepted)
                self.assertEqual((self.root / out).exists(), accepted)
                report = json.loads(self.cli("--image-budget", "show", "work"))
                row = report["attempts"][attempt]
                self.assertEqual(row["evidence"]["svg_usage"], author)
                self.assertIsNone(row["actual_usd"])
        self.assertEqual(report["reserved_usd"], "1.50")

    def test_direct_svg_rejects_raster_active_and_external_content_without_publication(self):
        self.enable_api()
        for index, content in enumerate((
            b"wrong format", b"<image href='data:image/png;base64,abc'/>", b"<script>bad()</script>",
            b"<use href='https://invalid.invalid/side.svg#path'/>", b"<rect onclick='bad()'/>",
            b"<g fill='url(https://invalid.invalid/ref)'/>", b"<foreignObject/>",
            b"<style>@import 'https://invalid.invalid';</style>", b"<path style='fill:u\\72l(evil)'/>",
        )):
            with self.subTest(content=content):
                svg = (b'<svg xmlns="http://www.w3.org/2000/svg"><path d="M1 1L4 7"/>' + content + b'</svg>'
                       if index else content)
                self.respond(svg)
                self.send("--out", "a.svg", "--output-format", "svg", attempt=str(index), check=False)
                self.assertFalse((self.root / "a.svg").exists())

    def test_direct_edits_send_only_validated_raster_inputs_and_preserve_sources(self):
        self.enable_api()
        for fmt, data in zip(("png", "jpeg", "webp"), (PNG, JPEG, WEBP)):
            (self.root / ("source." + fmt)).write_bytes(data)
        self.respond(WEBP, WEBP)
        self.send("--image", "source.png", "--image", "source.jpeg", "--image", "source.webp",
                  "--out", "a.webp", "--n", "2", "--output-format", "webp", operation="edit")
        path, request = json.loads((self.root / "requests").read_text())
        self.assertEqual(path, "/v1/images/edits")
        self.assertIs(request["store"], False)
        images = request["images"]
        self.assertEqual(len(images), 3)
        for image, fmt, data in zip(images, ("png", "jpeg", "webp"), (PNG, JPEG, WEBP)):
            self.assertEqual(image, {"image_url": "data:image/" + fmt + ";base64," + base64.b64encode(data).decode()})
            self.assertEqual((self.root / ("source." + fmt)).read_bytes(), data)
        for name in ("a-1.webp", "a-2.webp"):
            self.assertEqual((self.root / name).read_bytes(), WEBP)

    def test_direct_refuses_private_files_invalid_input_and_occupied_paths_before_reserving(self):
        self.enable_api()
        private = self.home / ".private"
        (self.root / "source.png").write_bytes(WEBP)
        (self.root / "previous.png").write_bytes(PNG)
        (self.root / "existing.png").symlink_to("previous.png")
        (self.root / "linked").symlink_to(private / "images.env")
        for index, (operation, flags) in enumerate((
            ("edit", ["--image", "source.png"]), ("generate", ["--prompt-file", "linked"]),
            ("generate", ["--prompt-file", private / "image-budget.jsonl"]),
            ("generate", ["--out", "existing.png"]), ("generate", ["--out", "previous.png"]),
            ("generate", ["--out", private / "export.png"]),
        )):
            with self.subTest(operation=operation, flags=flags):
                self.send("--out", "a.png", *flags, operation=operation, attempt=str(index), check=False)
        self.assertFalse((self.root / "requests").exists())
        self.assertEqual(json.loads(self.cli("--image-budget", "show", "work"))["attempts"], {})
        self.assertEqual((self.root / "previous.png").read_bytes(), PNG)

    def test_direct_raster_checks_whole_response_before_publishing(self):
        self.enable_api()
        self.respond(JPEG)
        self.send("--out", "a.jpg", "--output-format", "jpeg")
        self.assertEqual((self.root / "a.jpg").read_bytes(), JPEG)
        for index, (images, fields, flags) in enumerate((
            ([PNG, JPEG], {}, ["--n", "2"]), ([PNG], {}, ["--n", "2"]), ([PNG, PNG], {}, []),
            ([PNG[:-2]], {}, []), ([PNG], {"size": "1024x1024"}, []), ([PNG], {}, ["--size", "1024x1024"]),
            ([PNG], {"quality": "low"}, ["--quality", "high"]), ([PNG], {"output_format": "jpeg"}, []),
            ([PNG], {"model": "gpt-image-2"}, []),
        )):
            with self.subTest(index=index):
                self.respond(*images, **fields)
                self.send("--out", "b.png", *flags, attempt=str(index), check=False)
                self.assertEqual(list(self.root.glob("b*.png")), [])

    def test_direct_gif_checks_frame_count_and_duration(self):
        self.enable_api()
        # Two one-pixel frames alternating black and white every 120 ms.
        header = bytes.fromhex("474946383961 0100 0100 800000 000000 ffffff")
        control = bytes.fromhex("21f90400 0c00 0000 2c 00000000 01000100 00 0202")
        black = control + bytes.fromhex("440100")
        white = control + bytes.fromhex("4c0100")
        gif = header + black + white + b";"
        flags = ("--output-format", "gif", "--frame-count", "2", "--frame-duration-ms", "120")
        self.respond(gif)
        self.send("--out", "a.gif", *flags)
        self.assertEqual((self.root / "a.gif").read_bytes(), gif)
        for index, invalid in enumerate((header + black + b";", gif[:-1], gif.replace(b"\x0c", b"\x1c"))):
            self.respond(invalid)
            self.send("--out", "b.gif", *flags, attempt=str(index), check=False)
            self.assertFalse((self.root / "b.gif").exists())

    def test_direct_stream_publishes_partial_before_completion_and_retains_failed_attempt(self):
        self.enable_api()
        (self.root / "source.png").write_bytes(PNG)
        (self.root / "wait-for-partial").touch()
        payload = base64.b64encode(PNG).decode()
        part = json.dumps({"type": "image_edit.partial_image", "partial_image_index": 0, "b64_json": payload})
        final = json.dumps({"type": "image_edit.completed", "b64_json": payload, "usage": {"total_tokens": 23}})
        stream = (": connected\r\n\r\ndata: " + part + "\r\n\r\nevent: image_edit.completed\r\ndata: " + final + "\r\n\r\n")
        (self.root / "reply").write_bytes(stream.encode())
        self.send("--out", "a.png", "--image", "source.png", "--stream", "--partial-images", "2", operation="edit")
        self.assertEqual((self.root / "a-partial-1.png").read_bytes(), PNG)
        self.assertFalse((self.root / "a-partial-2.png").exists())
        self.assertEqual((self.root / "a.png").read_bytes(), PNG)
        (self.root / "wait-for-partial").unlink()
        interrupted = "data: " + part.replace("image_edit", "image_generation") + "\n\ndata: [DONE]\n\n"
        (self.root / "reply").write_text(interrupted)
        self.send("--out", "b.png", "--stream", "--partial-images", "1", attempt="b", check=False)
        self.assertFalse((self.root / "b.png").exists())
        report = json.loads(self.cli("--image-budget", "show", "work"))
        self.assertEqual(report["reserved_usd"], "1.00")
        self.assertEqual(report["attempts"]["a"]["evidence"]["usage"]["total_tokens"], 23)

    def test_direct_rejected_request_is_not_redirected_or_retried_and_keeps_reservation(self):
        self.enable_api()
        (self.root / "reply").write_text("private artwork brief synthetic-image-key")
        (self.root / "status").write_text("307")
        self.send("--out", "a.png", check=False)
        self.assertEqual(len((self.root / "requests").read_text().splitlines()), 1)
        report = json.loads(self.cli("--image-budget", "show", "work"))
        self.assertEqual(report["attempts"]["a"]["evidence"]["http_status"], 307)
        self.assertEqual(report["reserved_usd"], "0.50")
        self.assertFalse((self.root / "a.png").exists())

    def test_direct_rejections_report_only_known_error_fields_and_keep_reservations(self):
        self.enable_api()
        unsupported = {"type": "invalid_request_error", "code": "unsupported_value", "param": "output_format"}
        missing = {"code": "missing_required_parameter", "param": "svg.model"}
        access = {"type": "invalid_request_error", "code": "model_not_found", "param": "model"}
        for index, (status, error, expected) in enumerate((
            (400, unsupported, unsupported),
            (400, missing, missing),
            (404, access, access),
            (400, {"param": "svg", "type": ["server_error"], "code": "opaque-id"}, {"param": "svg"}),
            (403, {"type": "opaque-id", "code": {}, "param": "opaque-id"}, {}),
            (429, b"", {}),
            (500, b"private artwork brief", {}),
            (502, b"[" * 2000 + b"]" * 2000, {}),
            (503, b'{"error":{"code":"server_is_overloaded","message":"' + b"x" * 100000 + b'"}}', {}),
        )):
            with self.subTest(index=index):
                (self.root / "status").write_text(str(status))
                if isinstance(error, dict):
                    error = json.dumps({"error": error | {"message": "private artwork brief synthetic-image-key",
                                                          "request_id": "opaque-id"}}).encode()
                (self.root / "reply").write_bytes(error)
                diagnostic = self.send("--out", "a.svg", "--output-format", "svg", attempt=str(index), check=False)
                report = json.loads(self.cli("--image-budget", "show", "work"))
                attempt = report["attempts"][str(index)]
                evidence = {"http_status": status}
                if expected:
                    evidence["error"] = expected
                self.assertEqual(attempt["evidence"], evidence)
                self.assertIsNone(attempt["actual_usd"])
                self.assertIn(f"HTTP {status}", diagnostic)
                for value in expected.values():
                    self.assertIn(value, diagnostic)
                self.assertNotIn("opaque-id", diagnostic)
        self.assertEqual(report["reserved_usd"], "4.50")
        self.assertEqual(len((self.root / "requests").read_text().splitlines()), 9)
        self.assertFalse((self.root / "a.svg").exists())

    def test_direct_cost_hint_and_observations_do_not_settle_pending_attempt(self):
        self.enable_api()
        self.respond(PNG, output_format="png", size="1x1", quality="medium", cost_usd=0.123,
                     usage={"input_tokens_details": {"image_tokens": 0, "text_tokens": 1},
                            "input_tokens": 1, "output_tokens": "synthetic-image-key", "unknown": 42})
        self.send("--out", "a.png")
        report = json.loads(self.cli("--image-budget", "show", "work"))
        attempt = report["attempts"]["a"]
        self.assertEqual(attempt["evidence"], {
            "http_status": 200, "output_format": "png", "size": "1x1", "quality": "medium", "returned_count": 1,
            "reported_cost_usd": "0.123", "model": None,
            "usage": {"input_tokens": 1, "input_tokens_details": {"image_tokens": 0, "text_tokens": 1}}})
        self.assertIsNone(attempt["actual_usd"])
        self.assertEqual(report["reserved_usd"], "0.50")
        self.cli("--image-budget", "settle", "work", "a", "success", "0.13")
        paid = json.loads(self.cli("--image-budget", "show", "work"))
        self.assertEqual(paid["spent_usd"], "0.13")
        self.assertEqual(paid["attempts"]["a"]["evidence"]["reported_cost_usd"], "0.123")

    def test_direct_cost_evidence_retains_exact_usd_without_rounding_or_settlement(self):
        self.enable_api()
        payload = base64.b64encode(PNG).decode()
        for index, (amount, expected, stream) in enumerate((
            ("0.000001", "0.000001", False), ("1e-9", "0.000000001", True),
            ("123456789012.123456789", "123456789012.123456789", False),
            ("1e-10", None, True), ("1e-1000000000", None, False), ("1e1000000000", None, False),
            ("1e-999999999999999999999999", None, False),
        )):
            with self.subTest(amount=amount):
                # Keep the original JSON number on the wire, including its precision.
                if stream:
                    reply = ('data: {"type":"image_generation.completed","b64_json":"' + payload +
                             '","cost_usd":' + amount + '}\n\n')
                    args = ["--stream"]
                else:
                    reply = '{"data":[{"b64_json":"' + payload + '"}],"cost_usd":' + amount + '}'
                    args = []
                (self.root / "reply").write_text(reply)
                self.send("--out", f"{index}.png", *args, attempt=str(index))
                report = json.loads(self.cli("--image-budget", "show", "work"))
                attempt = report["attempts"][str(index)]
                self.assertEqual(attempt["evidence"].get("reported_cost_usd"), expected)
                self.assertIsNone(attempt["actual_usd"])
        self.assertEqual(report["reserved_usd"], "3.50")

    def test_direct_svg_preserves_local_styles_and_gradient_references(self):
        self.enable_api()
        svg = b"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">
<style>.mark { fill: url(#palette); stroke: #234; }</style>
<defs><linearGradient id="palette"><stop offset="0" stop-color="#fff"/></linearGradient></defs>
<path class="mark" d="M1 1L4 7"/></svg>"""
        self.respond(svg)
        self.send("--out", "a.svg", "--output-format", "svg")
        self.assertEqual((self.root / "a.svg").read_bytes(), svg)

    def test_direct_never_publishes_reflected_key_or_hands_it_back_as_input(self):
        self.enable_api()
        svg = b'<svg xmlns="http://www.w3.org/2000/svg"><text>synthetic-image-key</text></svg>'
        self.respond(svg)
        self.send("--out", "a.svg", "--output-format", "svg", check=False)
        self.assertFalse((self.root / "a.svg").exists())
        (self.root / "prompt").write_text("wrong pasted synthetic-image-key")
        self.send("--out", "b.svg", "--output-format", "svg", attempt="b", check=False)
        self.assertEqual(len((self.root / "requests").read_text().splitlines()), 1)
        self.assertEqual(json.loads(self.cli("--image-budget", "show", "work"))["reserved_usd"], "0.50")

    def test_direct_and_helper_share_one_allowance_across_preview_and_rejection(self):
        self.enable_api()
        self.send("--help", check=False)
        self.send("--dry-run", check=False)
        self.assertFalse(json.loads(self.cli("--image-budget", "show", "work"))["attempts"])
        self.respond(PNG)
        self.send("--out", "a.png")
        helper = self.home / "skills/.system/imagegen/scripts/image_gen.py"
        helper.parent.mkdir(parents=True)
        helper.write_text('from pathlib import Path\nPath("started").touch()')
        self.cli("--authorized-image", "work", "other", "b", "5.00", "generate", check=False)
        self.assertFalse((self.root / "started").exists())
        self.cli("--authorized-image", "work", "other", "b", "4.50", "generate")
        self.assertTrue((self.root / "started").exists())
        self.send("--out", "c.png", attempt="c", check=False)
        self.assertEqual(len((self.root / "requests").read_text().splitlines()), 1)
        self.assertEqual(json.loads(self.cli("--image-budget", "show", "work"))["reserved_usd"], "5.00")

    def test_direct_refuses_changed_staging_directory_during_request(self):
        self.enable_api()
        (self.root / "stage").mkdir()
        (self.root / "elsewhere").mkdir()
        (self.root / "replace-staging").touch()
        self.respond(PNG)
        self.send("--out", "stage/a.png", check=False)
        self.assertFalse((self.root / "elsewhere/a.png").exists())
        self.assertFalse((self.root / "old-stage/a.png").exists())
        self.assertEqual(json.loads(self.cli("--image-budget", "show", "work"))["reserved_usd"], "0.50")
