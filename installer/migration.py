"""Detach a verified legacy checkout while keeping private runtime files in place."""
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile


def git(directory, *args, check=True, env=None, data=None):
    variables = os.environ | (env or {}) | {"GIT_OPTIONAL_LOCKS": "0"}
    return subprocess.run(["git", "-C", directory, *args], env=variables, input=data,
                          capture_output=True, check=check)


def check_layout(home):
    metadata = home / ".git"
    if metadata.is_symlink() or not metadata.is_dir():
        raise ValueError(f"{home} is a linked checkout: reconcile its Git layout before updating")
    objects = metadata / "objects"
    if (os.getenv("GIT_ALTERNATE_OBJECT_DIRECTORIES") or os.getenv("GIT_OBJECT_DIRECTORY")
            or objects.is_symlink() or any(path.is_symlink() for path in objects.rglob("*"))
            or git(home, "worktree", "list", "--porcelain", "-z").stdout.count(b"worktree ") != 1
            or git(home, "config", "--get", "core.worktree", check=False).returncode == 0
            or (metadata / "objects/info/alternates").exists()
            or (metadata / "modules").exists()):
        raise ValueError("Reconcile linked worktrees, external object stores or submodules before migration")


def shared_base(home, source):
    metadata = home / ".git"
    if not os.path.lexists(metadata):
        record = home / ".codex-setup/migration.json"
        if not os.path.lexists(record):
            return None
        recovery = home.with_name(home.name + ".setup-recovery")
        original = recovery / "git"
        checkout = home.with_name(home.name + ".setup-checkout")
        saved = recovery / "merge-base"
        revision = git(source, "rev-parse", "HEAD").stdout.decode().strip()
        try:
            if (record.is_file() and not record.is_symlink()
                    and saved.is_file() and not saved.is_symlink()):
                base = saved.read_text().strip()
                if json.loads(record.read_bytes()) == migration_record(original, recovery, checkout, revision, base):
                    return base
        except (OSError, ValueError):
            pass
        raise ValueError(f"Reconcile {original} and {checkout} with {record}, then retry from the original source revision.")
    base = compatible_base(home, source)
    migrate(home, source, base, publish=None)
    return base


def compatible_base(home, source):
    check_layout(home)
    old_origin = git(home, "remote", "get-url", "origin").stdout.strip()
    new_origin = git(source, "remote", "get-url", "origin").stdout.strip()
    def origin_key(url):
        return url.removeprefix(b"git@github.com:").removeprefix(b"https://github.com/").removesuffix(b".git")
    if origin_key(old_origin) != origin_key(new_origin):
        raise ValueError("Legacy checkout origin differs from the setup source")
    objects = git(source, "rev-parse", "--path-format=absolute", "--git-path", "objects").stdout.strip()
    revision = git(source, "rev-parse", "HEAD").stdout.strip()
    result = subprocess.run(["git", "-C", home, "merge-base", "HEAD", revision], capture_output=True,
                            env=os.environ | {"GIT_ALTERNATE_OBJECT_DIRECTORIES": os.fsdecode(objects)})
    if result.returncode:
        raise ValueError("Legacy checkout and setup source have no verified common history")
    return result.stdout.strip().decode()


def signature(repo):
    # Include refs (branches, tags, stash), HEAD, index stages, staged and unstaged work.
    commands = [
        ("remote", "get-url", "origin"), ("symbolic-ref", "-q", "HEAD"),
        ("show-ref", "--head"), ("ls-files", "--stage", "-z"),
        ("diff", "--no-ext-diff", "--no-textconv", "--binary", "--cached"),
        ("diff", "--no-ext-diff", "--no-textconv", "--binary"),
    ]
    return [git(repo, *args, check=args[0] != "symbolic-ref").stdout for args in commands]


def copy_checkout(home, copy):
    tracked = git(home, "ls-files", "--cached", "-z").stdout
    copy.mkdir(mode=0o700)
    shutil.copytree(home / ".git", copy / ".git", symlinks=True)
    for raw in set(tracked.split(b"\0")) - {b""}:
        name = Path(os.fsdecode(raw))
        old = home / name
        if old.parent.resolve() != old.parent or old.is_dir() and not old.is_symlink():
            raise ValueError(f"Reconcile non-file tracked path {name} before migration")
        if old.exists() or old.is_symlink():
            new = copy / name
            new.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(old, new, follow_symlinks=False)


def verify_checkout(home, copy, before):
    check_layout(copy)
    git(copy, "fsck", "--connectivity-only", "--no-dangling")
    if signature(copy) != before or signature(home) != before:
        raise ValueError("Git history or staged/working edits changed during migration")


def directory_id(path):
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode):
        raise ValueError(f"Expected a directory at {path}")
    return [info.st_dev, info.st_ino]


def migration_record(metadata, recovery, checkout, revision, base):
    return {"original_git": directory_id(metadata), "recovery": directory_id(recovery),
            "checkout": directory_id(checkout), "copied_git": directory_id(checkout / ".git"),
            "source_revision": revision, "merge_base": base}


def migrate(home, source, legacy_base, publish):
    """With no publisher, validate existing destinations without moving any files."""
    metadata = home / ".git"
    if not metadata.exists() and not metadata.is_symlink():
        return
    checkout = home.with_name(home.name + ".setup-checkout")
    recovery = home.with_name(home.name + ".setup-recovery")
    record = home / ".codex-setup/migration.json"
    revision = git(source, "rev-parse", "HEAD").stdout.decode().strip()
    staged = recovery / "checkout"
    collision = (f"Preserve {metadata} in place. Move each existing destination ({recovery}, {checkout}) "
                 "into a new empty private sibling directory, keeping both names and all contents, "
                 "then rerun setup from the reviewed checkout.")
    resuming = os.path.lexists(checkout) or os.path.lexists(recovery)
    if not resuming and publish is None:
        return
    before = signature(home)

    def verified_copy():
        copy = checkout if os.path.lexists(checkout) else staged
        # The journal binds both published directories to the original Git metadata.
        try:
            saved = recovery / "merge-base"
            ready = (record.is_file() and not record.is_symlink()
                     and json.loads(record.read_bytes()) == migration_record(metadata, recovery, copy, revision, legacy_base)
                     and not os.path.lexists(recovery / "git")
                     and (copy == staged or not os.path.lexists(staged))
                     and saved.is_file() and not saved.is_symlink()
                     and saved.read_text().strip() == legacy_base)
        except (OSError, ValueError):
            ready = False
        if not ready:
            raise ValueError(collision)
        try:
            verify_checkout(home, copy, before)
        except (ValueError, subprocess.CalledProcessError) as error:
            raise ValueError(f"{error}. {collision}") from error
        return copy

    if resuming:
        copy = verified_copy()
        if publish is None:
            return
    else:
        with tempfile.TemporaryDirectory(prefix=".codex-migration-", dir=home.parent) as temp:
            stage = Path(temp)
            copy = stage / "checkout"
            copy_checkout(home, copy)
            verify_checkout(home, copy, before)
            (stage / "merge-base").write_text(legacy_base + "\n")
            publish(record, json.dumps(migration_record(metadata, stage, copy, revision, legacy_base)).encode())
            if os.path.lexists(recovery):
                raise ValueError(collision)
            stage.rename(recovery)
        copy = staged
    if copy == staged:
        if os.path.lexists(checkout):
            raise ValueError(collision)
        copy.rename(checkout)
    if verified_copy() != checkout:
        raise ValueError(collision)
    if compatible_base(home, source) != legacy_base:
        raise ValueError("Common history changed during migration. Review both checkouts and retry.")
    metadata.rename(recovery / "git")
    print(f"Preserved tracked work in {checkout}; original Git metadata in {recovery / 'git'}")
