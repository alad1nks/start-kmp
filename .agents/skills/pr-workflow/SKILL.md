---
name: pr-workflow
description: Choose whether changes belong in a new or existing PR in start-kmp, start new branches from the latest main, and create a PR after completing changes on a new branch. Use when starting a task that modifies files or when asked to create or update a PR.
---

# Branch and PR workflow

## Starting a new task

Before changing files, check `git status --short --branch` and the current branch.
This repository uses `main` as its default branch and `origin` as its remote.

Before switching branches or editing files, check for open PRs in this repository:

```bash
gh pr list --state open --json number,title,headRefName,url
```

If any PR is open and the user has not already chosen a destination for this task, show the open PRs
and ask whether to put the changes in a new PR or an existing one. If there are multiple open PRs,
ask which one to use. Wait for the answer before switching branches or making changes.
Do not infer the destination from the current branch or similarity to a PR's title.
If the PR lookup fails, resolve the lookup or ask the user; do not treat failure as an empty list.

For an existing PR, check out its head branch and bring it up to date without discarding local work.
Make the changes there and update that PR instead of creating another one.

If there are no open PRs, or the user chooses a new PR, use the following steps.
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

Once the user has chosen a destination, keep that choice for follow-ups to the same task; do not ask again
unless the user changes direction or the chosen PR has been closed or merged. If no destination was chosen
and open PRs exist, apply the question above before further edits or publishing.

Continue an existing task on its selected working branch. A request to create a PR after completing changes
is not a new task: do not switch to `main` over the prepared work.
If changes were already made on `main`, move them to a new working branch with `git switch -c`.

Before committing, review the diff and run checks appropriate to the changes.
Include only files belonging to the task in the commit. Before publishing, fetch the latest base with
`git fetch origin main` and review the diff against `origin/main`.

After completing and validating changes on a new working branch, commit them, push the branch to `origin`,
and create a PR targeting `main` as part of finishing the task. Do not wait for a separate request to create
the PR or stop after leaving local changes. This is the user's standing preference for this repository;
honor any explicit instruction to keep changes local or not create a PR.

For an existing PR, push the completed changes to its selected branch and update that PR without opening
a duplicate. Describe the final changes, checks performed, and limitations in the PR description.
When using `gh` with a multiline description,
use `--body-file`. Verify that the PR uses the intended branch and contains only the task's changes;
return its link to the user. Do not merge the PR without a separate instruction.
