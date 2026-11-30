"""
Integration and End-to-End tests for git-worktree-agent-mesh.
Runs inside an ephemeral, temporary Git repository.
"""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from git_worktree_agent_mesh.manager import WorktreeMesh, find_git_root


class TestWorktreeMesh(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix="mesh_test_repo_")
        self.repo_path = Path(self.test_dir) / "test_repo"
        self.repo_path.mkdir(parents=True)

        # Initialize Git repo
        subprocess.run(["git", "init", "-b", "main"], cwd=self.repo_path, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.name", "AgentTest"], cwd=self.repo_path, check=True)
        subprocess.run(["git", "config", "user.email", "agent@test.local"], cwd=self.repo_path, check=True)

        # Initial commit
        initial_file = self.repo_path / "README.md"
        initial_file.write_text("# Test Repo\n", encoding="utf-8")
        subprocess.run(["git", "add", "."], cwd=self.repo_path, check=True, capture_output=True)
        subprocess.run(["git", "commit", "-m", "init"], cwd=self.repo_path, check=True, capture_output=True)

        self.mesh = WorktreeMesh(repo_root=self.repo_path)

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_find_git_root(self):
        detected = find_git_root(self.repo_path)
        self.assertEqual(detected, self.repo_path.resolve())

    def test_create_and_list_worktree(self):
        wt_path = self.mesh.create("agent-1", "feature/test-1")
        self.assertTrue(Path(wt_path).exists())

        worktrees = self.mesh.list()
        self.assertGreaterEqual(len(worktrees), 2)

        # Check worktree is isolated
        agent_file = Path(wt_path) / "agent_output.txt"
        agent_file.write_text("code from agent 1\n", encoding="utf-8")
        subprocess.run(["git", "add", "."], cwd=wt_path, check=True, capture_output=True)
        subprocess.run(["git", "commit", "-m", "agent 1 work"], cwd=wt_path, check=True, capture_output=True)

        # Ensure main repo didn't receive uncommitted changes
        self.assertFalse((self.repo_path / "agent_output.txt").exists())

    def test_merge_via_staging(self):
        wt_path = self.mesh.create("agent-worker", "feat/auth")
        auth_file = Path(wt_path) / "auth.py"
        auth_file.write_text("def auth(): return True\n", encoding="utf-8")
        subprocess.run(["git", "add", "."], cwd=wt_path, check=True, capture_output=True)
        subprocess.run(["git", "commit", "-m", "feat: add auth"], cwd=wt_path, check=True, capture_output=True)

        success = self.mesh.merge_via_staging(
            worker_branches=["feat/auth"],
            target_branch="main"
        )
        self.assertTrue(success)

        self.assertTrue((self.repo_path / "auth.py").exists())


if __name__ == "__main__":
    unittest.main()
