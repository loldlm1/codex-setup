"""Install a checksummed OSS release and merge its native Codex hook."""
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import shlex
import shutil
import stat
import subprocess
import tarfile
import tempfile
import urllib.request

from .pins import RTK_ASSETS, RTK_PREVIOUS_VERSIONS, RTK_REPOSITORY, RTK_VERSION


def binary_version(contents):
    asset = RTK_ASSETS.get((platform.system(), platform.machine()))
    if asset:
        _, _, versions = asset
        digest = hashlib.sha256(contents).hexdigest()
        return versions.get(digest)
    return None


def default_binary():
    return Path.home().absolute() / ".local/bin/rtk"


def binary_path():
    return Path(shutil.which("rtk") or default_binary()).absolute()


def installed_version():
    binary = binary_path()
    try:
        if not binary.is_symlink() and binary.is_file():
            return binary_version(binary.read_bytes())
    except OSError:
        pass
    return None


def legacy_alias_contents(home, name):
    return f'#!/bin/sh\nexec {shlex.quote(str(home / "bin" / name))} "$@"\n'.encode()


def legacy_alias(path, home, name):
    """Match the exact outer launcher emitted by the former installer."""
    expected = legacy_alias_contents(home, name)
    return path.is_file() and not path.is_symlink() and path.stat().st_size == len(expected) and path.read_bytes() == expected


def binary_plan(home):
    """Identify a safe RTK action from the platform and existing executable bytes."""
    if (platform.system(), platform.machine()) not in RTK_ASSETS:
        raise ValueError(f"No reviewed RTK archive for {platform.system()} {platform.machine()}")
    binary = binary_path()
    if binary.is_symlink() or (binary.exists() and not binary.is_file()):
        raise ValueError(f"Reconcile non-regular RTK executable at {binary}")
    if not binary.exists():
        return binary, None, None
    if not os.access(binary, os.X_OK):
        raise ValueError(f"Reconcile non-executable RTK at {binary}")
    before = binary.read_bytes()
    version = binary_version(before)
    if version == RTK_VERSION:
        return binary, before, version
    if binary == default_binary():
        if version in RTK_PREVIOUS_VERSIONS:
            return binary, before, version
        if before == legacy_alias_contents(home, "rtk"):
            return binary, before, "legacy"
    raise ValueError(f"Different RTK executable at {binary}: reconcile it with the reviewed release")


def backup_path(home, version):
    return (home / ".codex-setup/legacy-launchers/rtk" if version == "legacy" else
            home / ".codex-setup/previous-rtk" / f"v{version}" / "rtk")


def check_binary(home, snapshot):
    if binary_plan(home) != snapshot:
        raise ValueError("RTK changed during setup. Review and retry.")


def install_binary(home, update, snapshot):
    binary, before, version = snapshot
    check_binary(home, snapshot)
    if version == RTK_VERSION:
        return binary
    target, checksum, _ = RTK_ASSETS[platform.system(), platform.machine()]
    name = f"rtk-oss-{target}.tar.gz"
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "codex-setup" / f"v{RTK_VERSION}" / name
    if cache.is_symlink() or cache.parent.resolve() != cache.parent or (cache.exists() and not cache.is_file()):
        raise ValueError(f"Reconcile non-regular RTK archive at {cache}")
    archive = cache.read_bytes() if cache.is_file() else None
    if archive is None:
        url = f"https://github.com/{RTK_REPOSITORY}/releases/download/v{RTK_VERSION}/{name}"
        with urllib.request.urlopen(url, timeout=90) as response:
            archive = response.read()
    if hashlib.sha256(archive).hexdigest() != checksum:
        raise ValueError(f"RTK checksum mismatch: inspect {cache} or the release download")
    update.write(cache, archive)
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as package:
        members = [member for member in package if member.isfile() and Path(member.name).name == "rtk"]
        if len(members) != 1:
            raise ValueError(f"Unexpected RTK release contents: {name}")
        contents = package.extractfile(members[0]).read()

    if binary_version(contents) != RTK_VERSION:
        raise ValueError(f"RTK executable checksum mismatch: inspect {name}")
    if version:
        update.verified_binary_recovery()
    check_binary(home, snapshot)
    update.write(binary, contents, 0o755, expected=before)
    return binary


def read_hooks(path):
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return None, {}
    if not stat.S_ISREG(mode):
        raise ValueError(f"Reconcile non-regular hook file {path} before updating")
    snapshot = path.read_bytes()
    try:
        original = json.loads(snapshot)
        groups = original.get("hooks", {}).get("PreToolUse", [])
        if not isinstance(groups, list) or not all(
            isinstance(group, dict) and (group.get("matcher") != "Bash" or
                isinstance(group.get("hooks"), list) and all(
                    isinstance(handler, dict) for handler in group["hooks"]))
            for group in groups
        ):
            raise ValueError
    except (ValueError, AttributeError):
        raise ValueError(f"Reconcile the hook configuration in {path} before updating") from None
    return snapshot, original


def plan_hooks(home, binary):
    path = home / "hooks.json"
    spellings = {"rtk", str(binary)}
    retired = home / "bin/rtk"
    if not os.path.lexists(retired):
        spellings.add(str(retired))
    snapshot, original = read_hooks(path)
    groups = original.setdefault("hooks", {}).setdefault("PreToolUse", [])
    installed = False
    undo = []
    for number, group in enumerate(groups):
        if group.get("matcher") != "Bash":
            continue
        kept = []
        for index, handler in enumerate(group["hooks"]):
            try:
                argv = shlex.split(handler.get("command", ""))
            except ValueError:
                argv = []
            if handler.get("type") == "command" and len(argv) == 3 and argv[0] in spellings and argv[1:] == ["hook", "codex"]:
                if installed and handler.keys() != {"type", "command"}:
                    raise ValueError(f"Reconcile duplicate custom RTK handlers in {path} before setup")
                undo.append([number, index, handler["command"]])
                if not installed:
                    kept.append(handler | {"command": shlex.quote(str(binary)) + " hook codex"})
                installed = True
            else:
                kept.append(handler)
        group["hooks"] = kept
    return snapshot, original, undo


def configure(home, update, binary_snapshot):
    binary = install_binary(home, update, binary_snapshot)
    path = home / "hooks.json"
    # Generate the canonical group in isolation. Native trust and unrelated handlers stay in place.
    with tempfile.TemporaryDirectory() as temp:
        stage = Path(temp)
        env = {"HOME": temp, "CODEX_HOME": str(stage / "codex"),
               "PATH": os.environ.get("PATH", os.defpath),
               "RTK_DB_PATH": str(stage / "rtk.db"), "RTK_TELEMETRY_DISABLED": "1"}
        subprocess.run([binary, "init", "--global", "--codex", "--no-trust-filters"],
                       cwd=stage, env=env, stdin=subprocess.DEVNULL, capture_output=True, check=True)
        generated = json.loads((stage / "codex/hooks.json").read_text())["hooks"]["PreToolUse"][0]

    native = generated["hooks"][0]
    if native["command"] != "rtk hook codex" or generated["matcher"] != "Bash":
        raise ValueError("Unexpected native RTK hook")
    snapshot, original, undo = plan_hooks(home, binary)
    if not undo:
        native["command"] = shlex.quote(str(binary)) + " hook codex"
        original["hooks"]["PreToolUse"].append(generated)
    if snapshot is None or json.loads(snapshot) != original:
        contents = (json.dumps(original, indent=2) + "\n").encode()
        update.hooks(snapshot, contents, undo)
        update.write(path, contents, expected=snapshot)
    print(f"RTK {RTK_VERSION}: {binary}. Include {binary.parent} on the CLI and Desktop shell PATH. Review /hooks.")
