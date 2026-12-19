"""Private, append-only image allowances for the selected Codex Home."""
from contextlib import contextmanager
import fcntl
import json
import os
import re
import stat
import subprocess
import sys

from .image_amount import total_usd, usd
from .private_files import billing_enabled, image_settings, owner_only


def identifier(value):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", value):
        raise ValueError("Use short nonsecret IDs made of letters, numbers, underscores and dashes.")
    return value


def replay(budgets, entry):
    match entry:
        case ["open", name, scope, limit, parallel, *mode] if scope in ("task", "story") and name not in budgets:
            # Earlier journals only recorded explicitly approved allowances.
            if (mode not in ([], ["manual"], ["persistent"]) or total_usd(limit) <= 0
                    or type(parallel) is not int or parallel <= 0):
                raise ValueError
            budgets[identifier(name)] = {"scope": scope, "limit_usd": limit,
                                         "authorization": mode[0] if mode else "manual",
                                         "max_parallel": parallel, "attempts": {}}
        case ["approve", name, limit]:
            budget = lookup(budgets, name)
            if budget["authorization"] != "persistent" or total_usd(limit) != total_usd(budget["limit_usd"]):
                raise ValueError("Confirm the existing persistent allowance and its original total.")
            budget["authorization"] = "manual"
        case ["reserve", name, asset, attempt, maximum, inode] if usd(maximum) > 0:
            attempts = budgets[name]["attempts"]
            if attempt in attempts:
                raise ValueError
            attempts[identifier(attempt)] = {"asset": identifier(asset), "maximum_usd": maximum,
                                              "actual_usd": None, "outcome": None, "inode": inode}
        case ["evidence", name, attempt, data] if isinstance(data, dict):
            row = budgets[name]["attempts"][attempt]
            from .image_result import evidence
            if "evidence" in row or row["actual_usd"] is not None or data != evidence(data):
                raise ValueError
            row["evidence"] = data
        case ["settle", name, attempt, outcome, actual]:
            row = lookup(budgets, name)["attempts"].get(identifier(attempt))
            if not row or row["actual_usd"] is not None:
                raise ValueError("Check the outstanding attempt ID before settling.")
            if row.get("active"):
                raise ValueError("The image helper is still active. Wait for it before reconciliation.")
            if outcome not in ("success", "failed", "rejected", "cancelled"):
                raise ValueError("Confirm the outcome and charge before settling.")
            usd(actual)
            row.update(actual_usd=actual, outcome=outcome)
        case _:
            raise ValueError


def balance(budget):
    rows = budget["attempts"].values()
    reserved = sum(usd(row["maximum_usd"]) for row in rows if row["actual_usd"] is None)
    spent = sum(usd(row["actual_usd"]) for row in rows if row["actual_usd"] is not None)
    limit = budget["limit_usd"]
    remaining = "unlimited" if limit == "unlimited" else format(usd(limit) - reserved - spent, "f")
    return {"spent_usd": format(spent, "f"), "reserved_usd": format(reserved, "f"),
            "remaining_budget_usd": remaining}


def lookup(budgets, name):
    if identifier(name) not in budgets:
        raise ValueError("Recover the original image budget ID.")
    return budgets[name]


def live_file(name, attempt):
    return f"image-active.{name}.{attempt}"


def active(directory, name, attempt, inode):
    fd = os.open(live_file(name, attempt), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    with os.fdopen(fd):
        info = os.fstat(fd)
        if (info.st_ino != inode or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                or info.st_size or not owner_only(info)):
            raise ValueError("Check the changed image lock file before reconciliation.")
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        return False


@contextmanager
def ledger(home, create=False):
    directory = os.open(home / ".private", os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        if not owner_only(os.fstat(directory)):
            raise ValueError("Check the private image directory permissions.")
        flags = os.O_RDWR | os.O_APPEND | os.O_NOFOLLOW | os.O_NONBLOCK
        fd = os.open("image-budget.jsonl", flags | (os.O_CREAT if create else 0), 0o600, dir_fd=directory)
        with os.fdopen(fd, "r+") as stream:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not owner_only(info):
                raise ValueError("Check the private image budget file locally.")
            fcntl.flock(fd, fcntl.LOCK_EX)
            budgets = {}
            try:
                for line in stream:
                    if not line.endswith("\n"):
                        raise ValueError
                    replay(budgets, json.loads(line))
            except (TypeError, KeyError, ValueError):
                raise ValueError("Reconcile the incomplete image budget locally before spending.") from None
            for name, budget in budgets.items():
                for attempt, row in budget["attempts"].items():
                    inode = row.pop("inode")
                    row["active"] = row["actual_usd"] is None and active(directory, name, attempt, inode)

            def append(*entry):
                replay(budgets, entry)
                stream.write(json.dumps(entry) + "\n")
                stream.flush()
                os.fsync(fd)
                os.fsync(directory)

            yield budgets, append, directory
    finally:
        os.close(directory)


def api_settings(home):
    values = image_settings(home)
    if not billing_enabled(values):
        raise ValueError("Paid image requests disabled. Check the private key, integrations and billing settings.")
    return values


def check_allowance(values, scope, limit):
    if (scope not in ("task", "story") or values["IMAGE_BILLING_SCOPE"] not in (scope, "both")
            or not 0 < total_usd(limit) <= total_usd(values["IMAGE_BUDGET_USD"])):
        raise ValueError("Check the authorized scope and amount against the current private settings.")


def command(home, args):
    match args:
        case ["open", scope, name, *limits] if len(limits) <= 2:
            identifier(name)
            values = api_settings(home)
            mode = values["IMAGE_SPENDING_AUTHORIZATION"]
            if mode == "manual" and not limits:
                raise ValueError("Obtain explicit approval and supply the approved total for this task or Story.")
            limit = limits[0] if limits else values["IMAGE_BUDGET_USD"]
            check_allowance(values, scope, limit)
            host_limit = values.get("IMAGE_MAX_PARALLEL", "1")
            parallel = limits[1] if len(limits) == 2 else host_limit
            if not re.fullmatch(r"[1-9][0-9]*", parallel) or int(parallel) > int(host_limit):
                raise ValueError("Check the requested parallel limit against IMAGE_MAX_PARALLEL.")
            with ledger(home, create=True) as (budgets, append, _):
                if name in budgets:
                    raise ValueError("Budget already exists. Show it and reconcile existing reservations.")
                append("open", name, scope, limit, int(parallel), mode)
        case ["approve", name, limit]:
            with ledger(home) as (budgets, append, _):
                values = api_settings(home)
                check_allowance(values, lookup(budgets, name)["scope"], limit)
                if values["IMAGE_SPENDING_AUTHORIZATION"] != "manual":
                    raise ValueError("Only manual mode requires approval of a prior persistent allowance.")
                append(*args)
        case ["show", name]:
            with ledger(home) as (budgets, _, _):
                budget = lookup(budgets, name)
                for row in budget["attempts"].values():
                    if row["actual_usd"] is None:
                        row["next_action"] = "wait" if row["active"] else "reconcile"
                print(json.dumps(budget | balance(budget)))
        case ["settle", name, attempt, outcome, actual]:
            with ledger(home) as (_, append, directory):
                append(*args)
                os.unlink(live_file(name, attempt), dir_fd=directory)
        case _:
            raise ValueError("Use --image-budget open task|story ID [LIMIT_USD [MAX_PARALLEL]], "
                             "approve ID LIMIT_USD, show ID or "
                             "settle ID ATTEMPT success|failed|rejected|cancelled ACTUAL_USD.")


def authorized_image(home, args):
    if len(args) < 5:
        raise ValueError("Use --authorized-image ID ASSET ATTEMPT MAX_USD [direct] generate|edit ...")
    name, asset, attempt, maximum, *args = args
    plan = None
    if args[0] == "direct":
        if "-h" in args or "--help" in args:
            raise ValueError("Use --image-preview for direct client help.")
        from .image_request import prepare
        plan = prepare(home, args[1:])
    else:
        # argparse in the installed helper also accepts unambiguous flag prefixes.
        preview = any(arg == "-h" or arg.startswith("--") and ("--dry-run".startswith(arg) or "--help".startswith(arg))
                      for arg in args)
        if not args or args[0] not in ("generate", "edit") or preview:
            raise ValueError("Use generate or edit for an authorized request. Run previews directly without credentials.")
        helper = home / "skills/.system/imagegen/scripts/image_gen.py"
        if not helper.is_file() or helper.resolve() != helper:
            raise ValueError("Check the installed imagegen helper before making an authorized request.")
    identifier(asset)
    identifier(attempt)
    with ledger(home) as (budgets, append, directory):
        values = api_settings(home)
        key = values["OPENAI_API_KEY"]
        if plan and (key in plan.inputs["prompt"] or key in json.dumps(plan.settings)):
            raise ValueError("Keep the API key out of image request inputs.")
        budget = lookup(budgets, name)
        if budget["authorization"] == "persistent" and values["IMAGE_SPENDING_AUTHORIZATION"] != "persistent":
            raise ValueError("Obtain manual approval, then use --image-budget approve ID LIMIT_USD.")
        check_allowance(values, budget["scope"], budget["limit_usd"])
        if not 0 < usd(maximum) <= total_usd(balance(budget)["remaining_budget_usd"]):
            raise ValueError("Check prior attempts, unresolved charges and remaining image allowance.")
        running = sum(row["active"] for entry in budgets.values() for row in entry["attempts"].values())
        if running >= min(budget["max_parallel"], int(values.get("IMAGE_MAX_PARALLEL", "1"))):
            raise ValueError("Wait for a free image slot before requesting another image.")
        attempts = budget["attempts"]
        if attempt in attempts or any(row["asset"] == asset and row["actual_usd"] is None
                                      for row in attempts.values()):
            raise ValueError("Reconcile pending charges for this asset and use a fresh attempt ID.")
        # The helper inherits only this empty lock file. If its launcher dies,
        # the request still counts until the last holder exits.
        flags = os.O_CREAT | os.O_EXCL | os.O_RDONLY
        slot = os.fdopen(os.open(live_file(name, attempt), flags, 0o600, dir_fd=directory))
        fcntl.flock(slot, fcntl.LOCK_EX)
        append("reserve", name, asset, attempt, maximum, os.fstat(slot.fileno()).st_ino)
    # Do not inherit endpoints, proxies, project settings or Python search paths.
    # A helper or SDK failure can include credential fragments in diagnostics.
    with slot:
        if plan:
            from .image_result import dispatch

            def record(data):
                with ledger(home) as (_, append, _):
                    append("evidence", name, attempt, data)

            return dispatch(plan, slot, key, record)
        result = subprocess.run([sys.executable, "-I", helper, *args], env={"OPENAI_API_KEY": key},
                                pass_fds=(slot.fileno(),), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if result.returncode:
        raise ValueError("Image helper failed. Check output and reconcile any charge before retrying.")
