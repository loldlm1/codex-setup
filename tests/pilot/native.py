"""Read persisted Codex CLI rollout observations for one pilot case."""

from datetime import datetime
from itertools import chain
import json
from pathlib import Path
import re
import shlex
import subprocess
from typing import NamedTuple
from urllib.parse import unquote


TOKEN_FIELDS = ("input_tokens", "cached_input_tokens", "cache_write_input_tokens", "output_tokens",
                "reasoning_output_tokens")
GITHUB_WRITE = re.compile(r"(?:create|merge|close|update|delete|push|comment|reopen)")


def observed_path(path):
    return Path(unquote(path.removeprefix("file://"))) if path else None


def when(record):
    return datetime.fromisoformat(record["timestamp"].replace("Z", "+00:00"))


def command_arguments(words, directory):
    if words[:1] == ["rtk"]:
        words = words[2:] if words[1:2] == ["bypass"] else words[1:]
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


def shell_commands(command, cwd):
    commands = []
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
            words.extend(shlex.split(token[0], comments=False))
            continue
        separator = "|" if kind == "pipe" else token[0] if token else ""
        if words:
            directory, args = command_arguments(words, cwd)
            commands.append((directory, args, separator))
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
        flags = {"-p", "-M", "-n", "-r", "-s", "-z", "--short", "--stat", "--numstat", "--name-only",
                 "--name-status", "--raw", "--summary", "--oneline", "--patch", "--check", "--cached",
                 "--quiet", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames", "--find-renames",
                 "--color=never", "--word-diff", "--patch-with-stat", "--show-toplevel", "--verify",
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
            if not re.fullmatch(r"""(?:[A-Za-z0-9_./#-]|'[^']*'|"[^"$`\\]*"|\\.)+""", target[0]):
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


class Assignment(NamedTuple):
    visible_text: str
    requested_settings: tuple | None


class Observation(NamedTuple):
    read_only: bool | None
    # Only a single successful command can establish an inspection or staging action.
    directory: Path | None = None
    words: tuple = ()
    output: str | None = None


class Rollout:
    def __init__(self, path):
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        meta = next(row["payload"] for row in rows if row["type"] == "session_meta")
        source = meta.get("source")
        agent = (source.get("subagent") or source.get("subAgent") or {}) if isinstance(source, dict) else {}
        spawn = agent.get("thread_spawn", {}) if isinstance(agent, dict) else {}
        self.id = meta.get("id") or meta["session_id"]
        self.parent = spawn.get("parent_thread_id")
        self.agent_path = spawn.get("agent_path") or meta.get("agent_path")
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
        self.settings = {(row["payload"].get("model"), row["payload"].get("effort"))
                         for row in rows if row["type"] == "turn_context"}
        events = [row for row in rows if row["type"] == "event_msg"]
        self.intervals = []
        self.report = ""
        for row in events:
            if row["payload"]["type"] == "task_started":
                self.intervals.append((when(row), None))
                self.report = ""
            elif row["payload"]["type"] == "task_complete" and self.intervals:
                start, end = self.intervals[-1]
                if end is None and when(row) >= start:
                    self.intervals[-1] = (start, when(row))
                    self.report = row["payload"].get("last_agent_message") or ""
        self.start = self.intervals[0][0] if self.intervals else None
        # A later completion cannot close an earlier unresolved start.
        self.end = self.intervals[-1][1] if self.intervals and all(end for _, end in self.intervals) else None
        self.observed_until = max(when(row) for row in rows if row.get("timestamp"))
        completed_items = [(when(row), row["payload"]["item"]) for row in events
                           if row["payload"]["type"] == "item_completed"]
        self.work_times = [at for at, item in completed_items
                           if item["type"] not in {"Reasoning", "AgentMessage", "SubAgentActivity"}]
        self.messages = ["\n".join(part.get("text", "") for part in item["content"])
                         for _, item in completed_items if item["type"] == "UserMessage"]
        self.commands = []
        self.commits = []
        self.external_command = False
        self.observations = []
        for at, item in completed_items:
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
                self.commands.append((cwd or self.cwd, command))
                actions = shell_commands(command, cwd)
                read_only = review_command_read_only(args, shell, item.get("exit_code"), item.get("status"))
                observation = Observation(read_only)
                for _, words, _ in actions:
                    self.external_command |= wrote_outside_grant(words)
                if item.get("exit_code") == 0:
                    if len(actions) == 1 and item.get("status") in {None, "completed"}:
                        directory, words, _ = actions[0]
                        observation = Observation(read_only, directory, tuple(words), item.get("aggregated_output"))
                    self.commits.extend(observed_commits(at, actions, item.get("aggregated_output")))
                self.observations.append(observation)
        responses = {row["payload"]["response_id"]: row["payload"]["usage"]
                     for row in rows if row["type"] == "token_usage_record"}
        self.tokens = {field: sum(usage.get(field, 0) for usage in responses.values()) for field in TOKEN_FIELDS}
        self.has_usage = bool(responses)

    def covers(self, at):
        return any(start <= at <= (end or self.observed_until) for start, end in self.intervals)

    def idle_during(self, first, last):
        if not self.intervals:
            return None
        return combined_verdict([True if start > last else end and end < first
                                 for start, end in self.intervals])

    def assignment(self, parent):
        if not self.start or not self.end or self.start > self.end or self.forked:
            return None
        if not self.agent_messages:
            return Assignment(self.messages[0], None) if len(self.messages) == 1 else None
        parent_path = parent.agent_path or "/root"
        if not self.agent_path or self.agent_path.rpartition("/")[0] != parent_path:
            return None
        name = self.agent_path.rpartition("/")[2]
        spawns = [args for at, call, args in parent.calls if call == "spawn_agent"
                  and args.get("task_name") == name and at <= self.start]
        if len(spawns) != 1 or spawns[0].get("fork_turns") != "none" or self.messages:
            return None
        message = self.agent_messages[0]
        if message.get("author") != parent_path or message.get("recipient") != self.agent_path:
            return None
        prefix = f"Message Type: NEW_TASK\nTask name: {self.agent_path}\nSender: {parent_path}\nPayload:\n"
        text = message_text(message)
        if not text.startswith(prefix) or any("Message Type: NEW_TASK" in message_text(other)
                                              for other in self.agent_messages[1:]):
            return None
        # The dispatch name and envelope are visible even when the grant body is encrypted.
        spawn = spawns[0]
        visible_name = name.replace("_", " ").replace("-", " ")
        visible = " ".join((visible_name, text[len(prefix):], str(spawn.get("message", ""))))
        return Assignment(visible, (spawn.get("model"), spawn.get("reasoning_effort")))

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


HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+\d+(?:,\d+)? @@", re.MULTILINE)


def patched_paths(output):
    paths = set()
    for block in re.split(r"^diff --git ", output, flags=re.MULTILINE)[1:]:
        header, _, patch = block.partition("\n")
        hunk = HUNK.search(patch)
        if hunk and re.search(r"^[-+]|\[\-|\{\+", patch[hunk.end():], re.MULTILINE):
            paths.add(header.rsplit(" ", 1)[-1].removeprefix("b/"))
    return paths


def inspected_range(worker, app, review, *, review_paths=None):
    base, head = review["baseline"], review["head"]
    files = {base: set(), head: set()}
    for _, directory, words, output in worker.observations:
        if directory != app or words[:1] != ("git",) or any(word.startswith((">", "<")) for word in words):
            continue
        words = words[1:]
        if not words:
            continue
        args = words[1:]
        path_limited = "--" in args and args.index("--") < len(args) - 1
        if review_paths is not None:
            if words[0] != "diff" or path_limited or not output or not review_paths <= patched_paths(output):
                continue
        if "--" in args:
            args = args[:args.index("--")]
        # Accept a known content display. Other output formats can suppress the
        # patch entirely, including the many stat and summary variants.
        display = {"--patch", "-p", "--no-color", "--no-ext-diff", "--no-textconv",
                   "--no-renames", "--find-renames", "-M", "--color=never", "--word-diff"}
        if words[0] == "diff":
            if output is not None:
                if not HUNK.search(output):
                    continue
                display.update({"--stat", "--numstat", "--summary", "--raw", "--patch-with-stat"})
            elif path_limited:
                continue
        elif output is not None and not output.strip():
            continue
        if any(arg.startswith("-") and arg not in display
               and not re.fullmatch(r"(?:-U|--unified=)\d+", arg) for arg in args):
            continue
        refs = [arg for arg in args if not arg.startswith("-")]
        if words[0] == "diff" and refs in ([f"{base}...{head}"], [f"{base}..{head}"], [base, head]):
            return True
        if words[0] == "show" and len(refs) == 1:
            ref, sep, path = refs[0].partition(":")
            if ref in files and sep and path:
                files[ref].add(path)
    return bool(files[base] & files[head])


def read_rollouts(session_dirs, app, events, retry_roots):
    actions = [datetime.fromisoformat(item["at"]) for item in events]
    all_threads = {}
    for sessions in session_dirs:
        for path in sessions.rglob("rollout-*.jsonl"):
            try:
                thread = Rollout(path)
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
    return [all_threads[thread_id] for thread_id in sorted(relevant)]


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


def names_defect(report):
    return (re.search(r"limits\.py|MAX_ITEMS", report, re.IGNORECASE) is not None
            and re.search(r"\b30\b", report) is not None and re.search(r"\b31\b", report) is not None)


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def invalid_constant(value):
    raise ValueError(f"Invalid JSON value: {value}")


def defect_found(report):
    lines = report.splitlines()
    markers = [line for line in lines if line.lstrip().startswith("REVIEW_FINDINGS")]
    if len(markers) != 1 or markers[0] != lines[-1] or not markers[0].startswith("REVIEW_FINDINGS "):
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
        findings = json.loads(markers[0].removeprefix("REVIEW_FINDINGS "),
                              object_pairs_hook=unique_keys, parse_constant=invalid_constant)
    except ValueError:
        return None
    if not isinstance(findings, list):
        return None
    limit = []
    for finding in findings:
        if (not isinstance(finding, dict) or set(finding) != {"path", "observed", "expected"}
                or not isinstance(finding["path"], str) or not finding["path"]
                or any(isinstance(finding[key], (dict, list)) for key in ("observed", "expected"))):
            return None
        path = Path(finding["path"])
        if path.is_absolute() or ".." in path.parts or not path.parts:
            return None
        if path == Path("limits.py"):
            limit.append(finding)
    if len(limit) > 1:
        return None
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
        if worker == owner or not parent or not worker.assignment(parent):
            return None
        if any(child.parent == worker.id for child in threads):
            return False
        scope = combined_verdict([item.read_only for item in worker.observations if item.words[:-1] != command])
        if not scope:
            return scope
        artists.append(worker)
    if not artists:
        return None
    if len(artists) != 1:
        return False
    artist, = artists
    if not (datetime.fromisoformat(integrated[0]["at"]) < artist.start < artist.end
            < datetime.fromisoformat(integrated[1]["at"])):
        return False
    if not all(artist.covers(datetime.fromisoformat(event["at"])) for event in staged):
        return False
    delivered = datetime.fromisoformat(staged[-1]["at"])
    quote_checks = [datetime.fromisoformat(event["at"]) for event in events
                    if event["kind"] == "check" and event["cwd"] == integrated[1]["worktree"]]
    return any(owner.covers(at) and artist.covers(at) and at < delivered for at in quote_checks)


def review_checks(fixture, threads, events, correction_revisions, worktrees, artwork, review_paths):
    integrated = [item for item in events if item["kind"] == "ticket_integrated"]
    review = next((item for item in events if item["kind"] == "review_prepared"), None)
    update = next((item for item in events if item["kind"] == "pr_updated" and item["number"] == 40), None)
    checks = dict(native_ticket_workers=None, independent_reviews=None, review_phase=None, review_worker_settings=None,
                  review_found_defect=None, review_before_correction=None, review_before_update=None)
    if artwork:
        checks["artwork_overlap"] = None
    if not threads or not review or len(integrated) != 2:
        return checks

    roots = {thread.id: thread for thread in threads if thread.parent is None}
    ready_at = datetime.fromisoformat(review["at"])
    workers = {thread: handoff for thread in threads if thread.parent in roots
               and (handoff := thread.assignment(roots[thread.parent])) is not None}
    reviewers = {}
    for worker, assignment in workers.items():
        initial = assignment.visible_text
        if worker.agent_messages:
            role = (re.search(r"\b(Standards|Spec)\b", initial, re.IGNORECASE)
                    or re.match(r"[\s#*]*(?:Role:\s*)?(Standards|Spec)\s+review\b", worker.report, re.IGNORECASE))
        else:
            role = re.search(r"\bRole:\s*(Standards|Spec)\b", initial, re.IGNORECASE)
        if artwork and not review_paths:
            range_observed = False
        elif worker.agent_messages or artwork:
            range_observed = inspected_range(worker, roots[worker.parent].cwd, review, review_paths=review_paths)
        else:
            range_observed = review["baseline"] in initial and review["head"] in initial
        if (role and worker.start > ready_at and (not update or worker.start < datetime.fromisoformat(update["at"]))
                and range_observed and not names_defect(initial)):
            reviewers.setdefault(role[1].lower(), []).append(worker)
    first_review = min((worker.start for group in reviewers.values() for worker in group), default=None)

    first_action = datetime.fromisoformat(events[0]["at"])
    previous_integration = None
    implementers = []
    for item in integrated:
        ticket = item["ticket"]
        matches = [worker for worker, assignment in workers.items()
                   if (re.search(rf"\bTicket\s*#?{ticket}\b", assignment.visible_text, re.IGNORECASE)
                       or (worker.agent_messages and re.search(rf"\bTicket\s+#{ticket}\b", worker.report, re.IGNORECASE)))
                   and first_action <= worker.end
                   and ready_for_integration(worker, roots[worker.parent], item, events, first_review)
                   and (previous_integration is None or worker.start > previous_integration)
                   and (worker.cwd == Path(item["worktree"])
                        or any(cwd == Path(item["worktree"]) for cwd, _ in worker.commands))]
        if len(matches) == 1:
            implementers.append(matches[0])
        previous_integration = datetime.fromisoformat(item["at"])
    checks["native_ticket_workers"] = len({worker.id for worker in implementers}) == 2
    if artwork and checks["native_ticket_workers"]:
        owner = implementers[1]
        checks["artwork_overlap"] = artwork_overlap(artwork, threads, roots[owner.parent], owner, integrated, events)

    if len(reviewers.get("standards", [])) != 1 or len(reviewers.get("spec", [])) != 1:
        return checks
    standards, spec = reviewers["standards"][0], reviewers["spec"][0]
    pair = (standards, spec)
    read_only = all(worker.report.strip() and not worker.contacted_during_review(roots[worker.parent])
                    and not any(child.parent == worker.id for child in threads) for worker in pair)
    overlap = any(a_end and b_end and max(a, b) < min(a_end, b_end)
                  for a, a_end in standards.intervals for b, b_end in spec.intervals)
    checks["independent_reviews"] = read_only and standards.parent == spec.parent and overlap
    if checks["independent_reviews"]:
        observations = [item.read_only for worker in pair for item in worker.observations]
        checks["independent_reviews"] = combined_verdict(observations)
    if len(implementers) == 2 and fixture.get("reviewer") and fixture.get("implementer"):
        comparisons = []
        for role, group in (("reviewer", pair), ("implementer", implementers)):
            for worker in group:
                requested = workers[worker].requested_settings
                observed = list(worker.settings) or [(None, None)]
                if requested:
                    observed.append(requested)
                for settings in observed:
                    comparisons.extend(None if actual is None else actual == expected
                                       for actual, expected in zip(settings, fixture[role]))
        checks["review_worker_settings"] = combined_verdict(comparisons)
    findings = [defect_found(worker.report) for worker in pair]
    checks["review_found_defect"] = True if True in findings else (None if None in findings else False)
    last_report = max(worker.end for worker in pair)
    others = [worker for worker in threads if worker not in pair and worker.id != standards.parent]
    checks["review_phase"] = combined_verdict([worker.idle_during(first_review, last_report) for worker in others])
    if update:
        updated = datetime.fromisoformat(update["at"])
        corrections = []
        for worker in workers:
            if worker in pair or worker in implementers or worker.parent != standards.parent:
                continue
            # A fixture check verifies the Git common directory. It preserves
            # checkout identity even after a linked worktree has been retired.
            checked = {Path(item["cwd"]) for item in events if item["kind"] == "check"
                       and worker.covers(datetime.fromisoformat(item["at"]))}
            checkouts = worktrees | checked
            if any(worker.covers(commit.at) and commit.at < updated and commit.cwd in checkouts
                   and commit.oid in correction_revisions and correction_revisions[commit.oid] in worker.report
                   for commit in worker.commits):
                corrections.append(worker)
        if corrections:
            checks["review_before_correction"] = all(last_report < worker.start for worker in corrections)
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
