---
name: add-setting
description: Use when adding or changing a persisted preference, its default, storage key, reset action or recovery behavior.
---

# Add a setting

1. Trace [the existing theme setting](../../../docs/settings.md). Decide the type, default,
   stable key and reset representation. Specify what existing installs read after an upgrade.
2. Extend `SettingsState`, `SettingsScreen` and `SettingsViewModel` with a callback and observable
   value. Wire them through `App.kt`, preserving cancellation and retry behavior. Use `appString`
   for labels and errors. Add get/set use cases to `:core:domain` and bind them in `DomainModule`.
   Update `SettingsModule` when the constructor changes.
3. Map model values in `SettingsRepository`. Extend `Storage` and `StorageImpl`, following the key
   naming in `SettingsKeys`. Use the same key and type for read, write and reset. Extend
   `AppPreferences` and its implementations if the existing primitives cannot represent the value.

<!-- if template -->
Add the key to `PREFERENCE_KEYS` in `tools/project_init.py`. Verify the package prefix in
generated `SettingsKeys` and in compatibility test fixtures.
Follow [template maintenance](../template-maintenance/SKILL.md) and run the generator tests.
<!-- endif -->

## Verify and report

Check a clean launch, selection, restart, reset and another restart. Seed older values using
literal keys to catch unintended renames. Check malformed data, write failure and recovery.
<!-- if desktop -->
Extend [SettingsViewModelTest](../../../feature/settings/src/jvmTest/kotlin/com/alad1nks/startkmp/feature/settings/SettingsViewModelTest.kt)
across separate sessions on the same DataStore file. Check whether `DesktopSettingsMigration`
needs to recognize a legacy value and cover it in `DesktopSettingsTest`. Run `./gradlew jvmTest detekt`.
<!-- endif -->
<!-- if web -->
Extend [AppPreferencesTest](../../../core/storage/js/src/jsTest/kotlin/com/alad1nks/startkmp/core/storage/js/AppPreferencesTest.kt)
for backend changes. Check persisted and blocked storage separately, including cross-tab updates.
Run `./gradlew :core:storage:js:jsBrowserTest` with Chrome.
<!-- endif -->
Run the affected [project checks](../../../AGENTS.md). Report the key, compatibility decisions,
observed behavior after restart and any cases still requiring a device.
