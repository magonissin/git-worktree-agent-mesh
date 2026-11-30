"""
Command Line Interface for git-worktree-agent-mesh
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from .manager import WorktreeMesh, find_git_root


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="git-worktree",
        description="Atomic Git Worktree manager for concurrent AI coding agents."
    )
    parser.add_argument(
        "--repo",
        default=None,
        help="Path to repository root (defaults to auto-detected Git root)."
    )
    parser.add_argument(
        "--worktrees-dir",
        default=None,
        help="Custom directory to store worktrees."
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # Command: create
    create_p = subparsers.add_parser("create", help="Create an isolated worktree.")
    create_p.add_argument("--name", required=True, help="Name of the worktree directory.")
    create_p.add_argument("--branch", required=True, help="Branch name for this worktree.")
    create_p.add_argument("--base", default="main", help="Base reference branch (default: main).")

    # Command: list
    list_p = subparsers.add_parser("list", help="List all active worktrees.")
    list_p.add_argument("--json", action="store_true", help="Output in structured JSON format.")

    # Command: remove / clean
    remove_p = subparsers.add_parser("remove", help="Remove a worktree.")
    remove_p.add_argument("--name", required=True, help="Worktree name or path.")
    remove_p.add_argument("--delete-branch", action="store_true", help="Delete branch as well.")

    # Command: merge
    merge_p = subparsers.add_parser("merge", help="Merge worker branches via non-blocking staging.")
    merge_p.add_argument("--branches", nargs="+", required=True, help="Branches to merge.")
    merge_p.add_argument("--target", default="main", help="Target branch (default: main).")
    merge_p.add_argument("--test", default=None, help="Command to test staging before applying merge.")
    merge_p.add_argument("--message", default=None, help="Commit message.")

    args = parser.parse_args()

    try:
        mesh = WorktreeMesh(repo_root=args.repo, worktrees_dir=args.worktrees_dir)
    except Exception as exc:
        print(f"[❌ ERROR] {exc}", file=sys.stderr)
        sys.exit(1)

    if args.command == "create":
        try:
            wt_path = mesh.create(name=args.name, branch=args.branch, base_ref=args.base)
            print(f"[✅ OK] Worktree ready at: {wt_path}")
        except Exception as exc:
            print(f"[❌ ERROR] {exc}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "list":
        worktrees = mesh.list()
        if args.json:
            print(json.dumps(worktrees, indent=2))
        else:
            print(f"📦 Active Worktrees ({len(worktrees)}):")
            for wt in worktrees:
                branch = wt.get("branch") or "detached"
                print(f"  • {wt['worktree']} [{branch}] ({wt.get('head', '')[:7]})")

    elif args.command == "remove":
        success = mesh.remove(name=args.name, delete_branch=args.delete_branch)
        if success:
            print(f"[✅ OK] Worktree '{args.name}' removed.")
        else:
            print(f"[❌ ERROR] Failed to remove '{args.name}'.", file=sys.stderr)
            sys.exit(1)

    elif args.command == "merge":
        print(f"🔄 Integrating {args.branches} into '{args.target}' via staging...")
        success = mesh.merge_via_staging(
            worker_branches=args.branches,
            target_branch=args.target,
            test_cmd=args.test,
            commit_message=args.message,
        )
        if success:
            print(f"[✅ OK] Successfully merged into '{args.target}' with zero parent UI flicker.")
        else:
            print("[❌ MERGE_FAILED] Integration aborted due to conflicts or test failure.", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()
