#!/usr/bin/env python3
"""Install or update the reviewed checkout in the selected Codex Home."""
import argparse
import fcntl
import hashlib
import json
import os
import re
import shlex
import shutil
import stat
from pathlib import Path
import subprocess
import sys
import tempfile
from typing import NamedTuple

if sys.version_info < (3, 11):
    sys.exit("Setup requires Python 3.11 or later. Install python3 from Ubuntu's package manager.")

sys.dont_write_bytecode = True
import tomllib
from installer.migration import git, migrate, shared_base
from installer import codex, image_budget, private_files, rtk, updates
from installer.recovery import PENDING_UNINSTALL, Update, check_setting, check_storage, digest, guidance_path, value
from installer.prerequisites import check_prerequisites

SOURCE = Path(__file__).resolve().parent
VERSION_NUMBER = r"(?:0|[1-9][0-9]*)"
PRERELEASE_ID = rf"(?:{VERSION_NUMBER}|[0-9]*[A-Za-z-][0-9A-Za-z-]*)"
SEMVER = re.compile(
    rf"{VERSION_NUMBER}\.{VERSION_NUMBER}\.{VERSION_NUMBER}"
    rf"(?:-{PRERELEASE_ID}(?:\.{PRERELEASE_ID})*)?"
    r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
)
GIT_COMMIT = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")
OPTIONAL_INTEGRATIONS = ("context7", "graphify", "chrome-devtools")


def staged_entries(directory, scratch, paths):
    list_entries = ("-c", "core.fsmonitor=false", "ls-files", "-v", "--stage", "-z", "--", *paths)
    git_dir = Path(os.fsdecode(git(directory, "rev-parse", "--absolute-git-dir").stdout.removesuffix(b"\n")))
    shared = list(git_dir.glob("sharedindex.*"))
    if not shared:
        return git(directory, *list_entries).stdout

    # Git refreshes shared-index mtime on read. Give it a disposable Git directory
    # so it cannot refresh the shared index in the selected home.
    rev_parse = ("rev-parse", "--path-format=absolute")
    common = os.fsdecode(git(directory, *rev_parse, "--git-common-dir").stdout.removesuffix(b"\n"))
    index = Path(os.fsdecode(git(directory, *rev_parse, "--git-path", "index").stdout.removesuffix(b"\n")))
    (scratch / "HEAD").write_bytes((git_dir / "HEAD").read_bytes())
    if index.parent != git_dir:
        for path in shared:
            shutil.copyfile(path, scratch / path.name)
    return git(directory, "--git-dir", scratch, "--work-tree", directory, *list_entries,
               env={"GIT_COMMON_DIR": common, "GIT_INDEX_FILE": str(index)}).stdout


def working_diff(directory, paths, *options):
    # Keep the staged paths and modes while discarding cached stat data and flags
    # that can hide real working edits. Keep omissions requested by sparse checkout.
    with tempfile.TemporaryDirectory(prefix="codex-setup-status-", dir="/tmp") as scratch_path:
        scratch = Path(scratch_path)
        entries = staged_entries(directory, scratch, paths).split(b"\0")[:-1]
        index_data = b"".join(entry[2:] + b"\0" for entry in entries)
        omissions = []
        for entry in entries:
            if entry[:1].upper() == b"S":
                name = entry.split(b"\t", 1)[1]
                if not os.path.lexists(directory / os.fsdecode(name)):
                    omissions.append(name + b"\0")

        env = {"GIT_INDEX_FILE": str(scratch / "index")}
        config = ("-c", "core.splitIndex=false", "-c", "core.fsmonitor=false",
                  "-c", "core.hooksPath=/dev/null")
        if omissions:
            sparse = git(directory, "config", "--bool", "core.sparseCheckout", check=False)
            excluded = []
            if sparse.stdout.strip() == b"true":
                result = git(directory, *config, "sparse-checkout", "check-rules", "-z",
                             env=env, data=b"".join(omissions), check=False)
                # Older Git cannot confirm the omission. Report the missing file.
                if result.returncode == 0:
                    included = set(result.stdout.split(b"\0"))
                    excluded = [name for name in omissions if name[:-1] not in included]
            omissions = excluded
        config += ("-c", "core.sparseCheckout=false")
        git(directory, *config, "update-index", "-z", "--index-info", env=env, data=index_data)
        if omissions:
            git(directory, *config, "update-index", "--skip-worktree", "-z", "--stdin",
                env=env, data=b"".join(omissions))
        return git(directory, *config, "-c", "diff.autoRefreshIndex=false", "diff",
                   "--no-ext-diff", "--no-textconv", *options, "HEAD", "--", *paths, env=env).stdout


def source_release():
    try:
        version = (SOURCE / "VERSION").read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        version = ""
    if not SEMVER.fullmatch(version):
        version = None
    commit = git(SOURCE, "rev-parse", "--verify", "HEAD^{commit}").stdout.decode().strip()
    patch = working_diff(SOURCE, ("VERSION", "setup.py", "installer", "AGENTS.md", "workflow"),
                         "--binary")
    return {"version": version, "source_commit": commit,
            "portable_changes": hashlib.sha256(patch).hexdigest() if patch else None}


def read_last_success(path):
    try:
        if path.parent.is_symlink() or not stat.S_ISREG(path.lstat().st_mode):
            return {}
        record = json.loads(path.read_bytes())
    except (OSError, ValueError):
        return {}
    if isinstance(record, dict):
        version, commit = record.get("version"), record.get("source_commit")
        if (isinstance(version, str) and SEMVER.fullmatch(version)
                and isinstance(commit, str) and GIT_COMMIT.fullmatch(commit)):
            return record
    return {}


def publish(path, contents, mode=0o600, *, expected=..., before_write=None):
    if path.is_symlink() or path.parent.resolve() != path.parent:
        raise ValueError(f"Reconcile symlink at {path} before retrying setup")
    if path.exists() and path.read_bytes() == contents:
        return
    if before_write is not None:
        before_write()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(contents)
            stream.flush()
            temporary.chmod(path.stat().st_mode & 0o777 if path.exists() else mode)
            if expected is not ... and (path.is_symlink() or
                    (path.read_bytes() if path.exists() else None) != expected):
                raise ValueError(f"{path} changed during setup; retry the update")
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def guidance_manifest(release):
    files = release.get("guidance")
    if isinstance(files, dict) and all(guidance_path(name) and isinstance(digest, str)
                                       and re.fullmatch(r"[a-f0-9]{64}", digest)
                                       for name, digest in files.items()):
        return files
    return {}


def regular_guidance(path):
    if path.parent.resolve() != path.parent or path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError(f"Reconcile non-regular guidance path {path} before retrying setup")
    return path.read_bytes() if path.exists() else None


def merge_guidance(home, relative, incoming, legacy_base, current, *, recovered=None):
    target = home / relative
    baseline = home / ".codex-setup/baseline" / relative
    previous = regular_guidance(baseline)
    if recovered is not None:
        previous = recovered
    if current == incoming:
        return incoming
    if previous is None and legacy_base:
        blob = git(SOURCE, "show", f"{legacy_base}:{relative}", check=False)
        previous = blob.stdout if blob.returncode == 0 else None
    if current is None:
        if previous is None:
            return incoming
        if previous == incoming:
            return None
        source = shlex.quote(str(SOURCE / relative))
        def copy_command(destination):
            return f"mkdir -p {shlex.quote(str(destination.parent))} && cp {source} {shlex.quote(str(destination))}"
        raise ValueError(f"Locally deleted {target} changed upstream. Review {source}.\n"
                         f"To keep the deletion, run\n{copy_command(baseline)}\n"
                         f"To restore the file, run\n{copy_command(target)}\nThen retry setup.")
    if previous is None:
        # Recognize versions previously copied by the manual setup guide.
        revisions = git(SOURCE, "log", "--format=%H", "--", relative).stdout.splitlines()
        for revision in revisions:
            blob = git(SOURCE, "show", f"{revision.decode()}:{relative}", check=False)
            if blob.returncode == 0 and blob.stdout and blob.stdout in current:
                previous = blob.stdout
                break
    if previous is None:
        if relative == Path("AGENTS.md") and b"# Global Codex instructions" not in current:
            return current.rstrip(b"\n") + b"\n\n" + incoming
        raise ValueError(f"Local changes to {target}: reconcile with {SOURCE / relative} and retry")
    if previous == incoming:
        return current
    with tempfile.TemporaryDirectory() as directory:
        base, new = Path(directory) / "base", Path(directory) / "new"
        base.write_bytes(previous)
        new.write_bytes(incoming)
        local = Path(directory) / "local"
        local.write_bytes(current)
        merged = git(SOURCE, "merge-file", "-p", local, base, new, check=False)
        if merged.returncode:
            raise ValueError(f"Conflicting local edits: reconcile {target} with {SOURCE / relative} and retry")
        return merged.stdout


def fresh_home(selected, home):
    try:
        with os.scandir(home) as entries:
            return next(entries, None) is None and selected.is_dir()
    except FileNotFoundError:
        pass
    except OSError:
        return False
    # Confirm the absent suffix starts at an accessible directory. A dangling
    # link anywhere in the selected path also produces FileNotFoundError.
    for path in (selected, *selected.parents):
        try:
            path.lstat()
        except FileNotFoundError:
            continue
        except OSError:
            return False
        try:
            return path != selected and stat.S_ISDIR(path.stat().st_mode)
        except OSError:
            return False
    return False


def location(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    return [info.st_dev, info.st_ino]


def resuming_fresh_home(update):
    home = update.home
    identity = update.data.get("fresh_home")
    if not identity or update.original is not None or identity != location(home):
        return False
    # Only setup's own in-progress guidance and journal can explain a nonempty home.
    directories = set()
    guides = {}
    for name, (_, expected, _) in update.data["files"].items():
        if guidance_path(name):
            path = home / name
            guides[path] = expected
            directories.update(path.parents)
    def recognized(directory):
        for path in directory.iterdir():
            if path.is_symlink():
                return False
            if path in directories:
                if not path.is_dir() or not recognized(path):
                    return False
            elif path != update.state and (path not in guides or digest(regular_guidance(path)) != guides[path]):
                return False
        return True
    return recognized(home)


def local_guidance(home, release):
    if os.path.lexists(home / ".git") and not (home / ".git").is_symlink():
        try:
            diff = working_diff(home, ("AGENTS.md", "workflow"), "--numstat", "-z", "--no-renames")
        except subprocess.CalledProcessError:
            return None
        return [os.fsdecode(entry.split(b"\t", 2)[2]) for entry in diff.split(b"\0") if entry]
    guidance = guidance_manifest(release)
    if not guidance:
        return None
    changed = []
    for name, digest in guidance.items():
        target = home / name
        if (target.parent.resolve() != target.parent or target.is_symlink() or not target.is_file()
                or hashlib.sha256(target.read_bytes()).hexdigest() != digest):
            changed.append(name)
    return changed


def installation_status(home, state):
    def pending():
        return not state.is_symlink() and any(os.path.lexists(state / name) for name in
                                               ("pending-release.json", "pending-guidance.json", PENDING_UNINSTALL))

    receipt = state / "last-success.json"
    while True:
        release = read_last_success(receipt)
        if pending():
            return release, "in progress or incomplete", None
        try:
            changed = local_guidance(home, release)
        except OSError:
            changed = None
        if pending():
            return read_last_success(receipt), "in progress or incomplete", None
        if release == read_last_success(receipt):
            attempt = "completed" if release.get("attempt") == "completed" else "unknown"
            return release, attempt, changed


class GuidancePlan(NamedTuple):
    legacy_base: str | None
    pending: bytes | None
    recovery: tuple[Path, bytes] | None
    retired: list[tuple[Path, bytes | None]]
    updates: list[tuple[Path, bytes, bytes | None, bytes | None]]


class InstallationPlan(NamedTuple):
    guidance: GuidancePlan | None
    settings: dict
    binary: Path
    version: str | None
    launchers: dict[Path, Path | None]


def installation_plan(home, fresh, trusted_machine, integrations, legacy_base):
    guidance = plan_guidance(home, legacy_base) if home != SOURCE else None
    settings_file = home / "config.toml"
    settings = regular_guidance(settings_file)
    try:
        config = tomllib.loads(settings.decode()) if settings is not None else {}
        changes, _, bin_dir, _ = codex.setting_changes(home, config, fresh, trusted_machine, integrations)
    except (tomllib.TOMLDecodeError, AttributeError, TypeError) as error:
        raise ValueError(f"Reconcile the user configuration in {settings_file} before updating") from error
    for key in changes:
        check_setting(home, key, value(config, key))
    binary, _, version = rtk.binary_plan(home)
    rtk.plan_hooks(home, binary)
    return InstallationPlan(guidance, changes, binary, version, codex.launcher_changes(home, bin_dir))


def preview(home, fresh, plan, relocate):
    print(f"Codex Home: {home} ({'fresh' if fresh else 'existing'})")
    if relocate:
        print(f"Preserve tracked work in {home.with_name(home.name + '.setup-checkout')}")
        print(f"Move original Git metadata to {home.with_name(home.name + '.setup-recovery') / 'git'}")
    if plan.guidance is not None:
        for path, current in plan.guidance.retired:
            if current is not None:
                print(f"Remove {home / path}")
        for path, _, merged, current in plan.guidance.updates:
            if merged != current:
                action = "Create" if current is None else "Update"
                print(f"{action} {home / path}")
    for key, setting in plan.settings.items():
        if key in codex.FRESH_PERMISSIONS:
            print(f"Set {key} = {setting}")
        else:
            print(f"Update {key} in {home / 'config.toml'}")
    for path, replacement in plan.launchers.items():
        print(f"Replace {path} with a link to {replacement}" if replacement else f"Remove {path}")
    print("Verify and ensure the reviewed Matt plugin.")
    if plan.version == rtk.RTK_VERSION:
        print(f"Reuse verified RTK {plan.version} at {plan.binary}.")
    elif plan.version:
        print(f"Save the previous RTK executable and install reviewed RTK {rtk.RTK_VERSION} at {plan.binary}.")
    else:
        print(f"Install reviewed RTK {rtk.RTK_VERSION} at {plan.binary}.")
    print(f"Ensure the RTK native hook in {home / 'hooks.json'}.")


def confirm(prompt):
    try:
        return input(f"{prompt} [y/N] ").strip().lower() in {"y", "yes"}
    except EOFError:
        return False


def require_no_pending_uninstall(state):
    if os.path.lexists(state / PENDING_UNINSTALL):
        raise ValueError("An interrupted uninstall needs attention. Retry --uninstall before continuing.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--status", action="store_true", help="show the last successful setup without applying changes")
    mode.add_argument("--image-preferences", action="store_true", help="show only validated image preferences")
    mode.add_argument("--image-budget", nargs="+", help="open, approve, show or settle a shared image allowance")
    mode.add_argument("--image-preview", nargs=argparse.REMAINDER,
                      help="validate a direct Images API request locally without credentials")
    mode.add_argument("--authorized-image", nargs=argparse.REMAINDER,
                      help="reserve and run ID ASSET ATTEMPT MAX_USD [direct] generate|edit ...")
    mode.add_argument("--rollback", action="store_true", help="restore the installation before the latest update")
    mode.add_argument("--uninstall", action="store_true", help="remove changes recorded by setup")
    mode.add_argument("--check-updates", action="store_true", help="compare tool versions with upstream release metadata")
    mode.add_argument("--check", action="store_true", help="check the local prerequisite tools")
    mode.add_argument("--configure", action="store_true", help="choose setup options and confirm the preview")
    parser.add_argument("--dry-run", action="store_true", help="preview setup or --uninstall without applying changes")
    parser.add_argument("--trusted-machine", action="store_true",
                        help="select full access with no approval prompts on a fresh home")
    parser.add_argument("--enable", action="append", default=[], choices=OPTIONAL_INTEGRATIONS,
                        help="enable an optional integration; repeat for more than one")
    parser.add_argument("--create-private", action="append", default=[], choices=private_files.FILES,
                        help="create a missing private host settings file; repeat to select files")
    parser.add_argument("--migrate", action="store_true", help="move a Git-backed home to a separate checkout")
    args = parser.parse_args()
    if (args.image_preferences or args.image_budget or args.image_preview is not None
            or args.authorized_image is not None) and (
            args.dry_run or args.create_private or args.enable or args.trusted_machine or args.migrate):
        parser.error("Use image commands separately from setup")
    if args.dry_run and any((args.status, args.rollback, args.check_updates, args.check, args.configure)):
        parser.error("--dry-run is available for setup and --uninstall")
    if args.create_private and any((args.status, args.rollback, args.uninstall, args.check_updates, args.check)):
        parser.error("--create-private is available for setup")
    selected = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser()
    home = selected.resolve()
    state = home / ".codex-setup"
    last_success = state / "last-success.json"
    pending_release = state / "pending-release.json"
    if args.image_preview is not None:
        from installer.image_request import prepare
        plan = prepare(home, args.image_preview)
        print(json.dumps(plan.preview()))
        return
    if args.image_budget:
        image_budget.command(home, args.image_budget)
        return
    if args.authorized_image is not None:
        image_budget.authorized_image(home, args.authorized_image)
        return
    if args.image_preferences:
        private_files.image_preferences(home)
        return
    if args.check_updates:
        updates.report(home)
        return
    if args.status:
        current = source_release()
        print(f"Current checkout version: {current['version'] or 'unknown'}")
        print(f"Current checkout source commit: {current['source_commit']}")
        print("Current checkout portable files:", "modified" if current["portable_changes"] else "clean")
        release, attempt, changed = installation_status(home, state)
        print(f"Latest setup attempt: {attempt}")
        print(f"Last successful setup version: {release.get('version', 'unknown')}")
        print(f"Last successful setup source commit: {release.get('source_commit', 'unknown')}")
        applied = "unknown"
        if "portable_changes" in release:
            applied = "modified" if release["portable_changes"] else "clean"
        print(f"Last successful checkout portable files: {applied}")
        if changed is None:
            print("Local guidance: unknown")
        else:
            print("Local guidance:", "customized" if changed else "clean")
            for name in changed:
                print(f"  {name}")
        for kind in private_files.FILES:
            private_files.status(home, kind)
        return
    if args.check:
        print(*check_prerequisites(home, SOURCE), sep="\n")
        return
    check_storage(state)
    if args.uninstall:
        lock_path = state / "update.lock"
        if state.is_symlink() or lock_path.is_symlink():
            raise ValueError(f"Reconcile symlink at {state} before uninstall")
        if not any(os.path.lexists(state / name) for name in
                   ("last-success.json", "pending-release.json", "pending-guidance.json", PENDING_UNINSTALL)):
            print("No recorded setup to remove. The selected Codex Home is unchanged.")
            return
        if not stat.S_ISREG(lock_path.lstat().st_mode):
            raise ValueError(f"Reconcile non-regular setup lock at {lock_path}")
        with lock_path.open("r") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if (os.path.lexists(pending_release) or os.path.lexists(state / "pending-guidance.json")
                    and not os.path.lexists(state / PENDING_UNINSTALL)):
                raise ValueError("Uninstall left the selected Codex Home unchanged. An interrupted setup needs "
                                 "attention. Retry the original command or use --rollback.")
            os.environ["CODEX_HOME"] = str(home)
            Update(home, read_last_success(last_success), publish, regular_guidance).uninstall(
                publish_guidance, resume_displaced, dry_run=args.dry_run)
        return
    require_no_pending_uninstall(state)
    if args.rollback:
        if state.is_symlink() or (state / "update.lock").is_symlink():
            raise ValueError(f"Reconcile symlink at {state} before rollback")
        with (state / "update.lock").open("r") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            require_no_pending_uninstall(state)
            update = Update(home, read_last_success(last_success), publish, regular_guidance)
            resume_displaced(home, apply=True)
            update.rollback(publish_guidance)
        return
    if not shutil.which("git"):
        check_prerequisites(home, SOURCE)
    if home == SOURCE:
        root = git(SOURCE, "rev-parse", "--show-toplevel").stdout.rstrip(b"\n")
        if Path(os.fsdecode(root)) != home:
            raise ValueError("In-place setup requires the selected Codex Home to be the Git root")
    elif SOURCE.is_relative_to(home) or home.is_relative_to(SOURCE):
        raise ValueError("Run from a separate setup checkout outside the selected Codex Home")
    destination = location(home)
    git_home = location(home / ".git")
    if home != SOURCE and git_home and not args.migrate:
        raise ValueError(f"{home} is a Git checkout. Update in place or rerun with --migrate to relocate Git.")
    relocate = home != SOURCE and git_home and args.migrate
    legacy_base = None
    # A successful separate install no longer depends on archived migration siblings.
    if home != SOURCE and (git_home or not guidance_manifest(read_last_success(last_success))):
        legacy_base = shared_base(home, SOURCE)
    check_prerequisites(home, SOURCE)
    release = source_release()
    if release["version"] is None:
        raise ValueError(f"Expected a SemVer setup version in {SOURCE / 'VERSION'}")
    empty = fresh_home(selected, home)
    if home.exists() and not home.is_dir():
        raise ValueError(f"Select a Codex Home directory. {home} is not a directory")
    if state.is_symlink() or (state / "update.lock").is_symlink():
        raise ValueError(f"Reconcile symlink at {state} before updating")
    for record in (last_success, pending_release):
        if record.is_symlink() or (record.exists() and not record.is_file()):
            raise ValueError(f"Reconcile non-regular release record at {record} before updating")
    update = Update(home, read_last_success(last_success), publish, regular_guidance)
    if update.data.get("rolling_back"):
        raise ValueError("An interrupted rollback needs attention. Retry --rollback before setup.")
    fresh = empty or resuming_fresh_home(update)
    if args.configure:
        if fresh and not args.trusted_machine:
            args.trusted_machine = confirm("Allow full filesystem access without approval prompts?")
        for integration in OPTIONAL_INTEGRATIONS:
            if integration not in args.enable and confirm(f"Enable {integration}?"):
                args.enable.append(integration)
    plan = installation_plan(home, fresh, args.trusted_machine, args.enable, legacy_base)
    private = {kind: private_files.plan(home, SOURCE, kind) for kind in args.create_private}
    if args.dry_run or args.configure:
        preview(home, fresh, plan, relocate)
        for kind, file in private.items():
            private_files.preview(file)
            private_files.status(home, kind)
    if args.dry_run or (args.configure and not confirm("Apply these changes?")):
        return
    if args.configure:
        for kind, path in private_files.FILES.items():
            if kind in private:
                continue
            private_files.status(home, kind)
            if not os.path.lexists(home / path):
                try:
                    candidate = private_files.plan(home, SOURCE, kind)
                except ValueError as error:
                    print(error)
                    continue
                private_files.preview(candidate)
                if confirm(f"Create the optional private configuration for {kind}?"):
                    private[kind] = candidate
    if (selected.resolve() != home or location(home) != destination or location(home / ".git") != git_home
            or fresh_home(selected, home) != empty
            or fresh and not empty and not resuming_fresh_home(update)
            or args.configure and relocate and shared_base(home, SOURCE) != legacy_base
            or args.configure and (source_release() != release or
                                   installation_plan(home, fresh, args.trusted_machine, args.enable, legacy_base) != plan)):
        raise ValueError(f"Setup inputs changed for {home}. Review the new plan and retry.")
    check_storage(state)
    home.mkdir(mode=0o700, parents=True, exist_ok=True)
    private_parent = location(home)
    if state.is_symlink() or (state / "update.lock").is_symlink():
        raise ValueError(f"Reconcile symlink at {state} before updating")
    state.mkdir(mode=0o700, exist_ok=not empty)
    with (state / "update.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        require_no_pending_uninstall(state)
        for record in (last_success, pending_release):
            if record.is_symlink() or (record.exists() and not record.is_file()):
                raise ValueError(f"Reconcile non-regular release record at {record} before updating")
        if (regular_guidance(last_success) != update.original or regular_guidance(pending_release) != update.saved
                or location(home / ".git") != git_home):
            raise ValueError(f"{home} changed during setup. Review the new plan and retry.")
        if empty:
            update.data["fresh_home"] = location(home)
            update.begin()
        binary_snapshot = update.binary(plan.binary, plan.version)
        receipt = release | {"attempt": "completed"}
        if home != SOURCE:
            resume_displaced(home, apply=True)
            update.guidance(plan.guidance)
            receipt["guidance"] = update_from_separate_checkout(home, plan.guidance, relocate, update.write, update.begin)
        if fresh and not resuming_fresh_home(update):
            raise ValueError(f"{home} is no longer a fresh Codex Home. Review the settings and retry.")
        os.environ["CODEX_HOME"] = str(home)
        codex.configure(home, fresh, args.trusted_machine, args.enable, update, plan.launchers)
        rtk.configure(home, update, binary_snapshot)
        if source_release() != release:
            raise ValueError("The source revision or portable files changed during setup; retry from the reviewed checkout")
        update.finish(receipt)
        for kind, file in private.items():
            if selected.resolve() != home or location(home) != private_parent:
                raise ValueError("Private destination changed during setup; review and retry")
            if not args.configure:
                private_files.preview(file)
                if kind == "images":
                    print(private_files.IMAGE_BILLING_NOTICE)
            private_files.create(file, home, private_parent)


def discard_displaced(saved, target, expected):
    # An editor may still have the original open after the rename.
    if regular_guidance(saved) != expected:
        raise ValueError(f"{target} changed during setup. Keep the displaced copy at {saved} before retrying.")
    saved.unlink()


def resume_displaced(home, *, apply=False):
    """Preview or complete the interrupted move without overwriting another save."""
    state = home / ".codex-setup"
    saved = state / "displaced-guidance/original"
    staged = saved.with_name("incoming")
    if not os.path.lexists(saved) and not os.path.lexists(staged):
        return None, None
    entry = json.loads(regular_guidance(state / "pending-guidance.json") or b"{}")
    path = Path(entry.get("path", ""))
    if not guidance_path(path):
        raise ValueError(f"Reconcile interrupted guidance at {saved} before retrying setup.")
    target = home / path
    old = regular_guidance(saved)
    incoming = regular_guidance(staged)
    current = regular_guidance(target)
    if (old is not None and digest(old) != entry.get("current_sha256")
            or incoming is not None and digest(incoming) != entry.get("merged_sha256")
            or current is not None and digest(current) not in (entry.get("current_sha256"), entry.get("merged_sha256"))):
        raise ValueError(f"Reconcile {saved.parent} and {target}. Keep both copies before retrying setup.")
    if apply:
        if current is None and old is not None:
            os.link(saved, target, follow_symlinks=False)
        if old is not None:
            discard_displaced(saved, target, old)
        if incoming is not None:
            staged.unlink()
    return path, old if current is None else current


def plan_guidance(home, legacy_base):
    files = git(SOURCE, "ls-files", "-z", "--", "AGENTS.md", "workflow").stdout
    paths = [Path(os.fsdecode(path)) for path in files.split(b"\0") if path]
    state = home / ".codex-setup"
    pending = state / "pending-guidance.json"
    baseline_dir = state / "baseline"
    if baseline_dir.is_symlink():
        raise ValueError(f"Reconcile symlink at {baseline_dir} before retrying setup")
    pending_data = regular_guidance(pending)
    displaced_path, displaced = resume_displaced(home)
    def installed(path):
        return displaced if path == displaced_path else regular_guidance(home / path)

    recovered_path = recovered_baseline = None
    if pending_data is not None:
        entry = json.loads(pending_data)
        path = Path(entry["path"])
        if not guidance_path(path):
            raise ValueError(f"Reconcile interrupted update for {path} in {pending}")
        current = installed(path)
        if current is not None and hashlib.sha256(current).hexdigest() == entry["merged_sha256"]:
            recovered_path, recovered_baseline = path, entry["baseline"].encode()
    # Older installs recorded baselines even before receipts included guidance hashes.
    previous = guidance_manifest(read_last_success(state / "last-success.json"))
    known = set(map(Path, previous))
    if legacy_base and not previous:
        legacy = git(SOURCE, "ls-tree", "-r", "--name-only", "-z", legacy_base, "--", "AGENTS.md", "workflow")
        known.update(Path(os.fsdecode(path)) for path in legacy.stdout.split(b"\0") if path)
    current_paths = set(paths)
    for baseline in baseline_dir.rglob("*"):
        relative = baseline.relative_to(baseline_dir)
        if (relative not in known and relative not in current_paths and guidance_path(relative)
                and (baseline.is_symlink() or not baseline.is_dir())
                and git(SOURCE, "log", "-1", "--format=%H", "--", relative).stdout):
            known.add(relative)
    retired = []
    for relative in sorted(known - current_paths):
        target = home / relative
        current = installed(relative)
        baseline = regular_guidance(baseline_dir / relative)
        if relative == recovered_path:
            baseline = recovered_baseline
        if current is not None and baseline is None and legacy_base and not previous:
            baseline = git(SOURCE, "show", f"{legacy_base}:{relative}").stdout
        matches = (current == baseline if baseline is not None else
                   current is not None and hashlib.sha256(current).hexdigest() == previous.get(str(relative)))
        if current is not None and not matches:
            raise ValueError(f"Upstream retired locally edited {target}. Move it to a private "
                             "location to keep your changes, then retry setup.")
        retired.append((relative, current))
    updates = []
    for path in paths:
        incoming = (SOURCE / path).read_bytes()
        current = installed(path)
        recovered = recovered_baseline if path == recovered_path else None
        updates.append((path, incoming, merge_guidance(home, path, incoming, legacy_base, current,
                                                       recovered=recovered), current))
    recovery = (recovered_path, recovered_baseline) if recovered_path is not None else None
    return GuidancePlan(legacy_base, pending_data, recovery, retired, updates)


def publish_guidance(home, relative, current, merged, write, *, baseline=None):
    """Move the actual directory entry aside and never replace a newly created one."""
    target = home / relative
    state = home / ".codex-setup"
    saved = state / "displaced-guidance/original"
    staged = saved.with_name("incoming")
    entry = {"path": str(relative), "current_sha256": digest(current), "merged_sha256": digest(merged)}
    if baseline is not None:
        # A retry can start from a newer source checkout after publishing a merge.
        entry["baseline"] = baseline.decode()
    write(state / "pending-guidance.json", json.dumps(entry).encode())
    conflict = f"{target} changed during setup. Review its contents before retrying."
    if regular_guidance(target) != current:
        raise ValueError(conflict)
    target.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    saved.parent.mkdir(mode=0o700, exist_ok=True)
    check_storage(state)
    if os.path.lexists(saved) or os.path.lexists(staged):
        raise ValueError(f"Reconcile {saved.parent} and {target} before retrying.")
    if merged is not None:
        with staged.open("xb") as stream:
            stream.write(merged)
            os.fchmod(stream.fileno(), target.stat().st_mode & 0o777 if current is not None else 0o600)
    if current is not None:
        target.rename(saved)
    try:
        if current is not None and regular_guidance(saved) != current:
            raise ValueError(conflict)
        if merged is not None:
            os.link(staged, target, follow_symlinks=False)
        if regular_guidance(target) != merged:
            raise ValueError(conflict)
    except (ValueError, OSError) as error:
        if current is not None:
            try:
                os.link(saved, target, follow_symlinks=False)
            except OSError:
                raise ValueError(f"{conflict} Keep the displaced copy at {saved}.") from error
            saved.unlink()
        raise ValueError(conflict) from error
    finally:
        if merged is not None:
            staged.unlink()
    if current is not None:
        discard_displaced(saved, target, current)


def update_from_separate_checkout(home, plan, relocate, write, begin):
    state = home / ".codex-setup"
    pending = state / "pending-guidance.json"
    baseline_dir = state / "baseline"
    if plan.pending is not None:
        begin()
        if plan.recovery is not None:
            path, contents = plan.recovery
            write(baseline_dir / path, contents)
        pending.unlink()
    if relocate:
        begin()
        migrate(home, SOURCE, plan.legacy_base, write)
    for path, current in plan.retired:
        target = home / path
        retired_baseline = baseline_dir / path
        if regular_guidance(target) != current:
            raise ValueError(f"{target} changed during setup. Review its contents before retrying.")
        if current is not None or os.path.lexists(retired_baseline):
            begin()
        if current is not None:
            publish_guidance(home, path, current, None, write)
            pending.unlink()
        retired_baseline.unlink(missing_ok=True)
    for path, incoming, merged, current in plan.updates:
        target = home / path
        baseline = state / "baseline" / path
        if merged is not None and merged != current:
            publish_guidance(home, path, current, merged, write, baseline=incoming)
        if regular_guidance(target) != merged:
            raise ValueError(f"{target} changed during setup. Review its contents before retrying.")
        write(baseline, incoming)
        pending.unlink(missing_ok=True)
    return {str(path): digest(incoming) for path, incoming, _, _ in plan.updates}


if __name__ == "__main__":
    try:
        main()
    except BlockingIOError:
        sys.exit("Another setup is already updating the selected home")
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"Setup stopped: {error}")
