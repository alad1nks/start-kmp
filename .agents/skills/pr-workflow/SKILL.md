---
name: pr-workflow
description: Start new tasks in start-kmp from the latest main branch and prepare pull requests for completed changes. Use when starting a new task that modifies files or when asked to create a PR; continue existing tasks on their working branch.
---

# Branch and PR workflow

## Starting a new task

Before changing files, check `git status --short --branch` and the current branch.
This repository uses `main` as its default branch and `origin` as its remote.

With a clean working tree, switch to the main branch and pull updates:

```bash
git switch main
git pull --ff-only origin main
```

Only after a successful update, create a separate working branch named for the task.
If switching branches or updating with fast-forward fails, investigate the cause. Do not discard local commits
or replace `--ff-only` with a forced update or an automatic merge.

If there are uncommitted changes, first determine whether they belong to the current task.
Preserve them: do not automatically use `reset --hard`, `clean`, `stash`, or discard files.
If the ownership of the changes is unclear, ask the user how to proceed.

## Continuing a task and creating a PR

Continue an existing task on its working branch. A request to create a PR after completing changes
is not a new task: do not switch to `main` over the prepared work.
If changes were already made on `main`, move them to a new working branch with `git switch -c`.

Before committing, review the diff and run checks appropriate to the changes.
Include only files belonging to the task in the commit. Before publishing, fetch the latest base with
`git fetch origin main` and review the diff against `origin/main`.

Create a PR only when the user requests it or has already authorized it for the current task.
Push the working branch to `origin` and open a PR targeting `main`. Describe the resulting changes,
checks performed, and limitations. When using `gh` with a multiline description,
use `--body-file`. Verify that the PR uses the intended branch and contains only the task's changes;
return its link to the user. Do not merge the PR without a separate instruction.
