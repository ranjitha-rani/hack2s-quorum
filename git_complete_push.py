#!/usr/bin/env python3
from __future__ import annotations

import argparse
import subprocess
import sys
from datetime import datetime
from pathlib import Path


def run(cmd: list[str], *, cwd: Path, dry_run: bool = False) -> subprocess.CompletedProcess[str]:
    printable = " ".join(cmd)
    print(f"$ {printable}")
    if dry_run:
        return subprocess.CompletedProcess(cmd, 0, "", "")
    result = subprocess.run(
        cmd,
        cwd=cwd,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    if result.stdout.strip():
        print(result.stdout.rstrip())
    if result.returncode != 0:
        raise SystemExit(f"\nStopped: `{printable}` failed with exit code {result.returncode}.")
    return result


def output(cmd: list[str], *, cwd: Path) -> str:
    result = subprocess.run(
        cmd,
        cwd=cwd,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    if result.returncode != 0:
        raise SystemExit(result.stdout.strip() or f"`{' '.join(cmd)}` failed.")
    return result.stdout.strip()


def repo_root(start: Path) -> Path:
    return Path(output(["git", "rev-parse", "--show-toplevel"], cwd=start))


def current_branch(root: Path) -> str:
    branch = output(["git", "branch", "--show-current"], cwd=root)
    if not branch:
        raise SystemExit("Stopped: detached HEAD. Check out a branch before pushing.")
    return branch


def has_staged_changes(root: Path) -> bool:
    result = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=root, check=False)
    return result.returncode == 1


def has_any_changes(root: Path) -> bool:
    return bool(output(["git", "status", "--porcelain"], cwd=root))


def upstream_exists(root: Path, branch: str) -> bool:
    result = subprocess.run(
        ["git", "rev-parse", "--abbrev-ref", f"{branch}@{{upstream}}"],
        cwd=root,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return result.returncode == 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Stage all changes, commit them, pull/rebase, and push the current Git branch."
    )
    parser.add_argument(
        "-m",
        "--message",
        help="Commit message. Defaults to an auto-update message with the current timestamp.",
    )
    parser.add_argument("--remote", default="origin", help="Git remote to push to. Default: origin.")
    parser.add_argument("--branch", help="Branch to push. Defaults to the current branch.")
    parser.add_argument("--dry-run", action="store_true", help="Print commands without running them.")
    parser.add_argument(
        "--skip-pull",
        action="store_true",
        help="Skip `git pull --rebase` before pushing.",
    )
    args = parser.parse_args()

    root = repo_root(Path.cwd())
    branch = args.branch or current_branch(root)
    message = args.message or f"chore: auto update {datetime.now().strftime('%Y-%m-%d %H:%M')}"

    print(f"Repo: {root}")
    print(f"Branch: {branch}")
    print(f"Remote: {args.remote}")

    if has_any_changes(root):
        run(["git", "add", "-A"], cwd=root, dry_run=args.dry_run)
        if has_staged_changes(root) or args.dry_run:
            run(["git", "commit", "-m", message], cwd=root, dry_run=args.dry_run)
    else:
        print("No local changes to commit.")

    if not args.skip_pull:
        run(["git", "pull", "--rebase", args.remote, branch], cwd=root, dry_run=args.dry_run)

    push_cmd = ["git", "push", args.remote, branch]
    if not upstream_exists(root, branch):
        push_cmd = ["git", "push", "-u", args.remote, branch]
    run(push_cmd, cwd=root, dry_run=args.dry_run)

    print("\nDone: changes are committed and pushed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
