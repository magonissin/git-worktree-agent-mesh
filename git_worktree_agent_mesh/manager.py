"""
git-worktree-agent-mesh
Atomic, ephemeral Git worktrees and non-blocking merges for concurrent AI coding agents.
Zero external dependencies (pure Python standard library).
"""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import time
import uuid
from typing import Any, Dict, List, Optional


def find_git_root(start_path: Optional[str | Path] = None) -> Path:
    """Discovers the root of the active Git repository dynamically."""
    cwd = Path(start_path or Path.cwd()).resolve()
    try:
        res = subprocess.run(
            ["git", "-C", str(cwd), "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            check=True,
            encoding="utf-8",
            errors="replace",
        )
        return Path(res.stdout.strip()).resolve()
    except Exception as exc:
        raise RuntimeError(f"Not inside a valid Git repository: {cwd}") from exc


class WorktreeMesh:
    """
    Manages isolated Git worktrees and branch lifecycles for multi-agent workflows.
    Zero external dependencies.
    """

    def __init__(
        self,
        repo_root: Optional[str | Path] = None,
        worktrees_dir: Optional[str | Path] = None,
    ) -> None:
        self.repo_root = Path(repo_root).resolve() if repo_root else find_git_root()
        if worktrees_dir:
            self.worktrees_dir = Path(worktrees_dir).resolve()
        else:
            # Default to sibling worktrees folder to keep repo root completely clean
            self.worktrees_dir = (self.repo_root.parent / f"{self.repo_root.name}-worktrees").resolve()
        self.worktrees_dir.mkdir(parents=True, exist_ok=True)

    def _run_git(
        self, args: list[str], check: bool = False, max_retries: int = 3
    ) -> subprocess.CompletedProcess[str]:
        """Runs a Git command against the main repo with index.lock retry handling."""
        cmd = ["git", "-C", str(self.repo_root)] + args
        for attempt in range(max_retries):
            res = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=False,
                encoding="utf-8",
                errors="replace",
            )
            if res.returncode == 0:
                return res
            if "index.lock" in res.stderr and attempt < max_retries - 1:
                time.sleep(0.5)
                continue
            if check and res.returncode != 0:
                raise subprocess.CalledProcessError(res.returncode, cmd, res.stdout, res.stderr)
            return res
        return res

    def _branch_exists(self, branch_name: str) -> bool:
        """Verifies if a local Git branch exists."""
        res = self._run_git(["rev-parse", "--verify", f"refs/heads/{branch_name}"])
        return res.returncode == 0

    def create(
        self,
        name: str,
        branch: str,
        base_ref: str = "main",
    ) -> str:
        """
        Creates an isolated worktree for an agent.
        Prunes stale trees, safely recreates branches if necessary.
        Returns the absolute path to the worktree.
        """
        self._run_git(["worktree", "prune"])
        target_path = (self.worktrees_dir / name).resolve()

        if target_path.exists():
            self._run_git(["worktree", "remove", "--force", str(target_path)])
            self._run_git(["worktree", "prune"])
            if target_path.exists():
                shutil.rmtree(target_path, ignore_errors=True)

        if self._branch_exists(branch):
            self._run_git(["branch", "-D", branch])

        add_res = self._run_git(
            ["worktree", "add", "-b", branch, str(target_path), base_ref]
        )
        if add_res.returncode != 0:
            raise RuntimeError(
                f"Failed to create worktree '{name}' on branch '{branch}': {add_res.stderr.strip()}"
            )

        return str(target_path)

    def remove(
        self,
        name: str,
        delete_branch: bool = False,
        branch: Optional[str] = None,
    ) -> bool:
        """Removes a worktree and cleans up disk artifacts safely."""
        target_path = Path(name)
        worktree_path = (
            target_path.resolve()
            if target_path.is_absolute()
            else (self.worktrees_dir / name).resolve()
        )

        self._run_git(["worktree", "remove", "--force", str(worktree_path)])
        self._run_git(["worktree", "prune"])

        if worktree_path.exists():
            import gc
            for _ in range(3):
                gc.collect()
                shutil.rmtree(worktree_path, ignore_errors=True)
                if not worktree_path.exists():
                    break
                time.sleep(0.4)

        if delete_branch:
            target_branch = branch or name
            if target_branch and self._branch_exists(target_branch):
                self._run_git(["branch", "-D", target_branch])

        return True

    def list(self) -> list[dict[str, Any]]:
        """Lists active worktrees parsed into structured objects."""
        res = self._run_git(["worktree", "list", "--porcelain"])
        if res.returncode != 0:
            return []

        worktrees: list[dict[str, Any]] = []
        current: dict[str, Any] = {}

        for raw_line in res.stdout.splitlines():
            line = raw_line.strip()
            if not line:
                if current and "worktree" in current:
                    worktrees.append(current)
                    current = {}
                continue

            if line.startswith("worktree "):
                if current and "worktree" in current:
                    worktrees.append(current)
                    current = {}
                raw_path = line[len("worktree ") :].strip()
                current["worktree"] = str(Path(raw_path).resolve())
                current["head"] = ""
                current["branch"] = None
            elif line.startswith("HEAD "):
                current["head"] = line[len("HEAD ") :].strip()
            elif line.startswith("branch "):
                current["branch"] = line[len("branch ") :].strip()
            elif line in ("detached", "bare"):
                current["branch"] = line

        if current and "worktree" in current:
            worktrees.append(current)

        return worktrees

    def merge_via_staging(
        self,
        worker_branches: list[str],
        target_branch: str = "main",
        test_cmd: Optional[str | list[str]] = None,
        commit_message: Optional[str] = None,
    ) -> bool:
        """
        Unifies multiple agent worker branches in an ephemeral staging worktree.
        Guarantees the parent repository NEVER undergoes git checkout, preventing IDE/UI flicker.
        Executes optional test_cmd before applying changes to target_branch.
        """
        mission_id = f"mission-{uuid.uuid4().hex[:8]}"
        staging_branch = f"staging/{mission_id}"
        staging_wt_name = f"staging-{mission_id}"

        try:
            staging_path = self.create(staging_wt_name, staging_branch, base_ref=target_branch)
        except Exception as err:
            print(f"[ERROR] Failed to create staging worktree: {err}")
            return False

        try:
            # 1. Merge worker branches into staging worktree
            for w_branch in worker_branches:
                merge_res = subprocess.run(
                    ["git", "-C", staging_path, "merge", "--no-ff", w_branch, "-m", f"integrate {w_branch}"],
                    capture_output=True,
                    text=True,
                )
                if merge_res.returncode != 0:
                    print(f"[MERGE_CONFLICT] Conflict while integrating '{w_branch}': {merge_res.stderr.strip()}")
                    return False

            # 2. Run verification test suite in staging if requested
            if test_cmd:
                cmd = test_cmd if isinstance(test_cmd, list) else test_cmd.split()
                test_res = subprocess.run(cmd, cwd=staging_path, capture_output=True, text=True)
                if test_res.returncode != 0:
                    print(f"[TEST_FAILED] Verification suite failed in staging:\n{test_res.stderr or test_res.stdout}")
                    return False

            # 3. Merge changes into target branch without breaking worktree or checked-out branch
            msg = commit_message or f"merge: mesh integration of {', '.join(worker_branches)}"
            merge_parent = self._run_git(["merge", "--ff-only", staging_branch])
            if merge_parent.returncode != 0:
                merge_parent = self._run_git(["merge", "--no-ff", staging_branch, "-m", msg])
                if merge_parent.returncode != 0:
                    print(f"[MERGE_ERROR] Could not integrate staging branch into target: {merge_parent.stderr.strip()}")
                    return False

            return True

        finally:
            # Ephemeral staging cleanup
            self.remove(staging_wt_name, delete_branch=True, branch=staging_branch)
