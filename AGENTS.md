# Working in this project

Read the [architecture and navigation map](docs/architecture.md). For state or storage also follow
[Settings](docs/settings.md) from UI to persistence. Where these instructions and the code disagree,
the code is the source of truth: keep working code as it is and report the mismatch.

- Model screens and ViewModels on `:feature:settings`. Keep shared controls and tokens in
  `:core:designsystem`. Wire Koin through `CommonModules` and `PlatformModules` in `:shared`.
  For a new module follow [Add a feature module](docs/architecture.md#add-a-feature-module).
- Follow `SettingsViewModel` → `:core:domain` → `SettingsRepository` → `Storage` / `StorageImpl`
  → `AppPreferences`. Preserve existing keys and check defaults, restart, reset and failed writes.
- Use `appString` from `:resources`. Give every `strings.xml` the keys of the default language in `values/`.
  `prepareLocalizedResources` lists languages, not keys. Check the enabled languages in [README](README.md).
  [Add a language](docs/settings.md#add-a-language) lists every file to change.
- For routes, follow [Add a destination](docs/architecture.md#add-a-destination) and check `Navigator`,
  `NavigationShell`, [restoration](docs/architecture.md#entry-points-and-restoration), repeat selection,
  Back, deep links and both sides of the 599/600 dp boundary.

## Logging

Inject `Logger` from `:core:logger` through Koin. Keep tokens, passwords and personal data out of
messages and attached exceptions. Leave release logging disabled unless explicitly requested.
Restrict the following APIs to platform log sinks, even when no import is needed.
`./gradlew detekt` runs `checkLogCalls`, which fails on such calls in `src` outside the sinks.

- `println` on all targets
<!-- if android -->
- Android `Log`
<!-- endif -->
<!-- if ios -->
- iOS `NSLog`
<!-- endif -->
<!-- if web -->
- Browser `console`
<!-- endif -->

## Choose checks from the root

Use `.\gradlew.bat` on Windows. Report commands, actual results and remaining gaps.
If Gradle cannot start or resolve dependencies, report the exact error and keep the daemon JVM criteria,
the repositories and the wrapper unchanged. A refusal by a network proxy or an HTTP 429 is an environment
problem, not a project defect. `sh .agents/prepare-checks.sh` prepares a fresh environment by running
the checks once. Its header lists the hosts a build needs.

- Kotlin and Gradle Kotlin DSL — `./gradlew detekt`. For supported fixes use
  `./gradlew detekt --auto-correct --rerun`, review the diff and rerun the check.
  Keep [ktlint settings](config/detekt/detekt.yml) aligned with [.editorconfig](.editorconfig).
<!-- if template -->
- Generator, translations, instructions and CI — once the lead has staged new files, run
  `python3 -m unittest discover -s tools` in a POSIX Git checkout.
  Follow [template maintenance](.agents/skills/template-maintenance/SKILL.md) for new inputs.
<!-- endif -->
<!-- if android -->
- Android — `./gradlew :androidApp:assembleDebug`. `./gradlew testAndroidHostTest` runs the `commonTest` tests
  on the host JVM. Only these two need the SDK.
<!-- endif -->
<!-- if ios -->
- iOS — `./gradlew iosSimulatorArm64Test` on an Apple silicon Mac with an iOS Simulator.
  Build the app in Xcode for changes to the host.
<!-- endif -->
<!-- if web -->
- Web — `./gradlew :webApp:jsBrowserDistribution`. For browser storage run
  `./gradlew :core:storage:js:jsBrowserTest` with Chrome. Check history and unknown fragments manually.
<!-- endif -->
<!-- if desktop -->
- Desktop — `./gradlew :desktopApp:jar`. Use `./gradlew jvmTest detekt` across modules.
  For shared UI alone, `./gradlew :shared:jvmTest detekt` runs interactive tests and omits other modules' JVM tests.

## Screenshot tests

Render and compare only in GitHub Actions. Never set `GITHUB_ACTIONS` locally, run Roborazzi locally
or edit PNGs by hand. Local JVM tests compile the guarded cases and skip them whole, interactions
and assertions included.
Follow the [screenshot workflow](.agents/skills/screenshot-workflow/SKILL.md) for changes and first runs.
<!-- endif -->

## Coordination

Work solo for small changes and be the lead yourself. For independent tasks, assign one editor per file
and clear boundaries.
Use [explorer](.codex/agents/explorer.toml) to trace code, [verifier](.codex/agents/verifier.toml)
for checks and [reviewer](.codex/agents/reviewer.toml) for independent review.
Claude Code reads copies of the roles and skills under `.claude`. Edit only the sources. PR checks run
`python3 .github/ci/agent_mirrors.py --check`. Without `--check` it rewrites the copies.
Only the lead manages the branch, index and commits, preserves unrelated edits and reviews the combined diff.
Push, open or merge a PR, dispatch a writing workflow or release only with authorization for that action.
<!-- if template -->
Follow [pr-workflow](.agents/skills/pr-workflow/SKILL.md) when starting changes or preparing a PR.
<!-- endif -->
