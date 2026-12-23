# Logging

- Inject `Logger` from `:core:logger` through Koin.
- Use `println`, Android `Log`, `NSLog` and browser `console` directly only in platform log sinks.
- Keep tokens, passwords and personal data out of log messages and attached exceptions.
- Leave release logging disabled unless explicitly requested.

# Kotlin checks

- Run `./gradlew detekt` from the root. Use `./gradlew detekt --auto-correct --rerun` for supported fixes.
- Keep the ktlint wrapper settings in `config/detekt/detekt.yml` aligned with `.editorconfig`.

# Screenshot tests

- Render screenshots only in GitHub Actions. Never set `GITHUB_ACTIONS` locally, run Roborazzi
  locally or edit PNGs by hand.
- Put shared UI tests in `shared/src/jvmTest/kotlin` with class names ending in `ScreenshotTest`.
  Follow `AppScreenshotTest` for the CI guard, fixed data, dimensions, theme and strict comparison.
- Run `./gradlew :shared:jvmTest detekt` locally. Screenshot tests compile and skip rendering.
- Keep cleanup limited to full CI runs. A filtered run can delete references for skipped tests.

## Intentional visual changes

1. Push the changes to the task branch before opening a PR. Run
   [Generate screenshots](.github/workflows/generate-screenshots.yml) with
   `gh workflow run generate-screenshots.yml --ref <branch>`. Use a feature branch in this repository.
   The workflow rejects `main`, `master` and tags.
2. Find the run for the pushed commit with
   `gh run list --workflow generate-screenshots.yml --branch <branch>` and wait for
   `gh run watch <run-id> --exit-status` to succeed. Inspect `generated-screenshot-reports` on failure.
3. The workflow records and verifies the full suite and pushes only changed PNGs under
   `shared/src/jvmTest/screenshots/`, including deletions. Unchanged references produce no commit.
   If a concurrent push causes the run to fail, sync the branch and rerun.
4. Run `git pull --ff-only origin <branch>` and review all changed images and deletions before
   opening the PR. Fix unexpected changes and repeat generation. Confirm the read-only
   [PR check](.github/workflows/pr-checks.yml) passes. Inspect its `screenshots` artifact for diffs.

## First run after merge

Manual dispatch requires the workflow on the default branch. For the migration PR, keep the existing
PNGs and inspect the PR report for any mismatches. Once merged, run generation on a new branch from
updated `main`. Open a follow-up PR only if the workflow produces reviewed reference changes.
