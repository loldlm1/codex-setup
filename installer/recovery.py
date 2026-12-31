"""Private, per-update undo records. Only changes made by setup belong here."""
import copy
import difflib
import hashlib
import json
import os
import re
import shlex
import shutil
import tomllib
from pathlib import Path

from . import codex, rtk
from .migration import directory_id, migration_record
from .prerequisites import codex_executable

PENDING_UNINSTALL = "pending-uninstall"


def check_storage(state):
    backups = (rtk.backup_path(state.parent, version).parent for version in rtk.RTK_PREVIOUS_VERSIONS)
    for path in (state / "recovery", state / "legacy-launchers", state / "displaced-guidance", *backups):
        if os.path.lexists(path) and (path.resolve() != path or not path.is_dir()
                                      or path.stat().st_mode & 0o077 or path.stat().st_uid != os.getuid()):
            raise ValueError(f"Reconcile unsafe recovery directory {path}. Use a private directory (0700).")


def check_copy(path):
    if os.path.lexists(path):
        info = path.lstat()
        if path.resolve() != path or info.st_mode & 0o077 or info.st_uid != os.getuid() or info.st_nlink != 1:
            raise ValueError(f"Reconcile unsafe recovery copy {path}. Use a private file (0600).")


def digest(contents):
    return hashlib.sha256(contents).hexdigest() if contents is not None else None


def hook_digest(contents):
    return digest(json.dumps(json.loads(contents), sort_keys=True).encode()) if contents else None


def guidance_path(name):
    path = Path(name)
    return ".." not in path.parts and (path == Path("AGENTS.md") or
                                       (len(path.parts) > 1 and path.parts[0] == "workflow"))


def previous_contents(path, current, entry):
    before, expected, edits = entry
    if digest(current) == before:
        return current
    if digest(current) != expected:
        raise ValueError(f"Reconcile later changes to {path} before rollback")
    lines = (current or b"").decode().splitlines(keepends=True)
    for start, end, old in reversed(edits):
        lines[start:end] = old
    restored = "".join(lines).encode() if before else None
    if digest(restored) != before:
        raise ValueError(f"Invalid recovery copy for {path}")
    return restored


def value(config, key):
    for part in key.split("."):
        if not isinstance(config, dict):
            return None
        config = config.get(part)
    return config


def previous_hooks(path, current, document, entry):
    before, expected, undo = entry
    if hook_digest(current) == before:
        return current
    if hook_digest(current) != expected:
        raise ValueError(f"Reconcile later changes to {path} before rollback")
    groups = document["hooks"]["PreToolUse"]
    if not undo:
        groups.pop()
        if not groups and hook_digest(json.dumps(document)) != before:
            del document["hooks"]["PreToolUse"]
            if not document["hooks"] and hook_digest(json.dumps(document)) != before:
                del document["hooks"]
    for i, (number, index, command) in enumerate(undo):
        handlers = groups[number]["hooks"]
        if i == 0:
            handlers[index]["command"] = command
        else:
            handlers.insert(index, {"type": "command", "command": command})
    restored = (json.dumps(document, indent=2) + "\n").encode() if before else None
    if hook_digest(restored) != before:
        raise ValueError(f"Invalid RTK hook recovery data for {path}")
    return restored


def check_setting(home, key, old):
    """Refuse to retire unknown options rather than archive arbitrary commands or secrets."""
    known = {
        **dict.fromkeys(codex.PORTABLE_DEFAULTS | codex.FRESH_PERMISSIONS, ()),
        "mcp_servers.context7": (), "mcp_servers.context7.env_http_headers.X-Context7-API-Key": (),
        "mcp_servers.graphify": (), "mcp_servers.graphify.env": (),
        "mcp_servers.graphify.env.GRAPHIFY_OUT": ("graphify-out",),
        "mcp_servers.graphify.env.GRAPHIFY_QUERY_LOG_DISABLE": ("0", "1"),
        "mcp_servers.graphify.args": ([],),
        "mcp_servers.chrome_devtools": (),
        "mcp_servers.chrome_devtools.env": (),
        "mcp_servers.chrome_devtools.args": ([], codex.CHROME_LEGACY_ARGS, codex.CHROME_PREVIOUS_ARGS),
        "mcp_servers.chrome_devtools.command": ("npx", str(home / "bin/codex-browser-mcp")),
    }
    if key in known and (old is None or old in known[key]):
        return
    if key == "mcp_servers.workflow" and isinstance(old, dict):
        if (old.keys() <= {"command", "args"} and old.get("command") == str(home / "bin/codex-workflow-mcp")
                and old.get("args", []) in ([], ["serve"], ["--offline", "serve"])):
            return
    if key == "mcp_servers.context7.http_headers_helper" and isinstance(old, str):
        if shlex.split(old) == [str(home / "bin/codex-context7-key"), "--mcp-headers"]:
            return
    if key in ("mcp_servers.graphify.command", "mcp_servers.graphify.env.UV_TOOL_BIN_DIR"):
        if old is None or (isinstance(old, str) and Path(old).is_absolute()):
            return
    if key == "marketplaces.mattpocock.ref" and (old is None or re.fullmatch("[0-9a-f]{40}", str(old))):
        return
    raise ValueError(f"Reconcile custom options for {key} before setup. Keep any private values outside recovery.")


class Update:
    def __init__(self, home, previous, publish, read):
        self.home = home
        self.state = home / ".codex-setup"
        self.pending = self.state / "pending-release.json"
        self.publish = publish
        self.read = read
        self.previous = previous
        self.last = self.state / "last-success.json"
        self.original = self.read(self.last)
        check_copy(self.pending)
        self.saved = self.read(self.pending)
        self.started = self.saved is not None
        self.data = self.load() if self.started else {"previous": previous, "files": {}}

    def load(self, record=None):
        if record is None:
            record = json.loads(self.saved) if self.started else self.previous
        if not isinstance(record, dict):
            raise ValueError(f"Reconcile invalid setup record at {self.pending}")
        if "recovery" in record:
            key = record["recovery"]
            if not isinstance(key, str) or len(key) != 64 or not key.isalnum():
                raise ValueError("Invalid recovery identifier")
            path = self.state / "recovery" / (key + ".json")
            check_copy(path)
            contents = self.read(path)
            if digest(contents) != key:
                raise ValueError(f"Missing or changed recovery copy at {path}")
            data = json.loads(contents)
            receipt = {k: v for k, v in record.items() if k != "recovery"}
            if data.get("installed") != digest(json.dumps(receipt).encode()):
                raise ValueError(f"Reconcile changed release record at {self.last} before rollback")
            return data
        if self.started:
            if not record:  # Older installers wrote only a marker.
                return {"previous": self.previous, "files": {}}
            data = record.get("pending")
            if not isinstance(data, dict) or record.get("sha256") != digest(json.dumps(data).encode()):
                raise ValueError(f"Reconcile changed recovery record at {self.pending}")
            return data
        raise ValueError("No setup recovery copy found for this installation")

    def save(self):
        record = {"pending": self.data, "sha256": digest(json.dumps(self.data).encode())}
        contents = json.dumps(record).encode()
        self.publish(self.pending, contents, expected=self.saved)
        self.saved = contents
        self.started = True

    def begin(self):
        if not self.started:
            self.save()

    def write(self, path, contents, mode=0o600, *, expected=...):
        if path == self.state / "migration.json":
            self.data["migration"] = json.loads(contents)
            self.save()
        self.publish(path, contents, mode, expected=expected, before_write=self.begin)

    def settings(self, config, changes):
        settings = self.data.setdefault("settings", {})
        for key, after in changes.items():
            before = value(config, key)
            check_setting(self.home, key, before)
            if before != after:
                settings[key] = [settings[key][0] if key in settings else before, after]
        self.save()

    def hooks(self, snapshot, contents, undo):
        self.data["hooks"] = [hook_digest(snapshot), hook_digest(contents), undo]
        self.save()

    def restore_hooks(self, changes):
        path = self.home / "hooks.json"
        current, document = rtk.read_hooks(path)
        restored = previous_hooks(path, current, document, self.data["hooks"])
        if current != restored:
            changes[path] = current, restored

    def launcher(self, path, name):
        if not path.is_absolute() or path.name != name or path.parent.resolve() != path.parent:
            raise ValueError(f"Reconcile legacy launcher path {path} before setup")
        backup = self.state / "legacy-launchers" / name
        check_copy(backup)
        self.write(backup, rtk.legacy_alias_contents(self.home, name), expected=None)
        self.data.setdefault("launchers", {})[name] = [str(path), path.stat().st_mode & 0o777]
        self.save()
        if not rtk.legacy_alias(path, self.home, name):
            raise ValueError(f"Launcher changed during setup at {path}")

    def launchers(self):
        for name, (target, mode) in self.data.get("launchers", {}).items():
            if name == "codex":
                path = Path(os.environ.get("CODEX_SETUP_CLI") or shutil.which("codex") or "codex")
            elif name in ("graphify", "graphify-mcp"):
                path = codex.tool_bin(self.home, {}) / name
            else:
                raise ValueError("Invalid launcher recovery target")
            if str(path) != target or not path.is_absolute() or path.parent.resolve() != path.parent:
                raise ValueError(f"Reconcile launcher location {target} before rollback")
            backup = self.state / "legacy-launchers" / name
            check_copy(backup)
            old = self.read(backup)
            if old != rtk.legacy_alias_contents(self.home, name):
                raise ValueError(f"Reconcile launcher backup for {path}")
            if rtk.legacy_alias(path, self.home, name):
                continue
            native = (name == "codex" and path.is_symlink()
                      and path.readlink() == self.home / "packages/standalone/current/bin/codex")
            if not native and os.path.lexists(path):
                raise ValueError(f"Reconcile later changes to {path} before rollback")
            yield path, old, mode

    def binary(self, planned_path, planned_version):
        """Bind this attempt to the exact executable covered by its undo record."""
        binary, contents, version = rtk.binary_plan(self.home)
        if (binary, version) != (planned_path, planned_version):
            raise ValueError("RTK changed during setup. Review and retry.")
        if "rtk" in self.data:
            if self.data.get("rtk_installed") != rtk.RTK_VERSION:
                raise ValueError("An older RTK upgrade is incomplete. Retry its installer or run --rollback before setup.")
            # Resume only while the original upgrade can still be rolled back.
            target, current, _ = self.verified_binary_recovery()
            if binary != target:
                raise ValueError(f"Reconcile RTK location {target} before retrying setup")
            if current != contents:
                raise ValueError("RTK changed during setup. Review and retry.")
        elif version and version != rtk.RTK_VERSION:
            backup = rtk.backup_path(self.home, version)
            check_copy(backup)
            self.write(backup, contents, expected=None)
            self.data["rtk"] = [str(binary), version]
            self.data["rtk_installed"] = rtk.RTK_VERSION
            self.save()
        return binary, contents, version

    def guidance(self, plan):
        files = self.data["files"]
        def save(path, before, after):
            if before != after:
                key = str(path)
                if key in files:
                    before = previous_contents(self.home / path, before, files[key])
                # Keep only removed lines, not local text retained by the merge.
                new = (after or b"").decode().splitlines(keepends=True)
                old = (before or b"").decode().splitlines(keepends=True)
                delta = difflib.SequenceMatcher(None, new, old, autojunk=False)
                edits = [[a, b, old[c:d]] for op, a, b, c, d in delta.get_opcodes() if op != "equal"]
                files[key] = [digest(before), digest(after), edits]
        for path, incoming, merged, current in plan.updates + [(p, None, None, c) for p, c in plan.retired]:
            save(path, current, merged)
            baseline = Path(".codex-setup/baseline") / path
            save(baseline, self.read(self.home / baseline), incoming)
        if files:
            self.save()

    def finish(self, receipt):
        if not self.started and receipt == {k: v for k, v in self.previous.items() if k != "recovery"}:
            return
        if "rtk" in self.data:
            _, current, old = self.verified_binary_recovery()
            if current == old:
                raise ValueError("RTK changed during setup. Review and retry.")
        for name, (_, expected, _) in self.data["files"].items():
            path = self.home / name
            if digest(self.read(path)) != expected:
                raise ValueError(f"{path} changed during setup. Reconcile and retry.")
        self.data["installed"] = digest(json.dumps(receipt).encode())
        contents = json.dumps(self.data).encode()
        key = digest(contents)
        path = self.state / "recovery" / (key + ".json")
        check_copy(path)
        self.publish(path, contents, expected=None)
        self.promote(receipt | {"recovery": key})

    def promote(self, receipt):
        if self.read(self.last) != self.original or self.read(self.pending) != self.saved:
            raise ValueError(f"Reconcile changes to {self.last} before retrying setup")
        contents = (json.dumps(receipt) + "\n").encode()
        if self.data.get("rolling_back"):
            # Keep the undo record until restoration is complete. Retrying must
            # never follow the preceding release's pointer one step too far.
            if receipt:
                self.publish(self.last, contents, expected=self.original)
            else:
                self.last.unlink(missing_ok=True)
            self.pending.unlink()
        else:
            self.publish(self.pending, contents, expected=self.saved)
            self.pending.replace(self.last)

    def restore_git(self, apply=False):
        record = self.data.get("migration")
        if not record:
            return
        home = self.home
        recovery = home.with_name(home.name + ".setup-recovery")
        checkout = home.with_name(home.name + ".setup-checkout")
        metadata = home / ".git"
        original = recovery / "git"
        if not os.path.lexists(original):
            if os.path.lexists(metadata) and directory_id(metadata) == record["original_git"]:
                return
            raise ValueError(f"Missing original Git metadata at {original}")
        journal = self.state / "migration.json"
        if (os.path.lexists(metadata) or json.loads(self.read(journal) or b"{}") != record
                or record != migration_record(original, recovery, checkout,
                                              record["source_revision"], record["merge_base"])):
            raise ValueError(f"Reconcile {metadata} and {original} before rollback")
        if apply:
            original.rename(metadata)

    def restore_plan(self):
        if not self.started:
            self.data = self.load()
        self.restore_git()
        changes = {}
        for name, entry in self.data["files"].items():
            if not guidance_path(name.removeprefix(".codex-setup/baseline/")):
                raise ValueError(f"Invalid recovery target {name}")
            path = self.home / name
            current = self.read(path)
            before = previous_contents(path, current, entry)
            if current != before:
                changes[path] = current, before
        if "hooks" in self.data:
            self.restore_hooks(changes)
        if "rtk" in self.data:
            binary, current, old = self.verified_binary_recovery()
            if current != old:
                changes[binary] = current, old
        return changes

    def verified_binary_recovery(self):
        target, version = self.data["rtk"]
        if version not in ("legacy", *rtk.RTK_PREVIOUS_VERSIONS) or target != str(rtk.default_binary()):
            raise ValueError("Unrecognized RTK recovery version or location")
        backup = rtk.backup_path(self.home, version)
        check_copy(backup)
        old = self.read(backup)
        if old is None or (old != rtk.legacy_alias_contents(self.home, "rtk") if version == "legacy"
                           else rtk.binary_version(old) != version):
            raise ValueError(f"Reconcile RTK recovery copy at {backup} before continuing")
        binary = rtk.default_binary()
        current = self.read(binary)
        if current != old:
            # Setup 2.0 and 2.1 always installed 1.3.0 and recorded only the old version.
            installed = self.data.get("rtk_installed", "1.3.0")
            if current is None or not installed or rtk.binary_version(current) != installed:
                raise ValueError(f"Reconcile later changes to {binary} before continuing")
        return binary, current, old

    def recovery_history(self):
        receipt = self.previous
        if not receipt.get("recovery"):
            raise ValueError(f"No setup recovery copy found for {self.last}. Keep this installation in place.")
        seen = set()
        while "recovery" in receipt:
            data = self.load(receipt)
            if receipt["recovery"] in seen or not isinstance(data.get("previous"), dict):
                raise ValueError(f"Invalid recovery history for {self.last}")
            seen.add(receipt["recovery"])
            yield data
            receipt = data["previous"]

    def uninstall_read(self, path):
        snapshot = self.read(path)
        if snapshot is not None and path.lstat().st_nlink != 1:
            raise ValueError(f"Reconcile hard-linked file at {path} before uninstall")
        return snapshot

    def uninstall_files(self, history, displaced):
        changes = {}
        files = {}
        for data in history:
            for name, entry in data["files"].items():
                if not guidance_path(name.removeprefix(".codex-setup/baseline/")):
                    raise ValueError(f"Invalid recovery target {name}")
                files.setdefault(self.home / name, []).append(entry)
        displaced_path, saved = displaced
        for path, entries in files.items():
            current = restored = saved if path.relative_to(self.home) == displaced_path else self.uninstall_read(path)
            if digest(current) == entries[-1][0]:
                continue
            for entry in entries:
                if digest(restored) != entry[1]:
                    raise ValueError(f"Reconcile later changes to {path} before uninstall")
                restored = previous_contents(path, restored, entry)
            changes[path] = current, restored

        if hooks := [data["hooks"] for data in history if "hooks" in data]:
            path = self.home / "hooks.json"
            self.uninstall_read(path)
            current, document = rtk.read_hooks(path)
            restored = current
            if hook_digest(current) != hooks[-1][0]:
                for entry in hooks:
                    if hook_digest(restored) != entry[1]:
                        raise ValueError(f"Reconcile later changes to {path} before uninstall")
                    restored = previous_hooks(path, restored, document, entry)
                    document = json.loads(restored) if restored else {}
                changes[path] = current, restored
        return changes

    def uninstall_settings(self, history, snapshot):
        # A newer release may edit children of a registration that an older
        # one added whole. Undo the children before comparing the parent.
        settings = [{key: entry for key, entry in data.get("settings", {}).items()
                     if key != "marketplaces.mattpocock.ref"} for data in history]
        oldest = {key: old for entries in settings for key, (old, _) in entries.items()}
        roots = {key: next((parent for parent in sorted(oldest) if key.startswith(parent + ".")), key)
                 for key in oldest}
        config = tomllib.loads((snapshot or b"").decode())
        targets = {root for root in roots.values() if value(config, root) != oldest[root]}
        for entries in settings:
            for key, (old, expected) in entries.items():
                check_setting(self.home, key, old)
                if roots[key] not in targets:
                    continue
                if value(config, key) != expected:
                    raise ValueError(f"Reconcile later changes to {key} before uninstall")
                *parts, name = key.split(".")
                section = config
                for part in parts:
                    section = section.setdefault(part, {})
                if old is None:
                    section.pop(name, None)
                else:
                    section[name] = copy.deepcopy(old)
        return {key: value(config, key) for key in sorted(targets)}

    def restore_files(self, changes, publish_guidance, *, uninstall=False):
        pending = self.state / "pending-guidance.json"
        read = self.uninstall_read if uninstall else self.read
        for path, (current, before) in changes.items():
            if read(path) != current:
                raise ValueError(f"Reconcile changes to {path} before recovery")
            relative = path.relative_to(self.home) if path.is_relative_to(self.home) else None
            if relative and guidance_path(relative):
                publish_guidance(self.home, relative, current, before, self.publish)
            elif before is not None:
                self.publish(path, before, expected=current)
            else:
                path.unlink()
        pending.unlink(missing_ok=True)

    def uninstall(self, publish_guidance, resume_displaced, *, dry_run):
        pending_file = self.state / PENDING_UNINSTALL
        try:
            check_copy(pending_file)
            pending = self.read(pending_file)
            check_copy(self.last)
            if self.original is None and pending is None:
                print("No recorded setup to remove. The selected Codex Home is unchanged.")
                return
            fingerprint = digest(self.original).encode() if self.original is not None else pending
            if not re.fullmatch(rb"[a-f0-9]{64}", fingerprint) or pending not in (None, fingerprint):
                raise ValueError(f"Reconcile invalid uninstall marker at {pending_file}")
            archive = self.state / "recovery" / (fingerprint.decode() + ".receipt.json")
            check_copy(archive)
            archived = self.read(archive)
            if self.original is None:
                if digest(archived) != fingerprint.decode():
                    raise ValueError(f"Reconcile missing or changed archived receipt at {archive}")
                print(f"Remove the completed uninstall marker at {pending_file}")
                if not dry_run:
                    pending_file.unlink()
                return
            if archived not in (None, self.original):
                raise ValueError(f"Reconcile conflicting archived receipt at {archive} before uninstall")
            history = list(self.recovery_history())
            displaced = resume_displaced(self.home)
            changes = self.uninstall_files(history, displaced)
            settings_file = self.home / "config.toml"
            snapshot = self.uninstall_read(settings_file)
            edits = self.uninstall_settings(history, snapshot)
            if edits and snapshot is None:
                raise ValueError(f"Reconcile missing user configuration at {settings_file} before uninstall")
            cli = codex_executable(self.home) if edits else None
            if edits and (cli is None or not cli.is_file() or not os.access(cli, os.X_OK)):
                raise ValueError("Use the standalone Codex CLI to restore the recorded settings")
        except (OSError, ValueError) as error:
            raise ValueError(f"{error}\nUninstall left the selected Codex Home unchanged.") from error
        for path, (_, before) in changes.items():
            print(f"{'Remove' if before is None else 'Restore'} {path}")
        for key, old in edits.items():
            print(f"{'Remove' if old is None else 'Restore'} {key} in {settings_file}")
        print(f"Archive {self.last} at {archive}")
        print("Keep Codex CLI and Desktop, authentication, sessions, memories, shared tools and Matt's plugin.")
        print("Keep unrelated settings and hooks, Git metadata, launchers and recovery copies.")
        if dry_run:
            return

        if edits:
            layer = codex.read_layer(self.home, cli)
            if self.uninstall_read(settings_file) != snapshot:
                raise ValueError(f"Reconcile changes to {settings_file} before uninstall")
        self.publish(pending_file, fingerprint, expected=pending)
        resume_displaced(self.home, apply=True)
        if edits:
            codex.write_settings(self.home, cli, layer, edits)
        self.restore_files(changes, publish_guidance, uninstall=True)
        self.publish(archive, self.original, expected=None)
        if self.read(self.last) != self.original:
            raise ValueError(f"Reconcile changes to {self.last} before uninstall")
        self.last.unlink()
        pending_file.unlink()

    def rollback(self, publish_guidance):
        if ((self.started and not json.loads(self.saved))
                or (not self.started and os.path.lexists(self.state / "pending-guidance.json"))):
            raise ValueError("No undo record for this interrupted setup. Keep the pending files and retry setup.")
        changes = self.restore_plan()
        list(self.launchers())  # Check all destinations before the first change.
        edits = {}
        if settings := self.data.get("settings"):
            cli = codex_executable(self.home)
            layer = codex.read_layer(self.home, cli)
            for key, (old, expected) in settings.items():
                check_setting(self.home, key, old)
                current = value(layer["config"], key)
                if current != old:
                    if current != expected:
                        raise ValueError(f"Reconcile later changes to {key} before rollback")
                    edits[key] = old
        market = settings and settings.get("marketplaces.mattpocock.ref")
        if market and market[0]:
            # A stopped upgrade or rollback can leave the checkout and copied
            # skills on opposite sides of the recorded revision change.
            codex.ensure_matt(cli, self.begin, market[1], verify_only=market if self.started else market[1:])
        self.data["rolling_back"] = True
        self.save()
        if edits:
            codex.write_settings(self.home, cli, layer, edits)
        if market and market[0]:
            codex.ensure_matt(cli, self.begin, market[0])
        self.restore_files(changes, publish_guidance)
        for path, old, mode in self.launchers():
            if path.is_symlink():
                path.unlink()
            self.publish(path, old, mode, expected=None)
        self.restore_git(apply=True)
        self.promote(self.data["previous"])
        print("Restored the previous setup. Check --status and review /hooks.")
