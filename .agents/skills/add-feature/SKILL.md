---
name: add-feature
description: Use when adding a feature module, screen, ViewModel or navigation destination with shared Compose UI and Koin.
---

# Add a feature

1. Follow the [module graph and navigation model](../../../docs/architecture.md).
   For a new module, mirror [feature/settings](../../../feature/settings/build.gradle.kts) for the enabled
   targets, register it in [settings.gradle.kts](../../../settings.gradle.kts) and add the project dependency
   in [shared](../../../shared/build.gradle.kts). Keep test dependencies out of production source sets.
2. Model state and callbacks after `SettingsScreen` and `SettingsViewModel`. Put reusable controls and
   tokens in `:core:designsystem`. Use `appString` and translate new keys in every enabled `strings.xml`.
   Bind the ViewModel in a feature Koin module, include it in `CommonModules` and wire state at the
   appropriate scope in `App.kt`. Use `PlatformModules` for platform implementations.
3. For a destination, extend `Route`, `path` and `parsePath` together in `Navigator.kt`.
   Bind the entry in `NavigationShell` and add a `Destination` for a top-level item.
   Update `NavigatorTest` for repeated selections, Back, deep links, argument restoration and obsolete paths.
   Check the bar at 599 dp and the rail at 600 dp, including state after resizing.
<!-- if web -->
4. Exercise fragment edits, a direct link, reload, browser Back and Forward. Verify unknown fragments
   open Home and history traversal adds no entries in `BrowserNavigation`.
<!-- endif -->

<!-- if template -->
Include new modules, source sets, tests and resources via [template maintenance](../template-maintenance/SKILL.md).
<!-- endif -->

## Verify and report

Add state and interaction tests. Run [checks](../../../AGENTS.md) for all affected targets and
confirm startup resolves the new Koin bindings.
<!-- if desktop -->
Extend `NavigationTest` for local interaction coverage, run `./gradlew jvmTest detekt` and follow
[screenshot-workflow](../screenshot-workflow/SKILL.md) for visual changes.
<!-- endif -->
Report the entry path, state ownership, test results and any unverified platform behavior.
