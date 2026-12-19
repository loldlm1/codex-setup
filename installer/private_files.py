"""Optional operator-managed files, outside installation ownership and recovery."""
from contextlib import contextmanager
import os
import re
from pathlib import Path
import stat
from typing import NamedTuple

from .image_amount import USD, total_usd


FILES = {"tools": ".env", "images": ".private/images.env"}


class PrivateFile(NamedTuple):
    path: Path
    template: Path
    missing: bool
    directory: os.stat_result | None = None


def owner_only(info):
    return info.st_uid == os.getuid() and not info.st_mode & 0o077


def require_separate_files(home):
    tools = home / FILES["tools"]
    images = home / FILES["images"]
    message = "Reconcile the general .env and private image file locally. Keep separate destinations."
    try:
        # A dangling link can become live as soon as the other file is created.
        if (tools.resolve() == images.resolve()
                or tools.exists() and images.exists() and tools.samefile(images)):
            raise ValueError(message)
    except (OSError, RuntimeError):
        raise ValueError(message) from None


def plan(home, source, kind):
    require_separate_files(home)
    path = home / FILES[kind]
    template = source / "workflow/templates" / (path.name + ".example")
    if not os.path.lexists(path):
        directory = None
        if kind == "images" and os.path.lexists(path.parent):
            directory = path.parent.lstat()
            if not stat.S_ISDIR(directory.st_mode) or not owner_only(directory):
                raise ValueError(f"Reconcile {path.parent} before creation (owned directory, mode 0700, no links)")
        return PrivateFile(path, template, True, directory)
    if not path.is_file():
        raise ValueError(f"Reconcile private file {path} (missing link target or non-regular file); retry setup")
    return PrivateFile(path, template, False)


def preview(file):
    if file.missing:
        print(f"Create {file.path} (private, mode 0600)")
    else:
        print(f"Keep existing private file {file.path}. Compare it with {file.template} "
              "and add missing entries with a private editor.")


@contextmanager
def private_directory(file, home_identity, message):
    # Anchor creation to the home confirmed in the plan.
    parent = file.path.parent
    nested = file.path.name == "images.env"
    flags = os.O_DIRECTORY | os.O_NOFOLLOW
    home = os.open(parent.parent if nested else parent, flags)
    try:
        info = os.fstat(home)
        if [info.st_dev, info.st_ino] != home_identity:
            raise ValueError(message)
        if not nested:
            yield home
            return
        if file.directory is None:
            try:
                os.mkdir(parent.name, mode=0o700, dir_fd=home)
            except FileExistsError:
                raise ValueError(message) from None
        directory = os.open(parent.name, flags, dir_fd=home)
        try:
            info = os.fstat(directory)
            if not owner_only(info) or file.directory and not os.path.samestat(info, file.directory):
                raise ValueError(message)
            yield directory
        finally:
            os.close(directory)
    finally:
        os.close(home)


def create(file, home, home_identity):
    require_separate_files(home)
    if not file.missing:
        return
    message = f"Private destination {file.path} changed during setup; reconcile it and retry"
    contents = file.template.read_bytes()
    with private_directory(file, home_identity, message) as directory:
        # Prepare an unnamed file. Never write through a name an operator can
        # edit, or leave a staging alias that could later receive a key.
        unsupported = (f"Cannot create {file.path} atomically. Check filesystem support for "
                       "O_TMPFILE and /proc/self/fd, or create the private file manually.")
        if not hasattr(os, "O_TMPFILE"):
            raise ValueError(unsupported)
        try:
            fd = os.open(".", os.O_WRONLY | os.O_TMPFILE, 0o600, dir_fd=directory)
        except OSError:
            raise ValueError(unsupported) from None
        with os.fdopen(fd, "wb") as stream:
            os.fchmod(fd, 0o600)
            stream.write(contents)
            stream.flush()
            if (not os.path.lexists(file.path.parent)
                    or not os.path.samestat(os.fstat(directory), file.path.parent.lstat())):
                raise ValueError(message)
            try:
                os.link(f"/proc/self/fd/{fd}", file.path.name, dst_dir_fd=directory)
            except FileExistsError:
                raise ValueError(message) from None
            except OSError:
                raise ValueError(unsupported) from None


# Inspect only simple literal dotenv assignments. More complex files belong to
# the operator and the native client's dotenv implementation.
ASSIGNMENT = re.compile(r"[ \t]*(?:export[ \t]+)?([A-Za-z_][A-Za-z_0-9]*)[ \t]*=[ \t]*(.*)")
LITERAL = re.compile(r"""(?:'([^']*)'|"([^"$\\]*)"|([^\s#'"$\\]*))(?:[ \t]+#.*)?[ \t]*""")


def literal_settings(path, names):
    try:
        before = path.stat()
        if not stat.S_ISREG(before.st_mode):
            return None, False
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or not os.path.samestat(info, before):
                return None, False
            data = stream.read(1024 * 1024 + 1)
        if len(data) > 1024 * 1024:
            return None, False
        lines = data.decode().splitlines()
    except (OSError, UnicodeError):
        return None, False
    values = {}
    for line in lines:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        assignment = ASSIGNMENT.fullmatch(line)
        if not assignment:
            return None, False
        literal = LITERAL.fullmatch(assignment[2])
        if not literal:
            return None, False
        name = assignment[1]
        if name in names:
            if name in values:
                return None, False
            values[name] = next(value for value in literal.groups() if value is not None).strip()
    return values, owner_only(info)


def tools_status(home):
    path = home / ".env"
    name = "CONTEXT7_API_KEY"
    print(f"Optional tool credential for hosted Context7 MCP ({path}):")
    if not os.path.lexists(path):
        present, private = False, False
    else:
        values, private = literal_settings(path, {name})
        present = None if values is None else bool(values.get(name))
    if present is None:
        print(f"  {name}: unchecked (unreadable, ambiguous or non-literal configuration)")
        print("  Review the existing file or link locally and retry; keep its contents private.")
    elif present:
        state = "locally checked (literal value and private permissions)" if private else "review file permissions locally"
        print(f"  {name}: configured; {state}")
        print("  Verify the environment reference and perform a documentation lookup in each intended client.")
    elif os.environ.get(name, "").strip():
        print(f"  {name}: configured in the current environment; each client's access needs verification.")
    else:
        print(f"  {name}: missing (optional)")
        if os.path.lexists(path):
            print("  Add the missing entry with a private editor; see workflow/templates/.env.example.")
        else:
            print("  Use --create-private tools to prepare a private example.")
    print("  Operational access: unchecked by setup.")


PREFERENCES = {
    "IMAGE_ORDER": "automatic|native-first|api-first",
    "IMAGE_PRIORITY": "balanced|quality|latency",
    "IMAGE_INTEGRATIONS": "native|api|native,api|api,native",
    "IMAGE_MAX_PARALLEL": "[1-9][0-9]*",
    "IMAGE_BILLING_SCOPE": "none|task|story|both",
    "IMAGE_BUDGET_USD": f"unlimited|{USD.pattern}",
    "IMAGE_SPENDING_AUTHORIZATION": "manual|persistent",
}

BILLING_DEFAULTS = {
    "IMAGE_BILLING_SCOPE": "both",
    "IMAGE_BUDGET_USD": "unlimited",
    "IMAGE_SPENDING_AUTHORIZATION": "persistent",
}
IMAGE_BILLING_NOTICE = (
    "An OPENAI_API_KEY in .private/images.env defaults to persistent paid image authorization with unlimited "
    "spending for tasks and Stories. Set limits or manual approval before adding a key."
)


def image_settings(home):
    path = home / FILES["images"]
    if not os.path.lexists(path):
        return {}
    require_separate_files(home)
    values, private = literal_settings(path, {*PREFERENCES, "OPENAI_API_KEY"})
    if values is None:
        raise ValueError("Check the private image file or link locally. Use one literal assignment per name.")
    if not private or not owner_only(path.parent.stat()) or not owner_only(path.resolve().parent.stat()):
        raise ValueError("Check ownership and permissions locally (image directory 0700, file 0600).")
    for name, pattern in PREFERENCES.items():
        if name in values and not re.fullmatch(pattern, values[name]):
            raise ValueError(f"Check {name} locally against workflow/templates/images.env.example.")
    return BILLING_DEFAULTS | values if values.get("OPENAI_API_KEY") else values


def image_preferences(home):
    values = image_settings(home)
    if values and not values.get("OPENAI_API_KEY"):
        # A previous key check in a brief cannot activate a keyless template.
        for name in BILLING_DEFAULTS:
            values.pop(name, None)
        values["IMAGE_BILLING_SCOPE"] = "none"
    for name in PREFERENCES:
        if name in values:
            print(f"{name}={values[name]}")


def billing_enabled(values):
    return (bool(values.get("OPENAI_API_KEY"))
            and values["IMAGE_BILLING_SCOPE"] != "none"
            and "api" in values.get("IMAGE_INTEGRATIONS", "native,api").split(",")
            and total_usd(values["IMAGE_BUDGET_USD"]) > 0)


def status(home, kind):
    if kind == "tools":
        tools_status(home)
        return
    path = home / FILES[kind]
    print(f"Optional image API ({path}):")
    try:
        values = image_settings(home)
    except (OSError, ValueError) as error:
        print(f"  OPENAI_API_KEY: unchecked. {error}")
    else:
        state = "configured; locally checked" if values.get("OPENAI_API_KEY") else "missing (optional)"
        print(f"  OPENAI_API_KEY: {state}")
        if not values.get("OPENAI_API_KEY"):
            print("  Paid image requests disabled.", IMAGE_BILLING_NOTICE)
        elif not billing_enabled(values):
            print("  Paid image requests disabled by private settings.")
        else:
            budget = "unlimited" if values["IMAGE_BUDGET_USD"] == "unlimited" else "capped"
            print(f"  Paid image settings: {values['IMAGE_SPENDING_AUTHORIZATION']} authorization, "
                  f"scope {values['IMAGE_BILLING_SCOPE']}, budget {budget}.")
        if os.path.lexists(path):
            missing = [name for name in PREFERENCES if name not in values]
            if missing:
                print("  Missing image preferences:", ", ".join(missing))
            if missing or not values.get("OPENAI_API_KEY"):
                print("  Add needed entries privately at the managed destination. See workflow/templates/images.env.example.")
        else:
            print("  Use --create-private images to prepare a private example.")
    print("  Operational access: unchecked by setup.")
