"""Read-only comparison with public release metadata, on request."""
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import tomllib
import urllib.request

from . import pins, rtk
from .prerequisites import codex_executable

VERSION = r"[0-9]+\.[0-9]+\.[0-9]+(?:[-+][0-9A-Za-z.+-]+)?"
REVISION = r"[0-9a-f]{40}"


def verified_label(value, pattern):
    return value if isinstance(value, str) and re.fullmatch(pattern, value) else None


def public_json(url):
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        # A malformed response or a rate limit is not evidence that the pin is current.
        with urllib.request.urlopen(request, timeout=5) as response:
            return json.loads(response.read(1024 * 1024))
    except (HTTPException, OSError, ValueError):
        return {}


def github(resource):
    return public_json(f"https://api.github.com/repos/{resource}")


def latest(repo, prefix="v"):
    release = github(f"{repo}/releases/latest")
    tag = release.get("tag_name") if isinstance(release, dict) else None
    if isinstance(tag, str) and tag.startswith(prefix):
        return verified_label(tag.removeprefix(prefix), VERSION)
    return None


def local_output(command, *args, extra_env=None):
    if command is None:
        return None
    path = Path(command).absolute()
    with tempfile.TemporaryDirectory(prefix="codex-setup-version-") as scratch:
        # Keep version commands away from the selected home and inherited credentials.
        env = {"HOME": scratch, "CODEX_HOME": scratch, "PATH": os.environ.get("PATH", os.defpath),
               "GH_NO_UPDATE_NOTIFIER": "1", "GH_NO_EXTENSION_UPDATE_NOTIFIER": "1"} | (extra_env or {})
        try:
            return subprocess.check_output([path, *args], cwd=scratch, env=env, stderr=subprocess.DEVNULL,
                                           stdin=subprocess.DEVNULL, text=True, errors="replace", timeout=5)
        except (OSError, subprocess.SubprocessError):
            return None


def local_version(command, prefix):
    match = re.match(rf"{re.escape(prefix)} ({VERSION})(?:\s|$)", local_output(command, "--version") or "")
    return match[1] if match else None


def installed_graphify():
    data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    tools = Path(os.environ.get("UV_TOOL_DIR") or data / "uv/tools").resolve()
    listing = local_output(shutil.which("uv"), "--offline", "--no-config", "tool", "list",
                           extra_env={"UV_TOOL_DIR": str(tools)})
    version = re.search(rf"^graphifyy v({VERSION})$", listing or "", re.MULTILINE)
    return version[1] if version else None


def registered_chrome(home):
    try:
        config = tomllib.loads((home / "config.toml").read_text())
        server = config.get("mcp_servers", {}).get("chrome_devtools", {})
        args = server.get("args", [])
        command = server.get("command", "")
        npx = command == "npx" or (os.path.isabs(command) and os.path.basename(command) == "npx")
        if npx and len(args) >= 2 and args[0] == "-y":
            package, _, version = args[1].partition("@")
            if package == "chrome-devtools-mcp":
                return verified_label(version, VERSION)
    except (OSError, ValueError, AttributeError, KeyError, TypeError):
        pass
    return None


def installed_matt(home):
    cache = home / pins.MATT_CACHE
    try:
        candidates = []
        for manifest in cache.glob("*/.claude-plugin/plugin.json"):
            directory = manifest.parents[1]
            receipt = directory / ".codex-marketplace-install.json"
            if manifest.resolve() != manifest:
                continue
            package = json.loads(manifest.read_bytes())
            version = verified_label(package["version"], VERSION)
            if package.get("name") != "mattpocock-skills" or version != directory.name:
                continue
            revision = None
            if receipt.resolve() == receipt and receipt.is_file():
                try:
                    installed = json.loads(receipt.read_bytes())
                    revision = verified_label(installed["revision"], REVISION)
                except (OSError, ValueError, KeyError, TypeError):
                    pass
            identity = f"recorded revision {revision}" if revision else "revision unknown"
            candidates.append(f"{version} ({identity})")
        if len(candidates) == 1:
            return candidates[0]
    except (OSError, ValueError, KeyError, TypeError, RuntimeError):
        pass
    return None


def row(name, installed, reviewed, upstream):
    print(f"{name}: installed {installed or 'unknown'}; reviewed {reviewed}; upstream {upstream or 'unknown'}")


def report(home):
    row("Codex CLI", local_version(codex_executable(home), "codex-cli"), pins.CODEX_VERSION,
        latest("openai/codex", "rust-v"))
    gh = local_version(shutil.which("gh"), "gh version")
    row("GitHub CLI", gh, pins.GH_VERSION, latest("cli/cli"))
    floor = pins.GH_SECURITY_FIX_VERSION
    if gh:
        def core(version):
            return tuple(map(int, re.match(r"[0-9]+\.[0-9]+\.[0-9]+", version)[0].split(".")))
        if core(gh) < core(floor) or (core(gh) == core(floor) and gh.startswith(f"{floor}-")):
            print(f"  GitHub CLI security fixes require {floor} or later. Update through your GitHub CLI installation channel.")
    row("RTK", rtk.installed_version(), pins.RTK_VERSION, latest(pins.RTK_REPOSITORY))
    row("Matt", installed_matt(home), f"{pins.MATT_VERSION} ({pins.MATT_REVISION})", latest(pins.MATT_REPOSITORY))
    branch = github(f"{pins.MATT_REPOSITORY}/commits?per_page=1")
    head = verified_label(branch[0].get("sha"), REVISION) if (
        isinstance(branch, list) and branch and isinstance(branch[0], dict)) else None
    print(f"  Matt upstream default branch revision: {head or 'unknown'}")
    graphify = installed_graphify()
    payload = public_json("https://pypi.org/pypi/graphifyy/json")
    info = payload.get("info") if isinstance(payload, dict) else None
    upstream = verified_label(info.get("version"), VERSION) if isinstance(info, dict) else None
    try:
        reviewed = verified_label(pins.GRAPHIFY_VERSION_FILE.read_text(encoding="utf-8").strip(), VERSION)
    except (OSError, UnicodeError):
        reviewed = None
    row("Graphify", graphify, reviewed or "unknown", upstream)
    patch = re.match(r"0\.9\.([0-9]+)", graphify or "")
    if patch and 50 <= int(patch[1]) < 115:
        print("  Graphify advisory GHSA-g6c9-j4vm-mwq4 was fixed in 0.9.115. See the reviewed upgrade procedure.")
    row("Chrome DevTools MCP", None, pins.CHROME_DEVTOOLS_VERSION,
        latest("ChromeDevTools/chrome-devtools-mcp", "chrome-devtools-mcp-v"))
    print(f"  Chrome DevTools MCP registered npx version: {registered_chrome(home) or 'unknown'}")
