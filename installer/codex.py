"""Edit owned user-level settings through Codex and verify Matt's checkout."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile

from .migration import git
from .pins import CHROME_DEVTOOLS_VERSION, MATT_CACHE, MATT_REPOSITORY, MATT_REVISION, MATT_VERSION
from .rtk import legacy_alias
from .prerequisites import codex_executable

MARKET = f"https://github.com/{MATT_REPOSITORY}.git"
MATT_PLUGIN = "mattpocock-skills@mattpocock"
MATT_SKILLS = {f"mattpocock-skills:{name}": Path("skills/engineering") / name / "SKILL.md"
               for name in ("tdd", "code-review", "implement", "implement-spec")}
CHROME_ISOLATED_FLAGS = ["--headless", "--isolated", "--no-usage-statistics"]
CHROME_DEFAULT_FLAGS = [*CHROME_ISOLATED_FLAGS, "--no-performance-crux"]
CHROME_LEGACY_ARGS = ["-y", "chrome-devtools-mcp@1.10.1", *CHROME_ISOLATED_FLAGS]
CHROME_PREVIOUS_ARGS = ["-y", "chrome-devtools-mcp@1.16.0", *CHROME_DEFAULT_FLAGS]
PORTABLE_DEFAULTS = {
    "agents.max_concurrent_threads_per_session": 6,
}
FRESH_PERMISSIONS = {"sandbox_mode": "workspace-write", "approval_policy": "on-request"}
TRUSTED_PERMISSIONS = {"sandbox_mode": "danger-full-access", "approval_policy": "never"}


async def app_request(cli, cwd, method, params):
    """Call the standalone client's native config and discovery interfaces."""
    process = await asyncio.create_subprocess_exec(
        cli, "app-server", cwd=cwd, stdin=asyncio.subprocess.PIPE,
        # A local client's JSON line can contain the entire layered configuration.
        stdout=asyncio.subprocess.PIPE, stderr=subprocess.DEVNULL, limit=sys.maxsize)
    async def request(number, method, params):
        message = {"id": number, "method": method, "params": params}
        process.stdin.write(json.dumps(message).encode() + b"\n")
        await process.stdin.drain()
        while line := await process.stdout.readline():
            reply = json.loads(line)
            if reply.get("id") == number:
                if "error" in reply:
                    raise ValueError(f"{method} failed: {reply['error'].get('message')}")
                return reply["result"]
        raise ValueError(f"Codex exited before answering {method}")

    try:
        await asyncio.wait_for(request(1, "initialize", {"clientInfo": {"name": "codex-setup", "version": "1"}}), 30)
        return await asyncio.wait_for(request(2, method, params), 30)
    finally:
        if process.returncode is None:
            process.terminate()
        await process.wait()


def tool_bin(home, server):
    uv = shutil.which("uv")
    recorded = server.get("env", {}).get("UV_TOOL_BIN_DIR")
    if os.environ.get("UV_TOOL_BIN_DIR"):
        bin_dir = Path(os.environ["UV_TOOL_BIN_DIR"]).resolve()
    elif recorded and server.get("command") == str(Path(recorded) / "graphify-mcp"):
        bin_dir = Path(recorded)
    elif uv and not legacy_alias(Path(uv), home, "uv"):
        bin_dir = Path(subprocess.check_output([uv, "tool", "dir", "--bin"], text=True).strip())
    else:
        bin_dir = Path.home() / ".local/bin"
    return bin_dir


def settings(home, config, integrations):
    servers = config.get("mcp_servers", {})
    changes = {}
    workflow = servers.get("workflow", {})
    if workflow.get("command") == str(home / "bin/codex-workflow-mcp"):
        changes["mcp_servers.workflow"] = None

    existing = servers.get("context7")
    if existing is None and "context7" in integrations:
        changes["mcp_servers.context7"] = {"url": "https://mcp.context7.com/mcp"}
    elif existing is not None and existing.get("url") == "https://mcp.context7.com/mcp":
        helper = existing.get("http_headers_helper", "")
        if shlex.split(helper) == [str(home / "bin/codex-context7-key"), "--mcp-headers"]:
            saved = Path.home() / ".local/state/codex/context7/api-key"
            try:
                saved.lstat()
            except FileNotFoundError:
                pass
            else:
                raise ValueError(f"Context7 uses a private saved key at {saved}. Configure bearer_token_env_var "
                                 "for both clients in mcp_servers.context7, remove http_headers_helper, and retry")
            headers = existing.get("env_http_headers", {}) | existing.get("http_headers", {})
            if "x-context7-api-key" not in {name.lower() for name in headers}:
                changes["mcp_servers.context7.env_http_headers.X-Context7-API-Key"] = "CONTEXT7_API_KEY"
            changes["mcp_servers.context7.http_headers_helper"] = None

    if "chrome-devtools" in integrations:
        existing = servers.get("chrome_devtools")
        args = ["-y", f"chrome-devtools-mcp@{CHROME_DEVTOOLS_VERSION}", *CHROME_DEFAULT_FLAGS]
        env = {"CHROME_DEVTOOLS_MCP_NO_CONFIG_DISCOVERY": "1"}
        key = "mcp_servers.chrome_devtools"
        if existing is None:
            changes[key] = {"command": "npx", "args": args, "env": env}
        elif existing.get("command") == "npx" and not {"env_vars", "cwd"}.intersection(existing):
            if existing.get("args") == CHROME_LEGACY_ARGS and "env" not in existing:
                changes[f"{key}.args"] = args
                changes[f"{key}.env"] = env
            elif existing.get("args") == CHROME_PREVIOUS_ARGS and existing.get("env") == env:
                changes[f"{key}.args"] = args

    existing = servers.get("graphify")
    if existing is None and "graphify" not in integrations:
        return changes, None
    reserved = home / "graphify-project-path-required.json"
    args = ["--graph", str(reserved), "--transport", "stdio"]
    defaults = {"GRAPHIFY_OUT": "graphify-out", "GRAPHIFY_QUERY_LOG_DISABLE": "1"}
    env = (existing or {}).get("env", {})
    command = Path((existing or {}).get("command", ""))
    # Native registrations created before setup recorded uv's bin directory.
    former = command.is_absolute() and command.name == "graphify-mcp" and env == defaults
    recorded = env.get("UV_TOOL_BIN_DIR")
    legacy = command == home / "bin/graphify-mcp"
    if existing is not None and not legacy:
        native = recorded and command == Path(recorded) / "graphify-mcp"
        if existing.get("args") != args or not (former or native):
            return changes, None

    bin_dir = tool_bin(home, existing or {})
    if reserved.exists() or reserved.is_symlink():
        raise ValueError(f"Move the default graph at {reserved}; Graphify requires explicit worktree scope")
    graph = {"command": str(bin_dir / "graphify-mcp"),
             "args": args,
             "env": defaults | {"UV_TOOL_BIN_DIR": str(bin_dir)}}
    if existing is None:
        changes["mcp_servers.graphify"] = graph
    elif legacy:
        for key in ("command", "args"):
            changes[f"mcp_servers.graphify.{key}"] = graph[key]
        if "env" in existing:
            for key, value in graph["env"].items():
                changes[f"mcp_servers.graphify.env.{key}"] = value
        else:
            changes["mcp_servers.graphify.env"] = graph["env"]
    else:
        if existing["command"] != graph["command"]:
            changes["mcp_servers.graphify.command"] = graph["command"]
        if recorded != str(bin_dir):
            changes["mcp_servers.graphify.env.UV_TOOL_BIN_DIR"] = str(bin_dir)

    return changes, bin_dir


def setting_changes(home, config, fresh, trusted_machine, integrations):
    changes, bin_dir = settings(home, config, integrations)
    differences = []
    permissions = TRUSTED_PERMISSIONS if trusted_machine else FRESH_PERMISSIONS
    for key, default in (PORTABLE_DEFAULTS | permissions).items():
        section, _, name = key.rpartition(".")
        local = config.get(section, {}) if section else config
        if name == "max_concurrent_threads_per_session" and name not in local and "max_threads" in local:
            # Codex accepts the older spelling alone and rejects both spellings together.
            key, name = "agents.max_threads", "max_threads"
        if name not in local and (fresh or key in PORTABLE_DEFAULTS):
            changes[key] = default
        elif local.get(name) != default:
            value = repr(local[name]) if name in local else "absent"
            differences.append(f"Kept {key} = {value} (portable default {default!r}).")
    if config.get("plugins", {}).get(MATT_PLUGIN, {}).get("enabled") is False:
        raise ValueError(f"Matt plugin is disabled in {home / 'config.toml'}. Enable it before retrying setup")
    reviewed = home / MATT_CACHE / MATT_VERSION
    disabled = {s.get("path") for s in config.get("skills", {}).get("config", []) if s.get("enabled") is False}
    for name, relative in MATT_SKILLS.items():
        if str(reviewed / relative) in disabled:
            raise ValueError(f"{name} is disabled. Enable it before retrying setup")
    market = config.get("marketplaces", {}).get("mattpocock")
    if market is not None:
        if market.get("source") not in {MARKET, MARKET.removesuffix(".git"), "git@github.com:mattpocock/skills.git"}:
            raise ValueError("Resolve the existing mattpocock marketplace's different source")
        if market.get("ref") != MATT_REVISION:
            changes["marketplaces.mattpocock.ref"] = MATT_REVISION
    return changes, differences, bin_dir, market


def read_layer(home, cli):
    file = home / "config.toml"
    if file.is_symlink():
        raise ValueError(f"Reconcile symlink before updating {file}")
    with tempfile.TemporaryDirectory() as cwd:
        snapshot = asyncio.run(app_request(cli, cwd, "config/read", {"includeLayers": True}))
    user_layer = next((layer for layer in snapshot["layers"] if layer["name"].get("file") == str(file)
                       and layer["name"]["type"] == "user" and layer["name"].get("profile") is None), None)
    if user_layer is None:
        raise ValueError(f"Codex could not read the user configuration at {file}")
    return user_layer


def write_settings(home, cli, layer, changes):
    edits = [{"keyPath": k, "value": v, "mergeStrategy": "replace"} for k, v in changes.items()]
    with tempfile.TemporaryDirectory() as cwd:
        asyncio.run(app_request(cli, cwd, "config/batchWrite", {
            "edits": edits, "filePath": str(home / "config.toml"), "expectedVersion": layer["version"]}))


def launcher_changes(home, bin_dir):
    cli = Path(os.environ.get("CODEX_SETUP_CLI") or shutil.which("codex") or "codex")
    changes = {}
    if legacy_alias(cli, home, "codex"):
        changes[cli] = home / "packages/standalone/current/bin/codex"
    if bin_dir is not None:
        for name in ("graphify", "graphify-mcp"):
            if legacy_alias(bin_dir / name, home, name):
                changes[bin_dir / name] = None
    return changes


def configure(home, fresh, trusted_machine, integrations, update, launchers):
    cli = codex_executable(home).resolve(strict=True)
    user_layer = read_layer(home, cli)
    if fresh and (user_layer["config"] or os.path.lexists(home / "config.toml")):
        raise ValueError(f"{home} is no longer a fresh Codex Home. Review the settings and retry.")
    changes, differences, bin_dir, market = setting_changes(home, user_layer["config"], fresh,
                                                            trusted_machine, integrations)
    if launcher_changes(home, bin_dir) != launchers:
        raise ValueError("Launchers changed during setup. Review the paths and retry.")
    for entry, replacement in launchers.items():
        update.launcher(entry, entry.name)
        if replacement is None:
            entry.unlink()
        else:
            with tempfile.TemporaryDirectory(dir=entry.parent) as stage:
                alias = Path(stage) / "codex"
                alias.symlink_to(replacement)
                alias.replace(entry)

    if changes:
        update.settings(user_layer["config"], changes)
        write_settings(home, cli, user_layer, changes)
    print("Applied portable defaults to a fresh Codex Home." if fresh else
          "Checked portable settings in an existing Codex Home and preserved its permissions.")
    for difference in differences:
        print(difference)
    ensure_matt(cli, update.begin, MATT_REVISION, add=market is None)


def matches_matt_tree(root, directory, ref, *, installed=False):
    # Git diff applies local filters and line-ending conversions, even with a fresh index.
    tree = git(root, "--no-replace-objects", "ls-tree", "-rlz", ref, check=False)
    if tree.returncode or not tree.stdout:
        return False
    expected = {}
    for entry in tree.stdout.rstrip(b"\0").split(b"\0"):
        details, name = entry.split(b"\t", 1)
        mode, _, oid, size = details.split()
        path = directory / os.fsdecode(name)
        # Codex omitted the top-level symlink from earlier Matt releases.
        if installed and name == b"AGENTS.md" and mode == b"120000" and not os.path.lexists(path):
            continue
        expected[path] = mode, oid, size

    pending = list(directory.iterdir())
    while pending:
        path = pending.pop()
        info = path.lstat()
        if stat.S_ISDIR(info.st_mode):
            if path != directory / ".git":
                pending.extend(path.iterdir())
            continue
        if path == directory / ".codex-marketplace-install.json" and stat.S_ISREG(info.st_mode):
            continue
        if path not in expected:
            return False
        mode, oid, size = expected.pop(path)
        if size != str(info.st_size).encode():
            return False
        if mode == b"120000" and stat.S_ISLNK(info.st_mode):
            data = os.readlink(os.fsencode(path))
        elif stat.S_ISREG(info.st_mode) and mode == (b"100755" if info.st_mode & stat.S_IXUSR else b"100644"):
            data = path.read_bytes()
        else:
            return False
        if hashlib.sha1(b"blob " + size + b"\0" + data).hexdigest().encode() != oid:
            return False
    return not expected


def ensure_matt(cli, begin, revision, *, add=False, verify_only=()):
    with tempfile.TemporaryDirectory() as cwd:
        def native(*args):
            return subprocess.check_output([cli, *args], cwd=cwd, text=True, timeout=180)
        if add:
            begin()
            native("plugin", "marketplace", "add", MARKET, "--ref", revision)
        def marketplace_root():
            markets = json.loads(native("plugin", "marketplace", "list", "--json"))["marketplaces"]
            return Path(next(m["root"] for m in markets if m["name"] == "mattpocock"))
        root = marketplace_root()
        def at_revision(allowed):
            result = git(root, "rev-parse", "HEAD", check=False)
            if result.returncode:
                return False
            head = result.stdout.decode().strip()
            if (git(root, "diff", "--cached", "--no-ext-diff", "--no-textconv", "--quiet", head,
                    check=False).returncode or not matches_matt_tree(root, root, head)):
                raise ValueError("Reconcile local changes to the Matt marketplace before continuing")
            return head in allowed
        if not verify_only and not at_revision((revision,)):
            begin()
            native("plugin", "marketplace", "upgrade", "mattpocock")
            if not at_revision((revision,)):
                raise ValueError("Matt marketplace checkout does not match the reviewed revision")
        def installed_at_revision(allowed):
            skills = asyncio.run(app_request(cli, cwd, "skills/list", {"cwds": [cwd]}))
            matt = {s["name"]: s for group in skills["data"] for s in group["skills"]
                    if s.get("pluginId") == MATT_PLUGIN}
            roots = set()
            for name, relative in MATT_SKILLS.items():
                skill = matt.get(name)
                if skill and skill.get("enabled") is False:
                    raise ValueError(f"{name} is disabled. Enable it before retrying setup")
                if not skill or not skill.get("enabled"):
                    return False
                path = Path(skill["path"])
                if path.parts[-len(relative.parts):] != relative.parts:
                    return False
                roots.add(path.parents[len(relative.parts) - 1])
            if len(roots) != 1:
                return False
            installed = roots.pop()
            # A stopped upgrade can leave the cache and marketplace at different pins.
            return any(matches_matt_tree(root, installed, ref, installed=True) for ref in allowed)

        def enabled():
            listing = json.loads(native("plugin", "list", "--marketplace", "mattpocock", "--json"))
            return any(p.get("pluginId") == MATT_PLUGIN and p.get("version") == MATT_VERSION
                       and p.get("enabled") for p in listing["installed"])
        if verify_only:
            if not at_revision(verify_only) or not enabled() or not installed_at_revision(verify_only):
                raise ValueError("Reconcile later changes to the Matt plugin or marketplace before rollback")
            return
        if not enabled() or not installed_at_revision((revision,)):
            begin()
            native("plugin", "add", MATT_PLUGIN)
            if not enabled() or not installed_at_revision((revision,)):
                raise ValueError("Check Matt plugin discovery, enabled skills and installed files against the reviewed revision")
