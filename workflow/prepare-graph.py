#!/usr/bin/env python3
"""Prepare the authorized writer's local code-only Graphify index."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tomllib

VERSION = Path(__file__).with_name("graphify-version.txt").read_text().strip()


def output_stamp(output):
    """Recognize the same generated tree without rereading large graph and cache files."""
    stamp = hashlib.sha256(os.fsencode(output))
    for path in [output, *sorted(output.rglob("*"))]:
        info = path.lstat()
        name = path.relative_to(output).as_posix()
        if stat.S_ISDIR(info.st_mode):
            # Queries may add a timestamp to an existing cache directory.
            identity = (info.st_dev, info.st_ino)
        elif stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
            if name in (".codex-prepared", "cache/last_query_stamp"):
                continue
            identity = (info.st_dev, info.st_ino, info.st_size, info.st_ctime_ns)
        else:
            raise ValueError(f"unrecognized graph output at {path}")
        stamp.update(os.fsencode(name) + b"\0" + repr(identity).encode() + b"\0")
    return stamp.hexdigest().encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worktree", type=Path)
    root = parser.parse_args().worktree.resolve(strict=True)
    top = subprocess.check_output(["git", "-C", root, "rev-parse", "--show-toplevel"], text=True)
    if root != Path(top.rstrip("\n")).resolve():
        parser.error("pass the worktree root")
    default_home = (Path.home() / ".codex").resolve()
    home = Path(os.environ.get("CODEX_HOME") or default_home).resolve()
    if any(root.is_relative_to(private) or private.is_relative_to(root)
           for private in (home, default_home)):
        parser.error("worktree overlaps a private Codex Home; inspect source directly")

    output = root / "graphify-out"
    owner = output / ".codex-prepared"
    existing = output.exists()
    if output.is_symlink():
        parser.error(f"unrecognized {output}; inspect source directly")
    if existing:
        try:
            info = owner.lstat()
            recognized = (stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size == 64
                          and owner.read_bytes() == output_stamp(output))
        except (OSError, ValueError):
            recognized = False
        if not recognized:
            parser.error(f"unrecognized {output}; inspect source directly")

    uv = shutil.which("uv")
    config = home / "config.toml"
    server = tomllib.loads(config.read_text()).get("mcp_servers", {}).get("graphify", {}) if config.is_file() else {}
    registered = server.get("env", {}).get("UV_TOOL_BIN_DIR")
    if registered and server.get("command") == str(Path(registered) / "graphify-mcp"):
        bin_dir = Path(registered)
    elif os.environ.get("UV_TOOL_BIN_DIR"):
        bin_dir = Path(os.environ["UV_TOOL_BIN_DIR"]).resolve()
    elif uv:
        bin_dir = Path(subprocess.check_output([uv, "tool", "dir", "--bin"], text=True).strip())
    else:
        bin_dir = Path.home() / ".local/bin"
    cli = bin_dir / "graphify"
    mcp = bin_dir / "graphify-mcp"
    if not cli.is_file() or not mcp.is_file():
        if os.path.lexists(cli) or os.path.lexists(mcp):
            parser.error(f"incomplete tool installation at {bin_dir}; select the reviewed Graphify {VERSION}")
        if not uv:
            parser.error("install uv for first-use Graphify installation")
        tool_dir = Path(subprocess.check_output([uv, "tool", "dir"], cwd=Path.home(), text=True).strip())
        if os.path.lexists(tool_dir / "graphifyy"):
            parser.error(f"Graphify already has an environment in {tool_dir}; select the reviewed installation")
        subprocess.run([uv, "tool", "install", "--python", "3.12", f"graphifyy[mcp]=={VERSION}"],
                       cwd=Path.home(), env=os.environ | {"UV_TOOL_BIN_DIR": str(bin_dir)}, check=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith("GRAPHIFY_")}
    env.update(GRAPHIFY_OUT="graphify-out", GRAPHIFY_BACKEND="none",
               GRAPHIFY_NO_AUTO_REFRESH="1", GRAPHIFY_GOOGLE_WORKSPACE="0", GRAPHIFY_QUERY_LOG_DISABLE="1")
    version = subprocess.check_output([cli, "--version"], text=True, env=env).strip()
    if version != f"graphify {VERSION}":
        parser.error(f"{cli} reports {version}; select the reviewed Graphify {VERSION} installation")

    if not existing:
        output.mkdir()
    extraction = subprocess.run([cli, "extract", ".", "--code-only", "--no-dedup"], cwd=root, env=env)
    # An ordinary failure can leave generated files. Remember them for the next
    # attempt under the same ownership checks as a successful extraction.
    owner.write_bytes(output_stamp(output))
    extraction.check_returncode()
    if not (output / "graph.json").is_file():
        parser.exit(1, f"Graphify did not produce {output / 'graph.json'}\n")
    print(output / "graph.json")


if __name__ == "__main__":
    main()
