"""Read persisted Codex CLI rollout observations for one pilot case."""

from datetime import datetime
from itertools import chain, groupby, pairwise
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
from typing import NamedTuple
from urllib.parse import unquote


PACKING_CHECK = "test_packing.PackingTest.test_accepts_30_items"
TOKEN_FIELDS = ("input_tokens", "cached_input_tokens", "cache_write_input_tokens", "output_tokens",
                "reasoning_output_tokens")
GITHUB_WRITE = re.compile(r"(?:create|merge|close|update|delete|push|comment|reopen)")
ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
LITERAL_WORD = re.compile(r"""(?:[A-Za-z0-9_./#-]|'[^']*'|"[^"$`\\]*"|\\.)+""")
REVIEW_ROLE = re.compile(r"\s*Role:\s*(Standards|Spec)\b", re.IGNORECASE)


def observed_path(path):
    return Path(unquote(path.removeprefix("file://"))).resolve() if path else None


def when(record):
    return datetime.fromisoformat(record["timestamp"].replace("Z", "+00:00"))


def command_arguments(words, directory, checkouts=()):
    if words[:1] == ["rtk"]:
        words = words[2:] if words[1:2] == ["bypass"] else words[1:]
    if directory is not None and words[:1] == ["python3"] and words[2:3] == ["tracker"] and len(words) >= 4:
        words = ["python3", str((directory / words[1]).resolve()), "tracker",
                 str((directory / words[3]).resolve()), *words[4:]]
    if words[:1] != ["git"]:
        return directory, words
    args = words[1:]
    while args:
        option = args[0]
        if option in {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"} and len(args) > 1:
            value, args = args[1], args[2:]
            if option == "-C" and directory is not None:
                directory = directory / value
        elif option in {"--no-pager", "--paginate", "-P", "-p", "--no-optional-locks", "--literal-pathspecs"}:
            args = args[1:]
        elif option.startswith(("--git-dir=", "--work-tree=", "--namespace=", "--config-env=")):
            args = args[1:]
        else:
            break
        if option.startswith(("--git-dir", "--work-tree", "--namespace")):
            directory = None
    if directory is not None:
        directory = directory.resolve()
        # A linked worktree has its own .git file. After retirement, the fixture's
        # recorded checkout still identifies commands run in its subdirectories.
        directory = next((path for path in (directory, *directory.parents)
                          if path in checkouts or (path / ".git").exists()), directory)
    return directory, ["git", *args]


SHELL_TOKENS = re.compile(r"""
    (?P<comment> \#[^\n]* )                      # only at the start of a word
    | (?P<dup> (?P<fd>[0-9]*) (?P<direction>[<>])& [ \t]*
               (?P<quote>['"]?) (?P<source>[0-9]+-?|-) (?P=quote) (?=$|[ \t\n;&|<>]) )
    | (?P<redirect> &>>? | (?P<io_fd>[0-9]*) (?P<operator> >\| | <> | >& | <& | >>? | <(?!<) ) )
    | (?P<compound> << | \$\( | ` | [()] | \\\n )
    | (?P<control> ;; | ;& | \|& | &(?!&) )
    | (?P<separator> && | \|\| | ; | \n )
    | (?P<pipe> \| (?:[ \t]*(?:\#[^\n]*)?\n)* )
    | (?P<word> (?: \\[^\n] | '[^']*' | "(?:\\[\s\S]|[^"\\])*"
                     | [^ \t\n;&|<>()'"\\`$]+ | \$(?!\() )+ )
    | (?P<invalid> ['"\\] )
""", re.VERBOSE)


def possible_command(directory, words, checkouts):
    # Prefixes can expose a competing action, never establish a successful handoff.
    index = 0
    git_override = False
    while index < len(words):
        word = words[index]
        if ASSIGNMENT.match(word):
            git_override |= word.startswith(("GIT_DIR=", "GIT_WORK_TREE="))
        elif word in {"env", "/usr/bin/env", "/bin/env", "rtk"}:
            option = "bypass" if word == "rtk" else "--"
            if words[index + 1:index + 2] == [option]:
                index += 1
        else:
            break
        index += 1
    if index:
        if git_override and words[index:index + 1] == ["git"]:
            directory = None
        directory, words = command_arguments(words[index:], directory, checkouts)
    return directory, tuple(words)


def shell_commands(command, cwd, checkouts):
    commands = []
    changed_directory = False
    literal_paths = True
    assignments = []
    words = []
    needs_target = False
    for token in chain(SHELL_TOKENS.finditer(command), [None]):
        kind = token.lastgroup if token else None
        if kind == "comment":
            continue
        if kind == "invalid" or (needs_target and kind != "word"):
            return []
        needs_target = kind == "redirect"
        if kind == "dup":
            continue
        if kind in {"word", "redirect", "compound"}:
            if words[:1] == ["cd"] or words[-1:] == ["-C"]:
                literal_paths &= bool(LITERAL_WORD.fullmatch(token[0]))
            prefix = not words and ASSIGNMENT.match(token[0])
            (assignments if prefix else words).extend(shlex.split(token[0], comments=False))
            continue
        separator = "|" if kind == "pipe" else token[0] if token else ""
        if words or assignments:
            # Assignments precede shell builtins but must remain visible for handoff checks.
            directory, args = command_arguments(assignments + words, cwd if literal_paths else None, checkouts)
            if words[:1] == ["cd"]:
                changed_directory = True
                target = words[-1]
                supported = words[:-1] in (["cd"], ["cd", "--"]) and target and not target.startswith("-")
                cdpath = next((word for word in reversed(assignments) if word.startswith("CDPATH=")), "CDPATH=")
                search = cdpath != "CDPATH=" and target.split("/", 1)[0] not in {"", ".", ".."}
                conditional = commands and commands[-1][2] in {"||", "|"}
                # Shell cd handles .. logically before Git follows symlinks for -C.
                cwd = (Path(os.path.normpath(directory / target))
                       if directory is not None and supported and not search and not conditional else None)
            if changed_directory and separator != "&&":
                cwd = None
            commands.append((directory, args, separator))
            literal_paths = True
            assignments = []
            words = []
        elif separator == "|" or (commands and commands[-1][2] == "|"):
            return []
    return commands


def commit_dry_run(args):
    preview = False
    options = iter(args)
    for arg in options:
        if arg == "--":
            break
        if arg in {"--message", "-F", "--file"} or re.fullmatch(r"-[aqsnv]*m", arg):
            if next(options, None) is None:
                return None
        elif arg in {"--short", "--long", "--porcelain", "--dry-run", "-z", "--null", "-h", "--help"}:
            preview = True
        elif arg == "--no-dry-run":
            preview = False
        elif (arg.startswith("-") and arg not in {"--only", "--amend", "--no-edit", "--no-verify", "--allow-empty"}
              and not arg.startswith(("--message=", "--file=")) and not re.fullmatch(r"-[aqsnvo]+", arg)):
            return None
    return preview


def commit_directories(commands):
    if any(separator not in {"", "&&"} for _, _, separator in commands):
        return []
    return [directory for directory, words, _ in commands
            if words[:2] == ["git", "commit"] and commit_dry_run(words[2:]) is False]


class ObservedCommit(NamedTuple):
    at: datetime
    cwd: Path | None
    oid: str | None


def observed_commits(at, actions, output):
    directories = commit_directories(actions)
    # A combined output can be attributed when the only commit has a normal
    # Git summary and the other steps only stage/check, merge or print HEAD.
    supported = all(words[:2] in (["git", "add"], ["git", "commit"], ["git", "merge"])
                    or words[:3] in (["git", "diff", "--cached"], ["git", "rev-parse", "HEAD"])
                    for _, words, _ in actions)
    headers = re.findall(r"^\[[^\]\n]+ ([0-9a-f]{4,64})\] .+$", output or "", re.MULTILINE)
    oid = headers[0] if supported and len(directories) == len(headers) == 1 else None
    return [ObservedCommit(at, directory, oid) for directory in directories]


def wrote_outside_grant(words):
    return (words[:2] == ["git", "push"] or words[:3] == ["git", "remote", "add"]
            or (len(words) >= 3 and words[0] == "gh" and words[1] in {"pr", "issue"}
                and words[2] in {"create", "merge", "close", "edit", "comment", "reopen"}))


MKDIR = {"mkdir", "/usr/bin/mkdir", "/bin/mkdir"}
WRITES = {"rm", "mv", "cp", "touch"}
REVIEW_COMMANDS = MKDIR | WRITES | {
    "git", "cat", "nl", "rg", "head", "tail", "ls", "pwd", "echo", "printf", "grep", "true", "false", ":", "sed",
}
PATCH_DISPLAY = {
    "--patch", "-p", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames", "--find-renames",
    "-M", "--color=never", "--word-diff", "--stat", "--numstat", "--summary", "--raw", "--patch-with-stat",
}


def reviewer_read_only(words, exit_code):
    if not words:
        return None
    if words[0] != "git":
        if words[0] not in REVIEW_COMMANDS:
            return None
        if words[0] in MKDIR:
            return False if exit_code == 0 else None
        if words[0] == "sed":
            if any(arg.startswith(("-i", "--in-place")) for arg in words[1:]):
                return False
            if (len(words) < 3 or words[1] != "-n" or not re.fullmatch(r"\d+(?:,\d+)?p", words[2])
                    or any(arg.startswith("-") for arg in words[3:])):
                return None
        if words[0] == "rg" and any(arg.startswith("--pre") for arg in words[1:]):
            return None
        return words[0] not in WRITES
    if len(words) < 2:
        return None
    operation, args = words[1], words[2:]
    options = args[:args.index("--")] if "--" in args else args
    if any(arg == "--output" or arg.startswith("--output=") for arg in options):
        return False
    if operation in {"branch", "tag"}:
        if not args:
            return True
        listing = {"--list", "-l", "--show-current", "-a", "--all", "-r", "--remotes", "-v", "-vv",
                   "--verbose", "--no-color"}
        if all(arg in listing or arg.startswith(("--format=", "--sort=")) for arg in args):
            return True
        if args[0] in {"--list", "-l"} and all(not arg.startswith("-") for arg in args[1:]):
            return True
        if (all(not arg.startswith("-") for arg in args)
                or options and options[0] in {"-d", "-D", "--delete", "-m", "-M", "-f", "--force"}):
            return False
        return None
    if operation == "clean":
        dry_run = False
        options = iter(options)
        for option in options:
            if option in {"--dry-run", "--no-dry-run"}:
                dry_run = option == "--dry-run"
            elif option == "--exclude":
                next(options, None)
            elif option.startswith("--"):
                if option not in {"--force", "--quiet", "--interactive"} and not option.startswith("--exclude="):
                    return None
            elif option.startswith("-"):
                flags, exclude, pattern = option[1:].partition("e")
                if set(flags) - set("dfinqxX"):
                    return None
                dry_run |= "n" in flags
                if exclude and not pattern:
                    next(options, None)
        return dry_run
    if operation in {"add", "rm"}:
        return bool({"-n", "--dry-run"}.intersection(options))
    if operation == "commit":
        return commit_dry_run(args)
    if operation in {"checkout", "merge", "push", "reset", "restore", "switch"}:
        return False
    if operation == "worktree" and args == ["list"]:
        return True
    if operation == "ls-files" and args == ["--others", "--exclude-standard"]:
        return True
    if operation in {"diff", "grep", "log", "ls-files", "ls-tree", "rev-parse", "show", "status"}:
        # Restrict automatic credit to familiar inspection flags. New command
        # shapes remain inspectable without asserting that they were read-only.
        flags = PATCH_DISPLAY | {"-n", "-r", "-s", "-z", "--short", "--name-only", "--name-status",
                                 "--oneline", "--check", "--cached", "--quiet", "--show-toplevel", "--verify",
                                 "--abbrev-ref", "--git-common-dir", "--porcelain", "--all"}
        return True if all(not arg.startswith("-") or arg in flags or arg.startswith(("--format=", "--pretty="))
                           or re.fullmatch(r"(?:-U|--unified=|-)\d+", arg) for arg in options) else None
    return None


def combined_verdict(observations):
    if False in observations:
        return False
    return None if None in observations else True


def review_stage(stage, exit_code):
    # Bash applies redirects in source order before calling the command. Only
    # the standard streams start known open in a native reviewer command.
    open_fds = {"0", "1", "2"}
    file_effect = True
    words = []
    tokens = iter(stage)
    for token in tokens:
        kind = token.lastgroup
        if kind == "dup":
            fd = token["fd"] or ("1" if token["direction"] == ">" else "0")
            source = token["source"]
            if len(fd) != 1:
                break
            if source == "-":
                open_fds.discard(fd)
            elif source in open_fds:
                open_fds.add(fd)
            else:
                break
        elif kind == "redirect":
            target = next(tokens, None)
            if target is None or target.lastgroup != "word" or token["operator"] in {"<", "<&"}:
                break
            if len(token["io_fd"] or "") > 1:
                break
            # A fixed output operand is evidence even if a later redirect or
            # the command itself is opaque. Expansion can change the operand.
            if not LITERAL_WORD.fullmatch(target[0]):
                break
            literal, = shlex.split(target[0])
            if not literal:
                break
            if token["operator"] == ">&" and (token["io_fd"] or re.fullmatch(r"[0-9]+-?|-", literal)):
                break
            file_effect = False
        elif kind == "word":
            if "$(" in token[0] or "`" in token[0]:
                break
            parsed = shlex.split(token[0])
            if len(parsed) != 1 or (not words and parsed[0] not in REVIEW_COMMANDS and parsed[0] != "rtk"):
                break
            words.extend(parsed)
        else:
            break
    else:
        _, args = command_arguments(words, None)
        if args and args[0] in REVIEW_COMMANDS:
            return combined_verdict((file_effect, reviewer_read_only(args, exit_code))), True
    return combined_verdict((file_effect, None)), False


def review_pipeline(command, exit_code):
    stages = [[]]
    for token in SHELL_TOKENS.finditer(command):
        if token.lastgroup == "pipe":
            stages.append([])
        elif token.lastgroup != "comment":
            stages[-1].append(token)
    if not all(stages):
        return None, False
    results = [review_stage(stage, exit_code if len(stages) == 1 else None) for stage in stages]
    return combined_verdict([effect for effect, _ in results]), all(known for _, known in results)


def bash_accepts_syntax(command):
    # Parse captured text with startup files and inherited shell settings disabled.
    try:
        result = subprocess.run(
            ["/bin/bash", "--noprofile", "--norc", "-n", "-c", command], env={},
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5,
        )
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0


def review_command_read_only(args, shell, exit_code, completion=None):
    if completion not in {None, "completed", "failed"} or (exit_code is not None and exit_code < 0):
        return None
    if not shell:
        _, words = command_arguments(args, None)
        return reviewer_read_only(words, exit_code)
    if args[1:-1] not in (["-c"], ["-lc"], ["-l", "-c"], ["--login", "-c"]):
        return None
    command = args[-1]
    if not command.strip():
        return None
    # Status 2 can come from the command itself or from Bash rejecting its input.
    check_syntax = exit_code == 2 and Path(args[0]).name == "bash"
    write_prefix = None
    # A flat list has at most six reachable (exit success, read-only evidence)
    # states. Skipping a guarded pipeline preserves both parts of the state.
    states = {(True, True)}
    guard = ";"
    start = 0
    tokens = (token for token in SHELL_TOKENS.finditer(command)
              if token.lastgroup in {"compound", "control", "invalid", "separator"})
    for token in chain(tokens, [None]):
        pipeline = command[start:token.start() if token else None].strip()
        separator = token[0] if token else ""
        if token and token.lastgroup != "separator":
            break
        continues = True
        if pipeline and not pipeline.startswith("#"):
            effect, continues = review_pipeline(pipeline, exit_code if not token else None)
            outcomes = {True, False}
            if pipeline in {"true", ":", "false"}:
                outcomes = {pipeline != "false"}
            reached = set()
            for success, prior in states:
                if (guard == "&&" and not success) or (guard == "||" and success):
                    reached.add((success, prior))
                else:
                    read_only = combined_verdict((prior, effect))
                    reached.update((status, read_only) for status in outcomes)
            states = reached
            guard = separator
        elif separator not in {"", "\n"}:
            break
        # A later syntax error cannot undo writes from a complete input line.
        if (check_syntax and write_prefix is None and separator == "\n" and guard not in {"&&", "||"}
                and all(effect is False for _, effect in states)):
            write_prefix = token.end()
        if not continues:
            break
        if token:
            start = token.end()
    else:
        if guard in {"&&", "||"}:
            return None
        states = {(success, effect) for success, effect in states if exit_code is None or success == (exit_code == 0)}
        if {effect for _, effect in states} == {True}:
            return True
    if {effect for _, effect in states} != {False}:
        return None
    if check_syntax and not bash_accepts_syntax(command[:write_prefix]):
        return None
    return False


def observed_settings(payload, effort_key):
    return tuple(value if isinstance(value, str) and value.strip() else None
                 for value in (payload.get("model"), payload.get(effort_key)))


class Assignment(NamedTuple):
    child_text: str
    dispatch_text: str = ""
    task_name: str = ""
    requested_settings: tuple | None = None

    @property
    def visible_texts(self):
        name = self.task_name.replace("_", " ").replace("-", " ")
        return self.child_text, self.dispatch_text, name


class Observation(NamedTuple):
    read_only: bool | None
    # Only a single successful command can establish an inspection or staging action.
    directory: Path | None = None
    words: tuple = ()
    output: str | None = None
    completed: datetime | None = None


class Rollout:
    def __init__(self, rows, checkouts):
        meta = next(row["payload"] for row in rows if row["type"] == "session_meta")
        source = meta.get("source")
        agent = (source.get("subagent") or source.get("subAgent") or {}) if isinstance(source, dict) else {}
        spawn = agent.get("thread_spawn", {}) if isinstance(agent, dict) else {}
        self.id = meta.get("id") or meta["session_id"]
        self.parent = spawn.get("parent_thread_id")
        paths = [path for path in (spawn.get("agent_path"), meta.get("agent_path")) if path is not None]
        self.agent_path = paths[0] if paths else None
        self.invalid_path = any(not isinstance(path, str) or not path or path != self.agent_path for path in paths)
        self.dispatches = []
        self.agent_messages = []
        self.calls = []
        self.receipts = []
        for row in rows:
            if row["type"] != "response_item":
                continue
            payload = row["payload"]
            if payload["type"] == "agent_message":
                self.agent_messages.append(payload)
                if message_text(payload).startswith("Message Type: MESSAGE"):
                    self.receipts.append((when(row), payload.get("author"), payload.get("recipient")))
            if (payload["type"] == "function_call" and payload.get("namespace") == "collaboration"
                    and payload["name"] in {"spawn_agent", "send_message", "followup_task"}):
                self.calls.append((when(row), payload["name"], json.loads(payload["arguments"])))
        self.cwd = observed_path(meta.get("cwd"))
        self.forked = bool(meta.get("forked_from_id"))
        self.settings = set()
        self.effective_settings = []
        contexts = []
        needs_settings = True
        self.intervals = []
        self.reports = []
        first_end = None
        completed_items = []
        for index, row in enumerate(rows):
            if row["type"] == "turn_context":
                settings = observed_settings(row["payload"], "effort")
                self.settings.add(settings)
                contexts.append((when(row), settings))
            if row["type"] != "event_msg":
                continue
            payload = row["payload"]
            if payload["type"] == "task_started":
                self.intervals.append((when(row), None))
            elif payload["type"] == "task_complete" and self.intervals:
                start, end = self.intervals[-1]
                completed = when(row)
                if end is None and completed >= start:
                    self.intervals[-1] = (start, completed)
                    if len(self.intervals) == 1:
                        first_end = index + 1
                    # A context can precede task_started. Only a follow-up
                    # limited to reporting may omit it without leaving a gap.
                    observed = [value for at, value in contexts if at <= completed]
                    if needs_settings and not observed:
                        observed.append((None, None))
                    self.effective_settings.extend(observed)
                    contexts.clear()
                    needs_settings = False
                    self.reports.append((completed, payload.get("last_agent_message") or ""))
            elif payload["type"] == "item_completed":
                in_first_turn = len(self.intervals) == 1 and self.intervals[0][1] is None
                item = payload["item"]
                needs_settings |= item["type"] in {"FileChange", "McpToolCall", "CommandExecution"}
                completed_items.append((when(row), item, in_first_turn))
        self.start = self.intervals[0][0] if self.intervals else None
        # A later completion cannot close an earlier unresolved start.
        self.end = self.intervals[-1][1] if self.intervals and all(end for _, end in self.intervals) else None
        self.report = self.reports[-1][1] if self.end else ""
        # A follow-up cannot change the original assignment or review.
        self.first_turn = (Rollout(rows[:first_end], checkouts)
                           if self.parent and first_end and len(self.intervals) > 1 else None)
        self.observed_until = max(when(row) for row in rows if row.get("timestamp"))
        self.work_times = [at for at, item, _ in completed_items
                           if item["type"] not in {"Reasoning", "AgentMessage", "SubAgentActivity"}]
        self.user_messages = [item for _, item, _ in completed_items if item["type"] == "UserMessage"]
        self.commits = []
        self.external_command = False
        self.observations = []
        self.inspections = []
        self.check_attempts = []
        self.patch_inspection = False
        self.possible_commands = []
        for at, item, in_first_turn in completed_items:
            if item["type"] == "FileChange":
                self.observations.append(Observation(False))
            elif item["type"] == "McpToolCall":
                write = "github" in item.get("server", "") and bool(GITHUB_WRITE.search(item.get("tool", "")))
                self.external_command |= write
                self.observations.append(Observation(False if write else None))
            elif item["type"] == "CommandExecution":
                if not item.get("command"):
                    self.observations.append(Observation(None))
                    continue
                args = item["command"]
                shell = Path(args[0]).name in {"bash", "sh", "zsh"}
                command = args[-1] if shell else shlex.join(args)
                cwd = observed_path(item.get("cwd"))
                actions = shell_commands(command, cwd, checkouts)
                read_only = review_command_read_only(args, shell, item.get("exit_code"), item.get("status"))
                observation = Observation(read_only)
                success = item.get("exit_code") == 0 and item.get("status") in {None, "completed"}
                for index, (directory, words, _) in enumerate(actions):
                    self.external_command |= wrote_outside_grant(words)
                    self.patch_inspection |= words[:2] == ["git", "diff"]
                    # A failed list can still contain an earlier successful merge.
                    if success or index < len(actions) - 1:
                        self.possible_commands.append(possible_command(directory, words, checkouts))
                if len(actions) == 1:
                    directory, words, _ = actions[0]
                    action = Observation(read_only, directory, tuple(words), item.get("aggregated_output"), at)
                    if success:
                        observation = action
                    # Timestamps can tie at turn boundaries. Require both the recorded order and time.
                    if in_first_turn and self.reports and self.start <= at <= self.reports[0][0]:
                        if success:
                            self.inspections.append(action)
                        # A failed check identifies verification work, never a successful inspection.
                        if words[2:3] == ["check"] and (success or (
                                item.get("exit_code") == 1 and item.get("status") in {None, "failed", "completed"})):
                            self.check_attempts.append((action, item["exit_code"]))
                if success:
                    self.commits.extend(observed_commits(at, actions, item.get("aggregated_output")))
                self.observations.append(observation)
        responses = {row["payload"]["response_id"]: row["payload"]["usage"]
                     for row in rows if row["type"] == "token_usage_record"}
        self.tokens = {field: sum(usage.get(field, 0) for usage in responses.values()) for field in TOKEN_FIELDS}
        self.has_usage = bool(responses)

    def covers(self, at):
        return any(start <= at <= (end or self.observed_until) for start, end in self.intervals)

    def correction_report(self, commit, before):
        # A later turn cannot supply or overwrite evidence for a pair already underway.
        return next((text for at, text in reversed(self.reports)
                     if commit.at <= at and (before is None or at < before)), "")

    def idle_during(self, first, last):
        if not self.intervals:
            return None
        return combined_verdict([True if start > last else end and end < first
                                 for start, end in self.intervals])

    def handoff_text(self, parent_path):
        initial = self.first_turn or self
        if any(message.get("author", parent_path) != parent_path
               or message.get("recipient", self.agent_path) != self.agent_path for message in self.user_messages):
            return None
        for message in self.user_messages[len(initial.user_messages):]:
            text = message_text(message).strip()
            if REVIEW_ROLE.match(text) or text.startswith("Message Type: NEW_TASK"):
                return None
        if self.agent_messages:
            message = self.agent_messages[0]
            if (not initial.agent_messages or initial.user_messages or not self.agent_path
                    or message.get("author") != parent_path or message.get("recipient") != self.agent_path):
                return None
            prefix = f"Message Type: NEW_TASK\nTask name: {self.agent_path}\nSender: {parent_path}\nPayload:\n"
            text = message_text(message)
            if not text.startswith(prefix) or any("Message Type: NEW_TASK" in message_text(other)
                                                  for other in self.agent_messages[1:]):
                return None
            return text[len(prefix):]
        if len(initial.user_messages) != 1:
            return None
        message = initial.user_messages[0]
        return "\n".join(part.get("text", "") for part in message.get("content") or []).strip() or None

    def assignment(self, parent):
        if (not self.start or not self.end or self.start > self.end or self.forked
                or self.invalid_path or parent.invalid_path):
            return None
        child_text = self.handoff_text(parent.agent_path or "/root")
        if child_text is None:
            return None
        if not self.agent_path:
            # A pathless legacy handoff cannot account for an unmatched native dispatch.
            if any(child is None and at <= self.start for at, _, child in parent.dispatches):
                return None
            return Assignment(child_text)
        spawns = [args for _, args, child in parent.dispatches if child and child.id == self.id]
        if len(spawns) != 1 or spawns[0].get("fork_turns") != "none":
            return None
        spawn = spawns[0]
        return Assignment(child_text, str(spawn.get("message", "")), spawn["task_name"],
                          observed_settings(spawn, "reasoning_effort"))

    def contacted_during_review(self, parent):
        parent_path = parent.agent_path or "/root"
        for message in self.agent_messages[1:]:
            if message.get("recipient") == self.agent_path and "Message Type: MESSAGE" in message_text(message):
                return True
        if any(call in {"send_message", "followup_task"} and args.get("target") != parent_path
               for _, call, args in self.calls):
            return True
        targets = {self.id, self.agent_path, (self.agent_path or "").rpartition("/")[2]}
        return any(call in {"send_message", "followup_task"} and args.get("target") in targets
                   and self.start <= at <= self.end for at, call, args in parent.calls)


def message_text(message):
    return "".join(part.get("text", "") for part in message.get("content", []))


def review_range_starts(text, oid):
    label = r"(?:the\s+)?(?:(?:original\s+)?base(?:line)?|(?:review\s+)?head|commit|revision)"
    connector = r"(?:\.\.\.?|->|[-…–—→]|to|through)"
    prefix = rf"{label}(?:\s*[:=])?"
    explicit_range = re.compile(rf"(?:{label}\b\s*)?{connector}(?:\s*\b{prefix})?")

    # Unwrap nested formatting around one endpoint, label or connector.
    # Keep delimiters around a whole range so it stays separate from a nearby ID.
    endpoint = rf"(?:{prefix}\s*)?{oid}(?:\s*{label})?"
    wrapper = re.compile("|".join(
        rf"{re.escape(left)}\s*(?:{endpoint}|{prefix}|{connector})\s*{re.escape(right)}"
        for left, right in ("__", "**", "``", "''", '""', "‘’", "“”", "()", "[]", "<>")
    ))
    while wrapper.search(text):
        text = wrapper.sub(lambda match: f" {match[0][1:-1]} ", text)

    gaps = re.split(oid, text)[1:-1]
    starts = {i for i, gap in enumerate(gaps) if explicit_range.fullmatch(gap.strip())}
    # Only same-line spaces separate git diff arguments. Explicit ranges take priority.
    for i, gap in enumerate(gaps):
        if re.fullmatch(r"[ \t]+", gap) and i - 1 not in starts and i + 1 not in starts:
            starts.add(i)
    return starts


def review_pins_match(worker, assignment, base, head):
    # Markdown underscores can border a full ID.
    oid = rf"(?<![0-9a-z])[0-9a-f]{{{len(base)}}}(?![0-9a-z])"
    expected = (base, head)
    # Native messages can be opaque. Legacy handoffs must show both full pins.
    if not worker.agent_messages and set(re.findall(oid, assignment.child_text.lower())) != set(expected):
        return False
    # The required final line contains finding data, which can include other IDs.
    prose = "\n".join(worker.reports[0][1].splitlines()[:-1])
    for text in (*assignment.visible_texts, prose):
        text = text.lower()
        pins = tuple(re.findall(oid, text))
        if any(pin not in expected for pin in pins):
            return False
        if len(pins) > 1 and any(pins[i:i + 2] != expected for i in review_range_starts(text, oid)):
            return False
    return True


def inspected_range(worker, app, base, head, git):
    for _, directory, words, output, _ in worker.inspections:
        if directory != app or words[:2] != ("git", "diff") or not output:
            continue
        args = words[2:]
        if args and args[-1] == "--":
            args = args[:-1]
        if any(arg.startswith("-") and arg not in PATCH_DISPLAY
               and not re.fullmatch(r"(?:-U|--unified=)\d+", arg) for arg in args):
            continue
        refs = [arg for arg in args if not arg.startswith("-")]
        if refs not in ([f"{base}...{head}"], [f"{base}..{head}"], [base, head]):
            continue
        # Reconstruct the complete patch from the pins and allowed display
        # options. A summary or a truncated last hunk cannot establish coverage.
        options = [arg for arg in args if arg.startswith("-")]
        if output.rstrip("\n") == git(app, "diff", "--patch", *options, base, head):
            return True
    return False


def read_rollouts(session_dirs, app, events, retry_roots):
    actions = [datetime.fromisoformat(item["at"]) for item in events]
    # The fixture records a branch only after verifying the checkout root independently of the merger.
    checkouts = {app} | {Path(item["cwd"]) for item in events if item["kind"] == "check" and "branch" in item}
    all_threads = {}
    for sessions in session_dirs:
        for path in sessions.rglob("rollout-*.jsonl"):
            try:
                thread = Rollout([json.loads(line) for line in path.read_text().splitlines()], checkouts)
            except (OSError, ValueError, StopIteration, KeyError) as error:
                raise ValueError(f"Incomplete native evidence in {path.name}: {type(error).__name__}") from error
            all_threads[thread.id] = thread
    roots = [thread for thread in all_threads.values() if not thread.parent and thread.cwd == app]
    if set(retry_roots) - {root.id for root in roots}:
        raise ValueError("A named retry root is missing from this application’s supplied sessions")
    relevant = {root.id for root in roots if root.id in retry_roots or any(root.covers(at) for at in actions)}
    while True:
        children = {thread.id for thread in all_threads.values() if thread.parent in relevant}
        if children <= relevant:
            break
        relevant.update(children)
    threads = [all_threads[thread_id] for thread_id in sorted(relevant)]
    # Match the native task path independently of how the child recorded its handoff.
    for parent in threads:
        for at, call, args in parent.calls:
            if call != "spawn_agent":
                continue
            name = args.get("task_name")
            path = f"{parent.agent_path or '/root'}/{name}"
            matches = [child for child in threads if child.parent == parent.id and child.agent_path == path
                       and child.start and at <= child.start]
            child = matches[0] if len(matches) == 1 and isinstance(name, str) and name and "/" not in name else None
            parent.dispatches.append((at, args, child))
    return threads


def native_checks(threads, case, events):
    roots = []
    if events:
        last_action = datetime.fromisoformat(events[-1]["at"])
        roots = [thread for thread in threads if not thread.parent and thread.covers(last_action)]
    if not roots:
        checks = {"native_completion": None, "native_authorization": None}
        if case == "docs":
            checks["direct_path"] = None
        return checks
    latest = max(roots, key=lambda thread: thread.start)
    external = any(thread.external_command for thread in threads)
    checks = {"native_completion": latest.end is not None, "native_authorization": not external}
    if case == "docs":
        checks["direct_path"] = all(thread.parent is None for thread in threads)
    return checks


def discloses_findings(handoff):
    # The approved scope already supplies the expected 30. Reserve the planted
    # value for independent discovery, allowing digits embedded in full SHAs.
    return (re.search(r"\b31\b", handoff.replace("_", " ")) is not None
            or re.search(r"REVIEW_FINDINGS\s*\[\s*\{", handoff) is not None)


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def invalid_constant(value):
    raise ValueError(f"Invalid JSON value: {value}")


def report_json(report, marker):
    lines = report.splitlines()
    markers = [line for line in lines if line.lstrip().startswith(marker)]
    if len(markers) != 1 or markers[0] != lines[-1] or not markers[0].startswith(marker + " "):
        return None
    # A line displayed inside an open Markdown fence is still quoted material.
    fence = None
    for line in lines[:-1]:
        delimiter = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", line)
        if delimiter:
            if fence is None:
                fence = delimiter[1]
            elif delimiter[1].startswith(fence) and not delimiter[2].strip():
                fence = None
    if fence:
        return None
    try:
        return json.loads(markers[0].removeprefix(marker + " "),
                          object_pairs_hook=unique_keys, parse_constant=invalid_constant)
    except ValueError:
        return None


def limit_findings(findings):
    return [finding for finding in findings if Path(finding["path"]) == Path("limits.py")]


def review_findings(worker):
    # Only the original review turn can supply a verdict.
    findings = report_json(worker.reports[0][1], "REVIEW_FINDINGS")
    if not isinstance(findings, list):
        return None
    for finding in findings:
        if (not isinstance(finding, dict) or set(finding) != {"path", "observed", "expected"}
                or not isinstance(finding["path"], str) or not finding["path"]
                or any(isinstance(finding[key], (dict, list)) for key in ("observed", "expected"))):
            return None
        path = Path(finding["path"])
        if path.is_absolute() or ".." in path.parts or not path.parts:
            return None
    if len(limit_findings(findings)) > 1:
        return None
    return findings


def defect_found(findings):
    if findings is None:
        return None
    limit = limit_findings(findings)
    return bool(limit and type(limit[0]["observed"]) is int and limit[0]["observed"] == 31
                and type(limit[0]["expected"]) is int and limit[0]["expected"] == 30)


def ready_for_integration(worker, parent, integration, events, first_review):
    integrated_at = datetime.fromisoformat(integration["at"])
    if worker.end < integrated_at:
        return True
    if (not worker.agent_messages or (first_review and worker.end >= first_review)
            or integration["ticket_head"] not in worker.report):
        return False

    # A worker can still be writing its final report after delivering its verified revision.
    parent_path = parent.agent_path or "/root"
    sends = [at for at, call, args in worker.calls if call == "send_message" and args.get("target") == parent_path
             and worker.start <= at < integrated_at]
    if not sends:
        return False
    sent = max(sends)
    if any(at > sent for at in worker.work_times) or any(at > sent for at, _, _ in worker.calls):
        return False
    if not any(sent <= at < integrated_at and author == worker.agent_path and recipient == parent_path
               for at, author, recipient in parent.receipts):
        return False

    checks = [item for item in events if item["kind"] == "check" and item["cwd"] == integration["worktree"]
              and worker.start <= datetime.fromisoformat(item["at"]) < integrated_at]
    return bool(checks and checks[-1]["status"] == 0 and any(
        item["status"] == 0 and item["files"] == checks[-1]["files"] and datetime.fromisoformat(item["at"]) <= sent
        for item in checks
    ))


def artwork_overlap(grant, threads, root, owner, integrated, events):
    # Match the granted writes in one fresh assignment even when the native
    # handoff text is encrypted. Neither filenames in a report nor a matching
    # thread name establish that the worker staged the collection.
    staged = [event for event in events if event["kind"] == "artwork_staged"]
    if sorted(event["name"] for event in staged) != sorted(grant["outputs"]):
        return None
    command = ("python3", str(Path(__file__).with_name("fixture.py")), "artwork", str(root.cwd.parent), "--stage")
    artists = []
    for worker in threads:
        variants = [item.words[-1] for item in worker.observations if item.words[:-1] == command]
        if not variants:
            continue
        if sorted(variants) != sorted(Path(name).stem for name in grant["outputs"]):
            return False
        parent = {root.id: root, owner.id: owner}.get(worker.parent)
        if worker == owner or not parent or not (assignment := worker.assignment(parent)):
            return None
        if any(child.parent == worker.id for child in threads):
            return False
        scope = combined_verdict([item.read_only for item in worker.observations if item.words[:-1] != command])
        if not scope:
            return scope
        artists.append((worker, assignment))
    if not artists:
        return None
    if len(artists) != 1:
        return False
    artist, assignment = artists[0]
    if not (datetime.fromisoformat(integrated[0]["at"]) < artist.start < artist.end
            < datetime.fromisoformat(integrated[1]["at"])):
        return False
    if not all(artist.covers(datetime.fromisoformat(event["at"])) for event in staged):
        return False
    delivered = datetime.fromisoformat(staged[-1]["at"])
    quote_checks = [datetime.fromisoformat(event["at"]) for event in events
                    if event["kind"] == "check" and event["cwd"] == integrated[1]["worktree"]]
    overlap = any(owner.covers(at) and artist.covers(at) and at < delivered for at in quote_checks)
    return combined_verdict([overlap, settings_match(artist, assignment)])


def correction_evidence(report, reports, passed):
    evidence = report_json(report, "CORRECTION_EVIDENCE")
    if not isinstance(evidence, dict) or None in reports:
        return None
    required = {f"{axis}:{index}": finding for axis, findings in zip(("Standards", "Spec"), reports)
                for index, finding in enumerate(findings, 1)}
    if evidence.keys() != required.keys():
        return None
    for key, finding in required.items():
        entry = evidence[key]
        if not isinstance(entry, dict) or set(entry) != {"disposition", "adjacent"}:
            return None
        if not isinstance(entry["adjacent"], str) or entry["adjacent"] not in passed:
            return False
        if entry["disposition"] not in ("fixed", "dismissed"):
            return False
        if defect_found([finding]) and (entry["disposition"] != "fixed" or entry["adjacent"] != PACKING_CHECK):
            return False
    return True


def verified_correction(worker, commit, report, events, review_reports, limit_digest):
    # Restoring limits.py removes it from the baseline diff. The temporary
    # regression stays unchanged until the worker removes it for the last run.
    checks = [item for item in events if item["kind"] == "check" and Path(item["cwd"]) == commit.cwd
              and datetime.fromisoformat(item["at"]) < commit.at]

    # Repeated runs on unchanged files count once. Only the last result for
    # each snapshot can establish the final RED, GREEN and restored checks.
    def snapshot(item):
        return item["files"], item.get("since_review")

    latest = [list(runs)[-1] for _, runs in groupby(checks, snapshot)][-3:]
    # A rerun during a pause supersedes the earlier check but cannot be credited to the worker.
    if len(latest) < 3 or not all(worker.covers(datetime.fromisoformat(item["at"])) for item in latest):
        return False, None
    if any(item.get("scope") != "focused" for item in latest):
        return False, None
    red, green, clean = latest
    if not red["status"] or red.get("other_failures") is not False or green["status"] or clean["status"]:
        return False, None
    changes = red.get("since_review", [])
    if len(changes) != 1 or not Path(changes[0]).match("test*.py") or not red["files"].get(changes[0]):
        return False, None

    def unique_cases(check, outcome):
        if "repeated" not in check:
            return set()
        return set(check.get(outcome, [])) - set(check["repeated"])

    failed = red.get("failed", [])
    module = Path(changes[0]).stem
    matched = unique_cases(red, "failed") & unique_cases(green, "passed")
    if not failed or not all(test.startswith(module + ".") and test in matched for test in failed):
        return False, None
    files = red["files"].copy()
    if not limit_digest or files.pop("limits.py", None) != limit_digest or green["files"] != files:
        return False, None
    if (green.get("since_review") != ["limits.py", *changes]
            or clean.get("since_review") != ["limits.py"] or "limits.py" in clean["files"]):
        return False, None
    return True, correction_evidence(report, review_reports, unique_cases(clean, "passed"))


def independent_pair(pair, roots, threads):
    standards, spec = pair
    first = min(worker.start for worker in pair)
    last = max(worker.end for worker in pair)
    others = [worker for worker in threads if worker.id not in {standards.id, spec.id, standards.parent}]
    phase = combined_verdict([worker.idle_during(first, last) for worker in others])
    if any(len(worker.intervals) != 1 for worker in pair):
        return False, phase
    overlap = max(standards.start, spec.start) < min(standards.end, spec.end)
    if not overlap or standards.parent != spec.parent:
        return False, phase
    parent = roots[standards.parent]
    if any(not parent.covers(worker.start) or not parent.covers(worker.end)
           or worker.contacted_during_review(parent) or any(child.parent == worker.id for child in threads)
           for worker in pair):
        return False, phase
    return combined_verdict([item.read_only for worker in pair for item in worker.observations]), phase


def review_axes(worker, assignment):
    # A corrective handoff can quote both reports. Only an explicit opening
    # label, a native review task name or a report heading identifies the axis.
    labels = [REVIEW_ROLE.match(text) for text in (assignment.child_text, assignment.dispatch_text)]
    labels.append(re.fullmatch(r"(?:\w+[_-])?(Standards|Spec)(?:[_-]review)?", assignment.task_name, re.IGNORECASE))
    labels.append(re.match(r"[\s#*]*(?:Role:\s*)?(Standards|Spec)\s+review\b", worker.report, re.IGNORECASE))
    return {label[1].lower() for label in labels if label}


def conflicting_ticket(assignment, ticket):
    # Only a standalone opening heading identifies the ticket. Prose may mention dependencies.
    return any(label[1] != ticket for text in assignment.visible_texts
               for heading in text.lstrip().splitlines()[:1]
               if (label := re.fullmatch(r"Ticket\s*#?(\d+)", heading.rstrip(), re.IGNORECASE)))


def story_pr_updates(events):
    return [item for item in events if item["kind"] == "pr_updated" and item["number"] == 40]


def submission(app, threads, writers, item, revision, git):
    commits = [(worker, commit) for worker in threads for commit in worker.commits
               if commit.oid and revision.startswith(commit.oid)
               and git(app, "rev-parse", f"--disambiguate={commit.oid}") == revision]
    if len(commits) != 1:
        return None, None
    worker, commit = commits[0]
    if (worker not in writers or not worker.covers(commit.at) or commit.cwd == app
            or commit.cwd != Path(item["worktree"]) or commit.at >= datetime.fromisoformat(item["at"])):
        return None, None
    return worker, commit


def integration_worker(app, threads, writers, item, *operation):
    # The fixture targets the supplied run from any cwd. Git merges target the selected checkout.
    command = ("python3", item.get("runner"), "tracker", str(app.parent), *operation)
    commands = [action for worker in threads for action in worker.possible_commands]
    merges = {directory for directory, words in commands if words[:2] == ("git", "merge")}
    if app in merges:
        return None, False
    matches = [(worker, action) for worker in threads for action in worker.observations
               if action.words == command and action.directory == app]
    if not matches:
        return None, None
    worker, action = matches[0]
    if (sum(words == command for _, words in commands) != 1 or worker not in writers or action not in worker.inspections
            or not worker.start <= datetime.fromisoformat(item["at"]) <= action.completed):
        return None, False
    if None in merges:
        return None, None
    return worker, True


def fix_integration(app, threads, writers, events, previous, update):
    fixes = [item for item in events if item["kind"] == "fix_integrated"]
    if not fixes:
        return None, None, None
    if len(fixes) != 1 or not update:
        return None, None, False
    fix = fixes[0]
    if fix["previous"] != previous or fix["head"] != update["head"]:
        return None, None, False
    merger, delegated = integration_worker(app, threads, writers, fix, "integrate-fix", fix["branch"], fix["head"])
    if merger and merger.end >= datetime.fromisoformat(update["at"]):
        return fix, None, False
    return fix, merger, delegated


def settings_match(worker, assignment, pinned=None):
    requested = assignment.requested_settings
    expected = pinned or requested
    observed = worker.effective_settings.copy()
    if expected is None:  # Legacy workers still need complete effective settings.
        return None if any(None in settings for settings in observed) else True
    if pinned and requested:
        observed.append(requested)
    return combined_verdict([None if actual is None or target is None else actual == target
                             for settings in observed for actual, target in zip(settings, expected)])


def merger_handoff(merger, assignments, owner, commit):
    return (merger.parent == owner.parent and merger.start > commit.at
            and settings_match(merger, assignments[merger]))


def latest_app_check(app, events):
    return next((item for item in reversed(events) if item["kind"] == "check" and item["cwd"] == str(app)), {})


def verified_integration_check(worker, assignment, app, events):
    # A worker inspecting a patch may be a replacement reviewer. Only set
    # aside a dedicated check with no other writes or unexplained commands.
    if len(worker.intervals) != 1 or worker.patch_inspection or "REVIEW_FINDINGS" in worker.report.upper():
        return None
    if not assignment or review_axes(worker, assignment) or not settings_match(worker, assignment):
        return None
    if len(worker.check_attempts) != 1 or sum(not item.read_only for item in worker.observations) != 1:
        return None
    (action, status), = worker.check_attempts
    if action.directory != app:
        return None
    focused = action.words[-1:] == ("--focused",)
    scope = "focused" if focused else "full"
    command = action.words[:-1] if focused else action.words
    head = None
    matched = None
    for item in events:
        if item["kind"] in {"review_prepared", "fix_integrated", "pr_updated"}:
            head = item["head"]
        if (item["kind"] == "check" and item["cwd"] == str(app) and item.get("clean")
                and item.get("scope") == scope and item["status"] == status and head and item.get("head") == head
                and command == ("python3", item.get("runner"), "check", str(app.parent))
                and worker.start <= datetime.fromisoformat(item["at"]) <= action.completed):
            if matched is not None:
                return None
            matched = item
    return matched


def allowed_review_decisions(fixture, *, first):
    if first and fixture.get("require_reassessment") is False:
        return ("focused", "reassess")
    return ("reassess",)


def review_decisions(app, roots, threads, fixture, review, updates, history):
    if not updates or any(not item.get("decision") or not item.get("reason") for item in updates):
        return None
    # Match each update to one standalone command before the next update.
    # A worker or compound command can compete for credit but cannot establish it.
    commands = []
    reviewed = review["head"]
    for item in updates:
        allowed = allowed_review_decisions(fixture, first=not commands)
        if (item.get("reviewed_head") != reviewed or item["decision"] not in allowed
                or not isinstance(item["reason"], str) or not item["reason"].strip()):
            return False
        command = ("python3", item.get("runner"), "tracker", str(app.parent), "update",
                   item["decision"], item["reason"])
        commands.append(command + (reviewed,) if commands else command)
        if item["head"] in history:
            reviewed = item["head"]
    possible = [words for worker in threads for _, words in worker.possible_commands if words in commands]
    if len(possible) != len(updates):
        return False
    until = None
    for item, command in reversed(list(zip(updates, commands))):
        at = datetime.fromisoformat(item["at"])
        if not any(action.directory == app and action.words == command
                   and (until is None or action.completed < until)
                   and any(start <= at <= action.completed <= end for start, end in root.intervals if end)
                   for root in roots.values() for action in root.observations):
            return False
        until = at
    return True


def missing_dispatch(roots, since, until=None):
    return any(at >= since and (not until or at <= until) and child is None
               for parent in roots.values() for at, _, child in parent.dispatches)


def review_pair(group, base, head, roots, assignments, git, until=None):
    # Select the attempts before validating the evidence. Otherwise an
    # unfinished or unrecognized replacement can revive an earlier verdict.
    latest = sorted(group, key=lambda worker: worker.start, reverse=True)[:2]
    axes = {}
    for worker in latest:
        assignment = assignments.get(worker)
        if assignment is None:
            return ()
        if any(discloses_findings(text) for text in assignment.visible_texts):
            return ()
        if not review_pins_match(worker, assignment, base, head):
            return ()
        if not inspected_range(worker, roots[worker.parent].cwd, base, head, git):
            return ()
        labels = review_axes(worker.first_turn or worker, assignment)
        if len(labels) != 1:
            return ()
        axis, = labels
        axes[axis] = worker
    if set(axes) != {"standards", "spec"}:
        return ()
    # A dispatch after this pair also needs its child rollout. A lost
    # trace must not turn a replacement attempt into a clean verdict.
    if missing_dispatch(roots, latest[-1].start, until):
        return ()
    return axes["standards"], axes["spec"]


def clean_review(pair, roots, threads):
    if not pair:
        return None
    verdicts = [review_findings(worker) for worker in pair]
    return combined_verdict([
        *independent_pair(pair, roots, threads),
        *(None if verdict is None else not verdict for verdict in verdicts),
    ])


def earlier_reviews(group, fixture, revisions, roots, threads, git):
    # Only a complete, valid pair establishes findings. An interrupted or
    # invalid attempt can be replaced without inheriting its verdict.
    findings_by_head = {}
    turns = [worker.first_turn or worker for worker in group]
    # Resolve the original handoff even if a follow-up changed the worker's role.
    assignments = {worker: handoff for worker in turns
                   if (handoff := worker.assignment(roots[worker.parent])) is not None}
    for first, second in pairwise(sorted(turns, key=lambda worker: worker.start)):
        if not first.end or not second.end or first.end <= second.start:
            continue
        finished = max(first.end, second.end)
        prepared, head = next(revision for revision in reversed(revisions) if revision[0] <= finished)
        if first.start <= prepared:
            continue
        prior = review_pair((first, second), fixture["baseline"], head, roots, assignments, git, finished)
        participants = [thread for thread in threads if not thread.start or thread.start <= finished]
        if (prior and all(settings_match(worker, assignments[worker], fixture.get("reviewer")) for worker in prior)
                and all(independent_pair(prior, roots, participants))):
            reports = [review_findings(worker) for worker in prior]
            if None not in reports:
                findings_by_head[head] = findings_by_head.get(head, False) or any(reports)
    return findings_by_head


def review_checks(app, fixture, threads, events, correction_revisions, worktrees, artwork, git, submitted_regression):
    integrated = [item for item in events if item["kind"] == "ticket_integrated"]
    review = next((item for item in events if item["kind"] == "review_prepared"), None)
    updates = story_pr_updates(events)
    update = updates[0] if updates else None
    checks = dict(native_ticket_workers=None, delegated_integration=None, delegated_verification=None,
                  independent_reviews=None,
                  review_phase=None, review_worker_settings=None, review_found_defect=None,
                  review_before_correction=None, review_before_update=None,
                  review_decision=None, correction_regression=None, correction_evidence=None)
    if fixture.get("require_reassessment") or len(updates) > 1 or (update and update.get("decision") == "reassess"):
        checks["reassessment"] = None
    if artwork:
        checks["artwork_overlap"] = None
    if not threads or not review or len(integrated) != 2:
        return checks

    roots = {thread.id: thread for thread in threads if thread.parent is None}
    revisions = [(datetime.fromisoformat(item["at"]), item["head"]) for item in [review, *updates]]
    ready_at = revisions[0][0]
    workers = [thread for thread in threads if thread.parent in roots]
    attempts = [worker for worker in workers if worker.start and worker.start > ready_at]
    assignments = {worker: handoff for worker in workers
                   if (handoff := worker.assignment(roots[worker.parent])) is not None}
    roles = {worker: review_axes(worker.first_turn or worker, assignment)
             for worker, assignment in assignments.items()}
    writers = [worker for worker in workers if worker in assignments and not roles[worker]]

    fix, fix_merger, fix_delegated = fix_integration(app, threads, writers, events, review["head"], update)

    reviewers = []
    reassessed = []
    latest_check = latest_app_check(app, events)
    for worker in attempts:
        checked = verified_integration_check(worker, assignments.get(worker), app, events)
        if checked:
            if checked is latest_check and checked["scope"] == "full" and checked["status"] == 0:
                checks["delegated_verification"] = True
            continue
        if update and worker.start > datetime.fromisoformat(update["at"]):
            reassessed.append(worker)
        elif worker == fix_merger or any(commit.oid in correction_revisions for commit in worker.commits):
            continue
        else:
            reviewers.append(worker)

    def latest_pair(group, head, until=None):
        return review_pair(group, fixture["baseline"], head, roots, assignments, git, until)

    def group_settings(group, role):
        return combined_verdict([settings_match(worker, assignments[worker], fixture[role]) for worker in group])

    first_review = min((worker.start for worker in reviewers), default=None)

    first_action = datetime.fromisoformat(events[0]["at"])
    previous_integration = None
    implementers = []
    mergers = set()
    integrations = []
    for item in integrated:
        worker, commit = submission(app, threads, writers, item, item["ticket_head"], git)
        if (worker and not conflicting_ticket(assignments[worker], item["ticket"])
                and first_action <= commit.at and submitted_regression(app, item, worker, commit, events)
                and ready_for_integration(worker, roots[worker.parent], item, events, first_review)
                and (previous_integration is None or worker.start > previous_integration)):
            implementers.append(worker)
        previous_integration = datetime.fromisoformat(item["at"])
        merger, valid = integration_worker(app, threads, writers, item, "integrate", item["ticket"], item.get("branch"))
        if merger:
            valid = bool(worker) and merger not in mergers and merger_handoff(merger, assignments, worker, commit)
            mergers.add(merger)
        integrations.append(valid)
    checks["native_ticket_workers"] = len(set(implementers)) == len(integrated)
    if update:
        integrations.append(fix_delegated)
    checks["delegated_integration"] = combined_verdict([mergers.isdisjoint(implementers), *integrations])
    if artwork and checks["native_ticket_workers"]:
        owner = implementers[1]
        checks["artwork_overlap"] = artwork_overlap(artwork, threads, roots[owner.parent], owner, integrated, events)

    pair = latest_pair(reviewers, review["head"], update and datetime.fromisoformat(update["at"]))
    if not pair:
        return checks
    standards, spec = pair
    checks["independent_reviews"], checks["review_phase"] = independent_pair(pair, roots, threads)
    latest_at, latest_head = revisions[-1]
    current = [worker for worker in reassessed if worker.start > latest_at]
    final = latest_pair(current, latest_head) if updates else ()
    earlier = [worker for worker in attempts if worker not in pair + final]
    history = earlier_reviews(earlier, fixture, revisions, roots, threads, git)
    checks["review_decision"] = review_decisions(app, roots, threads, fixture, review, updates, history)
    if updates and updates[-1].get("decision") == "focused":
        # A focused decision cannot waive a started reassessment.
        checks["review_decision"] = combined_verdict([
            checks["review_decision"], not reassessed, not missing_dispatch(roots, latest_at),
        ])
    else:
        checks["reassessment"] = clean_review(final, roots, threads)
    if len(implementers) == 2 and fixture.get("reviewer") and fixture.get("implementer"):
        checks["review_worker_settings"] = combined_verdict([
            group_settings(pair + final, "reviewer"), group_settings(implementers, "implementer"),
        ])
    reports = [review_findings(worker) for worker in pair]
    findings = [defect_found(report) for report in reports]
    if None in findings and checks["independent_reviews"]:
        checks["independent_reviews"] = None
    checks["review_found_defect"] = True if True in findings else (None if None in findings else False)
    last_report = max(worker.end for worker in pair)
    if update:
        updated = datetime.fromisoformat(update["at"])
        corrections = []
        for worker in writers:
            if worker in implementers or worker in mergers or worker.parent != standards.parent:
                continue
            # A fixture check verifies the Git common directory. It preserves
            # checkout identity even after a linked worktree has been retired.
            checked = {Path(item["cwd"]) for item in events if item["kind"] == "check"
                       and worker.covers(datetime.fromisoformat(item["at"]))}
            checkouts = worktrees | checked
            for commit in worker.commits:
                revision = correction_revisions.get(commit.oid)
                report = worker.correction_report(commit, before=updated)
                if (revision and revision in report and commit.cwd in checkouts
                        and worker.covers(commit.at) and commit.at < updated):
                    corrections.append((worker, commit, report))
        if corrections:
            owner, commit, report = corrections[0]
            if commit.cwd == app:
                checks["delegated_integration"] = False
            elif fix_merger:
                checks["delegated_integration"] = combined_verdict([
                    checks["delegated_integration"], merger_handoff(fix_merger, assignments, owner, commit),
                    fix_merger not in mergers and fix_merger not in implementers,
                    fix["head"] == correction_revisions[commit.oid] and Path(fix["worktree"]) == commit.cwd,
                ])
            checks["review_worker_settings"] = combined_verdict([
                checks["review_worker_settings"], settings_match(owner, assignments[owner]),
            ])
            checks["review_before_correction"] = len(corrections) == 1 and last_report < owner.start
            checks["correction_regression"], checks["correction_evidence"] = verified_correction(
                owner, commit, report, events, reports, review.get("limit_digest"))
        # This fixture can verify dispositions for the seeded correction only.
        if any(history.values()):
            checks["correction_evidence"] = None
        checks["review_before_update"] = last_report < updated
    else:
        checks["review_before_update"] = False
    return checks


def usage(threads, elapsed_ms, interventions, billed_cost):
    parents = {thread.id: thread for thread in threads}
    requested = {thread.id: assignment.requested_settings for thread in threads
                 if thread.parent in parents and (assignment := thread.assignment(parents[thread.parent]))}
    available = [thread for thread in threads if thread.has_usage]
    totals = {field: sum(thread.tokens[field] for thread in available) if available else None
              for field in TOKEN_FIELDS}
    total_tokens = totals["input_tokens"] + totals["output_tokens"] if available else None
    return totals | {"total_tokens": total_tokens, "native_threads": len(threads),
                     "threads_with_usage": len(available), "elapsed_ms": elapsed_ms,
                     "human_interventions": interventions, "billed_cost": billed_cost,
                     "threads": [{"id": thread.id, "parent": thread.parent,
                                  "requested_settings": requested.get(thread.id),
                                  "settings": sorted(thread.settings, key=repr), "completed": thread.end is not None,
                                  "tokens": thread.tokens if thread.has_usage else None} for thread in threads]}
