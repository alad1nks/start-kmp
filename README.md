# start-kmp

A Kotlin Multiplatform starter template for new Android, iOS, Desktop (JVM), and Web (Kotlin/JS) applications.
Run [setup.sh](#creating-your-own-project) to generate an independent app with a shared Compose Multiplatform UI.

## Included features

- Shared Compose Multiplatform and Material 3 UI, with separate entry points for all four platforms.
- Separate modules for UI, use cases, repositories, models, and settings storage.
- Opt-in local logging with configurable levels and [custom sinks](#logging).
- Koin dependency injection, with ViewModel and Flow for UI state.
- Theme and language persistence using DataStore on Android/iOS/Desktop and `localStorage` in the browser.
- An adaptive Settings screen with system, light and dark themes, plus English, Russian and Kazakh translations.
- An About section with the app version and platform.
- A Gradle version catalog and Detekt with the official ktlint wrapper.

Home opens first on all platforms. [Navigation](#navigation) connects it to Settings and handles deep links.
The template does not include a network layer or a database.
The sections below the setup guide describe the full template checkout.

## Environment

The library and Gradle plugin versions below were checked against Google Maven, Maven Central,
the Gradle Plugin Portal, and official releases on December 20, 2026. The project uses stable releases.
See [gradle/libs.versions.toml](gradle/libs.versions.toml) for the version catalog.

| Component | Project version |
| --- | --- |
| Kotlin (including Compose Compiler and kotlin-test) | 2.5.0 |
| Compose Multiplatform | 1.13.0 |
| Material 3 | 1.13.0 |
| Android Gradle Plugin | 9.5.3 |
| Gradle Wrapper | 9.9.4 |
| Gradle daemon JVM | Amazon JDK 21 |
| Android SDK | compile 37.1, target 37, min 28 |
| iOS deployment target | 18.2 |
| Koin / DataStore / Coroutines | 4.2.2 / 1.3.0 / 1.11.0 |
| AndroidX Activity | 1.13.1 |
| JetBrains Lifecycle | 2.11.0 |
| JetBrains Navigation 3 UI | 1.2.0 |
| Detekt Gradle plugin and ktlint wrapper | 2.0.0-alpha.8 |
| Foojay resolver convention | 1.0.0 |

The catalog pins [Material 3](https://repo.maven.apache.org/maven2/org/jetbrains/compose/material3/material3/maven-metadata.xml)
separately from Compose Multiplatform. The Koin BOM aligns the Koin modules.
The Detekt plugin and wrapper share one version in the catalog. See the
[Detekt compatibility table](https://detekt.dev/docs/introduction/compatibility/) when upgrading Kotlin, Gradle or AGP.

To check for updates, use the official releases for [Kotlin](https://kotlinlang.org/docs/releases.html),
[Compose Multiplatform](https://github.com/JetBrains/compose-multiplatform/releases),
[AGP](https://developer.android.com/build/releases/about-agp), and
[the current Gradle release](https://services.gradle.org/versions/current).
According to the [Kotlin compatibility table](https://kotlinlang.org/docs/gradle-configure-project.html),
Kotlin 2.5.0 fully supports Gradle up to 9.8.1 and AGP up to 9.4.1.
This project uses Gradle 9.9.4 and AGP 9.5.3, which are outside that range.
Verify builds for all targets when making further updates.

Git and an installed JDK are required. Gradle daemon JVM criteria are defined in
[gradle/gradle-daemon-jvm.properties](gradle/gradle-daemon-jvm.properties): version 21, vendor Amazon.
If a matching JVM is unavailable, Gradle can download it using the URLs in that file; the first build needs network access.
The Android setting `jvmTarget = JVM_11` controls bytecode compatibility, not the JVM used to run Gradle.

For Android, install Android SDK Platform 37.1 and configure the SDK path in Android Studio
or through `sdk.dir` in a local `local.properties` file, which is excluded from Git.
For iOS, use macOS and Xcode with an SDK that supports the project's deployment target.
The configured targets are `iosArm64` and `iosSimulatorArm64`; there is no Intel simulator target (`iosX64`).
For Web, a browser is required. Gradle is configured for Kotlin/JS; there is no Wasm target.

## Creating your own project

Use Python 3.9+ (standard library only) and a POSIX shell. Start from a fresh checkout.
The generator reads the template and creates a **new directory** beside it. The original
checkout stays intact, so you can generate several projects from it.

```bash
git clone https://github.com/alad1nks/start-kmp.git
cd start-kmp
./setup.sh
```

Enter the display name, Gradle project name and base package. Press Enter at the last two
prompts to include all four platforms and all three languages. To preview the same process
without writing files, run `./setup.sh --dry-run`.

For an unattended build, pass `--non-interactive` and all three names. For example, preview
a mobile app with Russian and Kazakh, then repeat without `--dry-run` to create it.

```bash
./setup.sh --non-interactive --app-name "Мой город" --project-name my-city \
  --package kz.example.mycity --platforms android,ios --languages ru,kk \
  --output ../my-city --dry-run
```

To create the full project with the default platform and language lists, run

```bash
./setup.sh --non-interactive --app-name "My Notes" --project-name my-notes --package org.example.notes
cd ../my-notes
git init -b main
./gradlew :shared:jvmTest detekt
```

Read the generated README for platform commands. Configure your own Git remote before pushing.
The generator runs no Git, Gradle or network commands. It excludes Git metadata, local properties,
build outputs, signing keys, setup tools and mobile release automation. It copies the Gradle wrapper JAR,
icons and any selected screenshot references byte for byte. It checks generated paths and text
for leftover `startkmp`, `start-kmp` and `alad1nks` identifiers before writing.

### Options and limitations

- `--app-name` sets the Android label, iOS display name, Desktop window title and Web title.
  Use printable text without Xcode build-setting substitutions. Quote names containing spaces in the shell.
- `--project-name` sets the Gradle root name, iOS product and DataStore filename prefix.
  Start with an ASCII letter and use letters, digits and single internal hyphens (up to 80 characters).
- `--package` (alias `--base-package`) sets Kotlin packages and paths, Android namespaces,
  application ID, iOS bundle ID, Desktop entry point and package name, and preference key prefix.
  Use up to 100 characters with at least two dot-separated segments of lowercase ASCII letters and digits, each beginning
  with a letter. Avoid language keywords and the reserved prefixes `android`, `java` and `kotlin`.
  Compose Resources uses `<package>.resources` as configured in `resources/build.gradle.kts`.
- `--platforms` accepts `android,ios,desktop,web` or any nonempty subset. Only selected apps,
  targets, storage backends and PR checks are included. Desktop includes the JVM tests,
  Roborazzi and the manual screenshot workflow. iOS includes the shared simulator tests
  even without Desktop. Render screenshots only in GitHub Actions.
- `--languages` accepts `en,ru,kk` or any nonempty subset. Both lists are case-insensitive,
  accept `all` and reject duplicates. `Language.SYSTEM` remains available. The first enabled
  language in EN → RU → KK order supplies the unqualified `values` resources, iOS development
  region and Web page language. Other enabled languages get qualified directories.
  The settings picker includes only enabled languages. With Desktop and a subset of languages,
  run **Generate screenshots** on a feature branch in the generated repository before the first PR.
  The template references show all three languages and only apply to the full language selection.
- `--output` specifies a new path outside the template, relative to the current working directory
  or absolute. The parent must exist. Existing destinations, including empty directories and
  symlinks, are rejected. The default is a sibling directory named after the Gradle project.
- Run `./setup.sh --help` for the CLI summary. On Windows use `python -B tools/project_init.py`
  with the same options. The generator targets this template's source layout and Gradle scripts.
  Run it before customizing them. Set signing credentials, versions, icons and release automation
  yourself. Module names, the `Shared` framework and the `webApp.js` entry point stay unchanged.

To test the generator from a Git checkout, run `python3 -m unittest discover -s tools`.
The tests use temporary copies under `build/` and check every nonempty platform combination.

## Running and building

Run commands from the repository root. On Windows, use `gradlew.bat` instead of `./gradlew`.
If the executable bit is missing on Unix, run `chmod +x gradlew`.
The commands below match the configured modules and plugins; they require the appropriate SDK/JDK installation.

### Android

```bash
./gradlew :androidApp:assembleDebug
```

APK: `androidApp/build/outputs/apk/debug/androidApp-debug.apk`.
To run the app, select the `androidApp` module and a device or emulator in Android Studio,
or install the build on a connected device with `./gradlew :androidApp:installDebug`.

Release builds require `release-key.jks` in the repository root.
Gradle reads `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS` and `ANDROID_KEY_PASSWORD` from the environment.
See [Mobile releases](#mobile-releases) for CI setup.

### Desktop

```bash
./gradlew :desktopApp:run
```

The distribution configuration lists DMG, MSI, and DEB formats.
Build a package for the current OS with `./gradlew :desktopApp:packageDistributionForCurrentOS`;
output is placed in `desktopApp/build/compose/binaries`.
Build each format on its corresponding OS.
The Compose Hot Reload plugin is not applied in the current configuration, so these instructions do not use `hotRun`.

### Web

```bash
./gradlew :webApp:jsBrowserDevelopmentRun
```

For a production build:

```bash
./gradlew :webApp:jsBrowserDistribution
```

Static build output is placed in `webApp/build/dist/js/productionExecutable`.
The entry point and HTML are in `webApp/src/webMain`.

### iOS

Open [iosApp/iosApp.xcodeproj](iosApp/iosApp.xcodeproj) in Xcode, select the `iosApp` scheme,
and choose a device or ARM64 simulator. To run on a device, configure the development team and bundle identifier
in `Config.xcconfig`. Then run the application from Xcode.

The `Compile Kotlin Framework` build phase calls `:shared:embedAndSignAppleFrameworkForXcode`.
The shared UI is exported as the static `Shared` framework, which is integrated through SwiftUI.
To build the framework separately on macOS:

```bash
./gradlew :shared:linkDebugFrameworkIosSimulatorArm64
./gradlew :shared:linkReleaseFrameworkIosArm64
```

These commands build the framework. Build the complete iOS application and distribution archive in Xcode.

## Project structure

| Module / directory | Purpose |
| --- | --- |
| [androidApp](androidApp) | Android application, `MainActivity`, manifest, and launcher resources |
| [iosApp](iosApp) | Xcode project and SwiftUI wrapper around `MainViewController` |
| [desktopApp](desktopApp) | JVM entry point, window, and installer configuration |
| [webApp](webApp) | Browser entry point using `ComposeViewport`, HTML, and CSS |
| [shared](shared) | Home, navigation, app-wide theme and language, Koin setup and platform adapters |
| [feature/settings](feature/settings) | Material 3 settings UI, `SettingsState`, `SettingsViewModel` and `SettingsModule` |
| [core/logger](core/logger) | Shared logger, log levels and platform console sinks |
| [core/model](core/model) | Shared models, currently `Language` |
| [core/domain](core/domain) | `GetDarkTheme`, `SetDarkTheme`, `GetLanguage`, `SetLanguage`, and their implementations |
| [core/data](core/data) | `SettingsRepository`, mapping stored language codes to the model |
| [core/storage/common](core/storage/common) | `AppPreferences` and `Storage` contracts, and the shared `StorageImpl` implementation |
| [core/storage/datastore](core/storage/datastore) | DataStore Preferences for Android, iOS, and JVM |
| [core/storage/js](core/storage/js) | `AppPreferences` implementation backed by browser `localStorage` |
| [core/designsystem](core/designsystem) | `AppTheme`, spacing, typography, shapes and reusable Compose controls |
| [resources](resources) | Compose Resources translations, `LocalAppLanguage` and `appString` |

Settings access flow:

```text
App → SettingsViewModel → GetDarkTheme / SetDarkTheme / GetLanguage / SetLanguage
                           ↓
                    SettingsRepository
                           ↓
                    Storage → AppPreferences
                                  ├─ DataStore (Android / iOS / JVM)
                                  └─ localStorage (JS)
```

`core/domain` depends on `core/data` and `core/model`; `core/data` depends on `core/model` and `core/storage/common`.
The concrete storage implementation is connected through platform-specific dependencies in `shared`.

Shared code lives in `src/commonMain`; platform code lives in `androidMain`, `iosMain`, `jvmMain`, and `jsMain`.
The `webApp` entry point is in `webMain`, while the `desktopApp` entry point is in `main`.
Platform differences use `expect`/`actual` declarations for `getPlatform`,
`PlatformModules`, and the DataStore file path.

`App()` creates a `KoinApplication` and loads `CommonModules + PlatformModules`.
Common modules register the ViewModel, use cases, repository, `Logger` and `Storage`;
platform modules register the `AppPreferences` implementation.

### Navigation

[Navigator](shared/src/commonMain/kotlin/com/alad1nks/startkmp/navigation/Navigator.kt)
owns the selected route. Home is always the root. Settings adds one entry and takes a typed
`Section` argument. About opens the same screen scrolled to its last section. Selecting Settings
from About returns to Appearance. Repeated selections never grow the stack.
[NavigationShell](shared/src/commonMain/kotlin/com/alad1nks/startkmp/ui/NavigationShell.kt)
keeps one `NavDisplay` mounted and switches from a bottom bar to a rail at 600 dp of available width.

The template accepts `com.alad1nks.startkmp://home`, `com.alad1nks.startkmp://settings` and
`com.alad1nks.startkmp://settings/about`. Generated apps use their base package as the scheme.
Native links must match exactly. Unknown links leave the current screen in place. These are custom
schemes without domain verification. Web uses `#/home`, `#/settings` and `#/settings/about` so static
hosts can serve the same page at any base path. Empty or unrecognized fragments open Home.

| Target | Entry and back behavior | Restoration boundary |
| --- | --- | --- |
| Android | VIEW intent on launch or while active. System Back pops Settings. At Home the system takes over. | A `rememberSaveable` saver restores the route and argument when Android restores the activity. |
| iOS | SwiftUI forwards `onOpenURL` to the window's navigator. The default Compose start-edge swipe drives `NavDisplay`. | SwiftUI state lives with the scene. A fresh process starts at Home unless linked. |
| Desktop | Pass a URI as the first argument, e.g. `./gradlew :desktopApp:run --args=com.alad1nks.startkmp://settings/about`. Use Esc or Home to return. | State lives in the window. No OS URI registration or disk persistence of the route. |
| Web | App selections push a history entry. Back, Forward and fragment edits restore the URL without pushing another entry. | Reload restores the URL. Browser Back on a directly loaded link can leave the site. |

#### Design references

The Android sample [Now in Android](https://github.com/android/nowinandroid/tree/2982e63cb691ad49cd009aab43dc206fee6699c2) separates
[NavigationState.kt](https://github.com/android/nowinandroid/blob/2982e63cb691ad49cd009aab43dc206fee6699c2/core/navigation/src/main/kotlin/com/google/samples/apps/nowinandroid/core/navigation/NavigationState.kt) and [Navigator.kt](https://github.com/android/nowinandroid/blob/2982e63cb691ad49cd009aab43dc206fee6699c2/core/navigation/src/main/kotlin/com/google/samples/apps/nowinandroid/core/navigation/Navigator.kt).
With just two screens we derive the stack from one saved path. This avoids separate child stacks
and reflection-based serialization on JS and Native. The typed keys and entry bindings follow
[TopicNavKey.kt](https://github.com/android/nowinandroid/blob/2982e63cb691ad49cd009aab43dc206fee6699c2/feature/topic/api/src/main/kotlin/com/google/samples/apps/nowinandroid/feature/topic/api/navigation/TopicNavKey.kt) and [TopicEntryProvider.kt](https://github.com/android/nowinandroid/blob/2982e63cb691ad49cd009aab43dc206fee6699c2/feature/topic/impl/src/main/kotlin/com/google/samples/apps/nowinandroid/feature/topic/impl/navigation/TopicEntryProvider.kt).
The destination metadata and shared display follow [TopLevelNavItem.kt](https://github.com/android/nowinandroid/blob/2982e63cb691ad49cd009aab43dc206fee6699c2/app/src/main/kotlin/com/google/samples/apps/nowinandroid/navigation/TopLevelNavItem.kt) and [NiaApp.kt](https://github.com/android/nowinandroid/blob/2982e63cb691ad49cd009aab43dc206fee6699c2/app/src/main/kotlin/com/google/samples/apps/nowinandroid/ui/NiaApp.kt).
Here both screens are destinations, and the shell uses Compose resources for all three languages.

Both [Navigation 3](https://kotlinlang.org/docs/multiplatform/compose-navigation-3.html)
and [Decompose](https://arkivanov.github.io/Decompose/) support all four targets. Navigation 3
fits the existing Compose UI and app-scoped Settings ViewModel without introducing another
component lifecycle. Decompose is worth considering when screens need independent business
components or a native SwiftUI implementation.

| Target | Navigation 3 in this project | Decompose alternative |
| --- | --- | --- |
| Android | Compose entries, saved route and system back via Navigation Event | Child Stack, StateKeeper and BackHandler |
| iOS | Shared entries and Compose [edge gestures](https://kotlinlang.org/docs/multiplatform/whats-new-compose-110.html) | SwiftUI components or [Compose predictive back](https://arkivanov.github.io/Decompose/extensions/compose/) |
| Desktop JVM | Window-scoped Compose state and keyboard back | Component context with desktop lifecycle integration |
| Kotlin/JS | Small [History API adapter](shared/src/jsMain/kotlin/com/alad1nks/startkmp/navigation/BrowserNavigation.kt) | [Web Navigation](https://arkivanov.github.io/Decompose/navigation/web-navigation/) binds component navigation to history |

### Logging

`CommonModules` provides one `Logger` per Koin application. Add `implementation(projects.core.logger)`
to a consuming module's `commonMain.dependencies` and inject `Logger` through the constructor.
In a Koin definition, use `get<Logger>()`.

```kotlin
class Importer(private val logger: Logger) {
    fun onFailure(cause: Throwable) {
        logger.error("Import failed", cause)
    }
}
```

All four methods (`debug`, `info`, `warn`, `error`) accept an optional throwable. The template's
`Logger()` is silent. Pass an explicit build flag in
[CommonModules.kt](shared/src/commonMain/kotlin/com/alad1nks/startkmp/di/CommonModules.kt)
to enable debug logging. The default debug minimum is `DEBUG`. A `null` minimum disables that mode,
including release by default. Thresholds include the named level and all higher levels.

```kotlin
fun appLogger(isDebug: Boolean, extraSink: LogSink) =
    Logger(
        isDebug = isDebug,
        debugMinLevel = LogLevel.INFO,
        releaseMinLevel = LogLevel.ERROR,
        sinks = listOf(platformLogSink(), extraSink),
    )
```

The default sink writes to Logcat (tag `App`), the iOS console, Desktop stdout/stderr or the
browser console. A custom list replaces the default. Implement `LogSink { level, message, throwable -> … }`
to add an app-owned reporter. Sinks run synchronously in order and an exception in one sink
does not block the next. Keep them fast and safe to call from multiple threads.
No telemetry SDK or remote sink is included. Messages and exceptions are passed through unchanged.
Keep secrets, personal data and sensitive exception details out of logs.

### Component catalog

Android debug builds install a second launcher entry, **Component catalog**. Open it to try both themes,
form validation, a confirmation dialog and the transition from an error to an empty state. The catalog
follows the device language and keeps its state separate from app settings. Android Studio previews
live in `ComponentCatalogActivity.kt`.

In shared screens, wrap components in `AppTheme` and use `MaterialTheme.typography`, `MaterialTheme.shapes`
and `AppSpacing`. Pass translated labels and callbacks to the controls. Default actions and state labels
follow `LocalAppLanguage`. The screen handles insets around `AppTopBar`.

### Theme, language, and settings persistence

The app observes a single `SettingsViewModel` from `:feature:settings` and passes its state and callbacks
to `SettingsScreen`. Theme and language changes apply at the app root. The screen scrolls, uses two
columns on wide windows and stacks theme options when space or font size calls for it.

The UI and domain use `ThemeMode.SYSTEM`, `LIGHT` and `DARK`. The `dark_theme` Boolean keeps its
original meaning. Light writes `false`, dark writes `true` and
system removes the key so the UI follows `isSystemInDarkTheme()`. The `language` key stores `en`,
`ru`, `kk` or `system`. Unknown and missing codes also follow the system locale. English is the fallback.
Android supplies the version from BuildConfig and iOS reads the bundle version. Desktop and Web use
the default version in `App.kt` (1.0.0). Keep it aligned with the Desktop package version.

| Platform | Settings location |
| --- | --- |
| Android | `filesDir/startkmp.preferences_pb` |
| iOS | The application's Documents directory, `startkmp.preferences_pb` |
| Desktop | `com.alad1nks.startkmp/startkmp.preferences_pb` under the user configuration directory |
| Web | `localStorage` for the current origin, using the `dark_theme` and `language` keys |

Desktop uses `~/Library/Application Support` on macOS, `%APPDATA%` on Windows and
`$XDG_CONFIG_HOME` or `~/.config` on Linux. When the destination is missing, DataStore imports
recognized settings from the user's old `java.io.tmpdir/startkmp.preferences_pb` file and leaves it intact.
An existing destination takes precedence even after resetting settings.

The UI starts with system defaults. DataStore retries read errors with backoff and replaces corrupt files
with empty preferences. Failed writes leave the last confirmed choice visible. Select again to retry.
Web keeps changes in memory if storage is blocked or full. Other tabs on the same origin pick up
persisted changes through storage events. Generated apps prefix the keys with the package name.

### Extending the template

- Place screens and ViewModels in feature modules and connect them from `shared`. Keep common UI in `core/designsystem`.
- Put models in `core/model`, use cases in `core/domain`, and data access in `core/data`.
- For a new setting, extend `Storage`/`StorageImpl`, the repository, and the use cases.
  If strings and Booleans are sufficient, `AppPreferences` already provides the required operations.
- Register dependencies in the DI module for the relevant layer. Connect new Koin modules through
  `CommonModules` or the platform's `PlatformModules`; include new Gradle modules in `settings.gradle.kts`.
- Add strings to `resources/src/commonMain/composeResources/values/strings.xml`,
  with translations in `values-ru` and `values-kk`. Use `appString(Res.string.settings)` for app-localized UI.
  The `prepareLocalizedResources` task generates language-specific keys from these same files so a language
  can be selected independently of the browser or process locale. For a new language, update the task's
  language map, the `Language` enum, translations and picker.

## Checks

```bash
./gradlew detekt
./gradlew detekt --auto-correct --rerun
```

Run Detekt from the root to check Kotlin across all platforms, including tests and Gradle Kotlin
scripts. The second command applies supported fixes in place. Use `--rerun` so Gradle always
executes the fixes, even when it has a cached report for the same input. Review the diff and run
the check again.

The official ktlint wrapper takes its settings from [detekt.yml](config/detekt/detekt.yml).
Keep the formatting rules and Compose and test naming exceptions in sync with [.editorconfig](.editorconfig).

Run the tests locally from the project root.

```bash
./gradlew jvmTest
./gradlew :shared:iosSimulatorArm64Test  # Requires an Apple silicon Mac with an iOS Simulator
./gradlew :core:storage:js:jsBrowserTest  # Requires Chrome or CHROME_BIN
```

Gradle selects `jvmTest` in every subproject that defines it. New KMP modules with a
`jvm()` target join the suite automatically. The navigation tests in `shared/src/commonTest`
run on both the JVM and the iOS Simulator.

The JVM tests use isolated temporary DataStore files to check migration, failure recovery, selection,
restoration across sessions and the return to system defaults. The resource test loads translations
and checks the English fallback without rendering the UI.

### Screenshot tests

Roborazzi Desktop checks Home with a bar and a rail, Settings in system light and dark mode, selecting dark mode and Russian, and
selecting light mode and Kazakh in a wide window. Tests use fixed platform and version strings,
360 × 640 or 960 × 640 dimensions and zero pixel tolerance. References live in
`shared/src/jvmTest/screenshots/`. Both workflows use `ubuntu-latest`, Amazon Corretto 21 and Xvfb.

Run `./gradlew :shared:jvmTest detekt` locally. The screenshot tests compile and
skip rendering. Only GitHub Actions records or verifies images.

On each PR the read-only `screenshots` job runs `:shared:verifyRoborazziJvm`. Missing, changed
or unused references fail the check. Open the **screenshots** artifact for the Roborazzi HTML
report, comparison images and JVM test results. Reports are retained for 14 days.

#### Updating references

1. Push the intended UI changes to a feature branch in this repository.
2. Before opening the PR, run [Generate screenshots](.github/workflows/generate-screenshots.yml)
   for that branch in Actions or with `gh workflow run generate-screenshots.yml --ref <branch>`.
   The workflow rejects `main`, `master` and tags.
3. Wait for the run to succeed. It records the full suite, removes obsolete references and
   verifies the new images. The bot pushes a PNG-only commit to the selected branch if anything
   changed. It never force-pushes. If the branch advanced, sync it and rerun generation.
4. Run `git pull --ff-only origin <branch>` and review every changed or deleted reference.
   Investigate unexpected changes and rerun after fixing them. Open the PR once the images
   match the intended UI. The **generated-screenshot-reports** artifact includes the references.

**First run after merge.** GitHub enables manual dispatch once the workflow is on the default
branch. Create a fresh feature branch from the merged `main`, push it and follow steps 2–4.
If the bot updates the existing references, submit the reviewed commit in a follow-up PR.
If nothing changes, no follow-up PR is needed. See [AGENTS.md](AGENTS.md) for agent instructions.

## GitHub Actions

[PR checks](.github/workflows/pr-checks.yml) runs for PRs targeting `main` or `master`.
New pushes cancel earlier checks for the same PR. Jobs use read-only repository access,
discard checkout credentials and run without signing secrets or a Gradle dependency cache.
JVM jobs use Amazon Corretto 21 to match `gradle/gradle-daemon-jvm.properties`.

### Which PR checks run

Every PR gets a status, including documentation changes. The fast `changes` job and the
template's `project-init` tests always run. Generated projects keep `changes` and only
the jobs for their enabled platforms.

| Changed files | Additional checks |
| --- | --- |
| Only root Markdown or `.md`, `.rst`, `.txt`, `.png`, `.jpg`, `.svg` under `docs/` | None |
| Files under one or more app directories, optionally with docs | `lint`, `unit-tests`, `screenshots` and the affected platform jobs below, where enabled |
| Any other path, including `shared/`, `core/`, `feature/`, `resources/`, CI, tools or Gradle inputs even inside an app | All enabled jobs |

`androidApp/` selects `build-android`, `iosApp/` selects `build-ios`, `desktopApp/` selects
`build-jvm` and `webApp/` selects both `build-js` and `test-js`. Only jobs that run can
produce artifacts or a new web preview.

For both forks and same-repository PRs, `changes` loads the [selection rules](.github/ci/affected_checks.py)
from the base commit and compares the unique merge base with the PR head using local Git
history. Renames count as a deletion and an addition. Missing rules, unavailable history,
multiple merge bases and an empty diff all select the full suite.

### PR jobs and artifacts

| Job | What it verifies or uploads |
| --- | --- |
| `changes` | Selects checks from the complete PR diff |
| `project-init` | Generator tests and offline tests for check selection, PR reports and preview handling |
| `unit-tests` | `./gradlew jvmTest -x :shared:jvmTest` runs the other modules' JVM tests without rendering screenshots |
| `screenshots` | Runs the full `:shared:jvmTest` suite through Roborazzi and uploads the `screenshots` report even on failure |
| `build-android` | `:androidApp:assembleDebug` and the `debug-apk-pr-<number>` artifact |
| `build-ios` | `:shared:iosSimulatorArm64Test` followed by an unsigned Debug build of the SwiftUI app and Kotlin framework for the iOS Simulator |
| `build-jvm` | `:desktopApp:jar`, including the Desktop entry point |
| `test-js` | `:core:storage:js:jsBrowserTest` in headless Chrome |
| `build-js` | `:webApp:jsBrowserDistribution` and the `web-pr-<number>` static site without source maps |
| `lint` | `detekt` with ktlint rules across the project |
| `pr-ready` | Requires success for every job except explicitly allowed skips |

`changes` and `project-init` (when present) must succeed. The final `pr-ready` job accepts
`skipped` only for conditional jobs listed in the JSON array `needs.changes.outputs.skip`.
An empty array grants no skips. Missing or malformed output, unexpected skips, failures
and cancellations fail the check. New jobs require success by default.

The final job uses `always()` so a failure, cancellation or skip in a dependency cannot
silently skip the verdict. Its log lists each job and result. Keep every other job in
its direct `needs` list. The generator rebuilds that list for the selected platforms,
omitting `project-init`. Run `python3 -m unittest discover -s tools` to test the verdict,
dependency lists for all 15 platform combinations and the disabled ruleset.

Download artifacts from the Actions run while signed in. Retention is 14 days.
Treat APKs and web bundles as code from the PR. [Dependabot](.github/dependabot.yml)
checks Gradle and GitHub Actions weekly. Generated projects include Dependabot, selected
platform checks, the manual screenshot workflow with Desktop and PR results with Web.

### Enabling protection for main

[main.json](.github/rulesets/main.json) is a **disabled** GitHub.com branch ruleset.
Once active, it requires a PR with zero mandatory approvals and the `pr-ready` check
from GitHub Actions (app ID `15368`). It blocks force pushes to `main`, grants no bypass
and does not require updating the branch after every change to `main`. Other rules still apply.

1. Merge the workflow into `main` first. Confirm **PR checks** reports a successful
   `pr-ready` on a fresh PR targeting `main`. The workflow runs on PRs, not pushes to `main`.
2. As a repository admin, check **Settings → Rules → Rulesets** for an existing rule.
   To create the disabled ruleset once, run the following from the updated repository.
   Review the returned target, conditions, enforcement and rules against the file.

   ```sh
   gh api --method POST 'repos/{owner}/{repo}/rulesets' --input .github/rulesets/main.json
   ```

3. Before activation, list all open PRs targeting `main`, including drafts. For each
   number, check the latest revision with `gh pr checks NUMBER --json workflow,name,state`.

   ```sh
   gh api --paginate 'repos/{owner}/{repo}/pulls?state=open&base=main' --jq '.[].number'
   ```

   Keep enforcement disabled until every open PR shows `pr-ready` from **PR checks**
   with state `SUCCESS` or has closed. For older PRs, wait for a new push incorporating
   the workflow or let them merge under the existing rules. Recheck before enabling.
4. In **Settings → Rules → Rulesets → main PR checks**, set enforcement to **Active**
   and save. Verify the effective rules with `gh api 'repos/{owner}/{repo}/rules/branches/main'`
   and confirm the next PR shows `pr-ready` as required. If a valid PR is unexpectedly
   blocked, switch this ruleset back to **Disabled** while investigating.

See the [GitHub rules API](https://docs.github.com/en/rest/repos/rules) for the payload
and effective branch rules.

### PR results and web previews

[PR results](.github/workflows/pr-results.yml) takes effect once installed on the default branch.
After a successful or failed run it updates one bot comment with the head commit, overall result,
elapsed time and links to the run and individual jobs. Each row shows the job status and duration.
Available downloads include the debug APK, screenshot report and web bundle even if a check fails.

The Roborazzi section shows total, unchanged, changed, added and recorded counts and lists up
to ten failing filenames. For changed or missing references, sign in to GitHub, click
**Download Before / After / Diff** and open `comparison.html` locally. The self-contained
file shows up to 50 failures with a full-size toggle. **Before** is the reference checked
by the PR, **After** is the actual capture and **Diff** is Roborazzi's comparison.
New captures have no reference. Missing images are marked in place. If the summary or
comparison is unavailable, inspect the **screenshots** artifact and job logs.

The comparison is a [GitHub Actions download](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/download-workflow-artifacts)
for signed-in readers, retained for 14 days. Images stay in Actions and are never sent to Netlify.
A read-only job without preview credentials reads bounded ZIP data in memory and builds the
script-free HTML from PNGs and validated names. Only the separate publishing job can write
PR comments and use the preview environment. Both run code from the default branch.
Fork and Dependabot PRs use read-only checks and download artifacts directly from Actions.
Run `python3 -m unittest discover -s tools` to test the generator and reporting offline.

To add a live preview link, enable [Netlify draft deploys](https://docs.netlify.com/api-and-cli-guides/api-guides/get-started-with-api/)
for this repository. The report works without hosting credentials.

1. Create a dedicated Netlify site for public previews without a Git integration, custom domain
   or application secrets. Use a separate account with access limited to preview resources.
   Anyone with a link can run the PR's JavaScript in their browser.
2. In **Settings → Environments**, create `pr-previews` and restrict deployment branches to
   the trusted default branch. Add `NETLIFY_SITE_ID` as an environment variable and
   `NETLIFY_AUTH_TOKEN` as an environment secret. Keep the token out of repository-wide secrets.
3. On a same-repository PR, open **Web preview** in the bot comment. Each published build gets
   its own HTTPS address. After the new draft is ready the workflow removes older drafts tagged
   with the same repository ID and PR number. Closing or merging the PR removes its drafts.
   Rerun **PR results** if hosting or cleanup fails. Expired artifact links require a fresh build.

### Manual and release workflows

| Workflow | Trigger | Configured behavior |
| --- | --- | --- |
| [generate-screenshots.yml](.github/workflows/generate-screenshots.yml) | Manual run on a feature branch | Record, verify and commit screenshot references |
| [build-and-deploy.yml](.github/workflows/build-and-deploy.yml) | Manual run on any branch | Publish the signed APK to `startkmp/<branch>/startkmp.apk` in `alad1nks/alad1nks.github.io` |
| [create-release-mobile.yml](.github/workflows/create-release-mobile.yml) | Manual run on `main` | Create the next version branch and start Release mobile |
| [release-mobile.yml](.github/workflows/release-mobile.yml) | Dispatch on `release-mobile/X.Y` | Publish signed APK and AAB files and upload the iOS app to TestFlight |

If adapting this checkout directly, replace or remove `post-build`, update the commit author
and artifact paths, and configure signing for your own release builds.

### Mobile releases

Run **Actions → Create release mobile → Run workflow** on `main`. No version input is needed.
The workflow creates `release-mobile/X.Y` from the latest `main` and leaves `main` unchanged.
The built-in `GITHUB_TOKEN` needs `contents: write` and `actions: write`. Allow Actions to create
`release-mobile/*` branches in your repository rules.

- With no numeric `release-mobile/X.Y` or legacy `release/X.Y` branches, the first release keeps
  the versions from `main`. The template starts at `release-mobile/1.0` with Android `versionCode` 1.
  An empty commit records the workflow run ID for retries.
- Subsequent releases increment the highest release branch's minor version for both Android
  `versionName` and iOS `MARKETING_VERSION`. Android `versionCode` increases by one from the highest
  code on those branches and `main`. The second release is `1.1` with code 2.
  Keep release branches for version history. The workflow does not query app stores.
- If the branch was pushed but dispatch failed, use **Re-run jobs** on the same creation run.
  It reuses the branch if its tip is unchanged. For an existing branch, including a hotfix,
  select it in **Release mobile → Run workflow**. Keep the two app versions aligned with the branch.
  A new **Create release mobile** run allocates another version. Pushes alone never start releases.

**Release mobile** runs the two platforms independently after checking the branch name.

- Android runs unit tests and uploads `startkmp.apk` and `startkmp.aab` as `app-release`.
  It commits both to `startkmp/release-X.Y/` on `main` in `alad1nks/alad1nks.github.io`.
  Rebuilding a version updates only its directory. There is no Google Play upload.
- iOS runs the shared simulator test task, checks the signing configuration, archives the app
  and uploads the exported IPA to App Store Connect. Check processing and distribution in TestFlight.
  The `ios-release-<run_number>-<run_attempt>` artifact retains the IPA, dSYMs and logs for 14 days.
  The build number uses `(run_number // 100 + 1).(run_number % 100).run_attempt`.
  Run 123 produces `2.23.1`, then `2.23.2` on retry. Retry the latest run to keep numbers increasing.

#### Repository secrets

Add these under **Settings → Secrets and variables → Actions**. The first three rows also apply
to the manual Android CI workflow. Local debug builds need none of these secrets.

| Secret | Value |
| --- | --- |
| `ANDROID_KEYSTORE_BASE64` | Base64 of the Android release keystore |
| `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS`, `ANDROID_KEY_PASSWORD` | Keystore password, signing alias and key password |
| `ACCESS_TOKEN` | Token with write access to contents of the Android publishing repository |
| `IOS_DISTRIBUTION_CERTIFICATE_BASE64` | Base64 of the Apple Distribution certificate and private key exported together as a password-protected `.p12` |
| `IOS_DISTRIBUTION_CERTIFICATE_PASSWORD` | Password for the `.p12` |
| `IOS_PROVISIONING_PROFILE_BASE64` | Base64 of the App Store Connect `.mobileprovision` for this bundle ID and certificate |
| `APPLE_TEAM_ID` | Apple Developer team ID |
| `APP_STORE_CONNECT_API_KEY_ID`, `APP_STORE_CONNECT_API_ISSUER_ID` | Key ID and issuer ID of a team API key with upload access |
| `APP_STORE_CONNECT_API_KEY_BASE64` | Base64 of the matching `AuthKey_<KEY_ID>.p8` |

Before the first upload, register the Release bundle ID and create its app in App Store Connect.
Xcode resolves `com.alad1nks.startkmp.startkmp$(TEAM_ID)` to `com.alad1nks.startkmp.startkmp`
with the template's empty `TEAM_ID`. Setting the signing team via `APPLE_TEAM_ID` leaves that ID intact.
If you change [Config.xcconfig](iosApp/Configuration/Config.xcconfig), check the profile still matches.
On macOS, use `base64 < /path/to/file | tr -d '\n' | pbcopy` for each Base64 secret.
Keep private keys and their encoded values out of Git.
