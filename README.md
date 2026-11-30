# 🌲 git-worktree-agent-mesh

> Atomic, ephemeral Git worktrees and non-blocking merges for concurrent AI coding agents.  
> Zero external dependencies — pure Python standard library.

---

## ⚡ Highlights

* **Concurrent Agent Isolation:** Let multiple autonomous agents (Antigravity, Cursor, Claude Code, Aider) work on separate branches in parallel without file collisions.
* **No Parent IDE Flicker:** Staging merges occur via isolated ephemeral worktrees. Your active editor session remains completely untouched.
* **Pure Python (Stdlib Only):** Zero pip dependencies. Uses your system's native `git` CLI directly.
* **Automatic Recovery:** Handles `index.lock` contention and Windows file-locking retry mechanisms automatically.
* **Dual Interface:** Use as a command-line utility or import directly into your Python orchestration pipeline.

---

## 🚀 Quickstart

### 1. Installation
```bash
git clone https://github.com/magonissin/git-worktree-agent-mesh.git
cd git-worktree-agent-mesh
pip install -e .
```

### 2. Command Line Usage

```bash
# Create an isolated workspace for Agent 1
git-worktree create --name agent-auth --branch feat/jwt-auth

# List all active worktrees
git-worktree list

# Safely merge worker branches with zero IDE interruption
git-worktree merge --branches feat/jwt-auth feat/database --target main

# Remove finished worktree
git-worktree remove --name agent-auth --delete-branch
```

---

## 🐍 Python Library Usage

```python
from git_worktree_agent_mesh import WorktreeMesh

# Auto-discovers the active Git repository root
mesh = WorktreeMesh()

# 1. Create an isolated workspace for a worker agent
agent_ws = mesh.create(name="worker-1", branch="feature/new-api")

# Agent writes files inside agent_ws...

# 2. Integrate changes safely through staging
success = mesh.merge_via_staging(
    worker_branches=["feature/new-api"],
    target_branch="main"
)

if success:
    print("Branch integrated successfully!")
```

---

## 🛡️ License

Distributed under the Apache License 2.0.
