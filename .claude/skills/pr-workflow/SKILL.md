---
name: pr-workflow
description: Prepare a new task branch in start-kmp, continue work or prepare an authorized pull request.
---

<!-- Copy of .agents/skills/pr-workflow/SKILL.md. Edit that file, then run python3 .github/ci/agent_mirrors.py. -->

# Branch and PR workflow

Subagents stay on the assigned branch and leave Git state to the lead. A read-only review
requires no branch change. For edits, the lead checks `git status --short --branch` first.

1. Continue an existing task on its working branch, including when asked to open its PR.
   If task edits already exist on main, preserve them with `git switch -c <task>`.
   Protect unrelated work. Resolve uncertain ownership before switching. Never discard,
   stash or overwrite edits automatically.
2. For a new task in a clean tree, run `git switch main`, then `git pull --ff-only origin main`.
   Only after both succeed, run `git switch -c <task>`. Investigate divergence without forcing an update.
3. Review the combined diff, including new files. Stage only task files, then run
   [applicable checks](../../../AGENTS.md): the setup tests skip untracked files. They read the
   working copy, so stage every later fix as well. Inspect `git diff --cached` and
   `git diff --cached --check` before committing.
4. Before authorized publication, fetch with `git fetch origin main` and review
   `git diff origin/main...HEAD` alongside any remaining local edits. For intentional UI
   changes follow [screenshot-workflow](../screenshot-workflow/SKILL.md) before opening the PR.
5. Push and open a PR only when authorized. Target main, describe changes, checks and gaps,
   and use `gh pr create --body-file` for multiline text. Verify the base, head, files and
   `pr-ready` status. Return the URL or report the local branch and unpublished state.
   Merging requires separate authorization.
