---
name: screenshot-workflow
description: Diagnose Roborazzi differences, bootstrap a new repository or refresh intentional Desktop UI references in GitHub Actions.
---

<!-- Copy of .agents/skills/screenshot-workflow/SKILL.md. Edit that file, then run python3 .github/ci/agent_mirrors.py. -->

# Verify visual changes

1. Inspect the [PR check](../../../.github/workflows/pr-checks.yml) and its **screenshots**
   artifact for the intended revision. Compare expected, actual and diff images. Explain
   missing, changed or obsolete references. Fix unintended regressions before recording.
2. Put shared cases in `shared/src/jvmTest/kotlin` with class names ending in `ScreenshotTest`.
   Follow `AppScreenshotTest` for the CI guard, fixed data, dimensions, theme and strict comparison.
   Run `./gradlew :shared:jvmTest detekt` locally for interaction tests and compilation.
   Respect the [CI-only rules](../../../AGENTS.md). Cleanup is safe only on full CI runs.
3. For a new repository, first land [Generate screenshots](../../../.github/workflows/generate-screenshots.yml)
   on the default branch so manual dispatch is available. If references are absent, record them
   on a feature branch before the first PR.
4. The lead needs authorization to push and dispatch. Check the repository, local branch and
   `git rev-parse HEAD`. Push intended changes to a same-repository feature branch.
   Verify its remote tip matches that SHA. Never use main, master or tags.
   Run `gh workflow run generate-screenshots.yml --ref <branch>`. Match branch and SHA using
   `gh run list --workflow generate-screenshots.yml --branch <branch> --json databaseId,headSha,status`,
   then `gh run watch <run-id> --exit-status`. Inspect **generated-screenshot-reports** on failure.
   If the branch advanced, reconcile changes and recheck the SHA before any authorized retry.
5. The full run records, cleans and verifies without write access. A separate job without
   Gradle accepts only PNG files with plain names and pushes a PNG-only commit if needed.
   Run `git pull --ff-only origin <branch>` and `git diff --no-renames --name-status <sha> HEAD`.
   Inspect every added, changed and deleted image in `shared/src/jvmTest/screenshots/`,
   including old versions of deletions. Investigate unrelated changes.
6. A push by the workflow raises no PR event. If the run pushed and the branch has an open PR
   targeting main or master, its `recheck` job starts every PR check on the new commit.
   Match `headSha` to the pulled HEAD using
   `gh run list --workflow pr-checks.yml --branch <branch> --event workflow_dispatch --json databaseId,headSha,status,conclusion`,
   then `gh run watch <run-id> --exit-status`. That run tests the branch head, not the merge
   with the base. Without an open PR, opening one starts the checks. If `recheck` failed, the
   lead needs authorization to run `gh workflow run pr-checks.yml --ref <branch>`.
   <!-- if web -->
   The PR comment and web preview keep describing the previous commit until the next PR event.
   <!-- endif -->
   Report the run, SHA, review outcome and the PR check result for the resulting revision.
