# Screenshot tests

- Generate screenshots only in the GitHub Actions `screenshots` job in
  [.github/workflows/pr-checks.yml](.github/workflows/pr-checks.yml).
  Never render them locally, set `GITHUB_ACTIONS` locally, or edit baseline PNGs by hand.
- Put shared UI screenshot tests in `shared/src/jvmTest/kotlin` with class names ending in
  `ScreenshotTest`. Use fixed test data, dimensions and theme.
- Run `./gradlew :shared:jvmTest :shared:ktlintCheck` locally to compile the tests and check formatting.
  Local JVM test runs skip screenshot tests. Only CI can verify the images.
- For an intentional visual change, review the PR run's `screenshots` artifact. Copy only approved
  PNGs unchanged into `shared/src/jvmTest/screenshots/`, commit them with the change and confirm that
  the next PR run passes. Investigate unexpected mismatches before updating baselines.
