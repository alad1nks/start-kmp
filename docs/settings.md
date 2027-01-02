# Settings and persistence

## Follow a theme change

1. [App](../shared/src/commonMain/kotlin/com/alad1nks/startkmp/ui/App.kt) gets one
   [SettingsViewModel](../feature/settings/src/commonMain/kotlin/com/alad1nks/startkmp/feature/settings/SettingsViewModel.kt)
   from Koin and collects `SettingsState` with lifecycle awareness. It passes state and callbacks to
   [SettingsScreen](../feature/settings/src/commonMain/kotlin/com/alad1nks/startkmp/feature/settings/SettingsScreen.kt).
2. Selecting Dark calls `selectTheme(ThemeMode.DARK)`. The ViewModel launches `SetDarkTheme` in
   `viewModelScope`. [DomainModule](../core/domain/src/commonMain/kotlin/com/alad1nks/startkmp/core/domain/di/DomainModule.kt)
   binds the interface to an implementation that delegates to
   [SettingsRepository](../core/data/src/commonMain/kotlin/com/alad1nks/startkmp/core/data/repository/SettingsRepository.kt).
3. The repository converts the mode to a nullable Boolean. Behind the `Storage` interface,
   [StorageImpl](../core/storage/common/src/commonMain/kotlin/com/alad1nks/startkmp/core/storage/common/StorageImpl.kt)
   selects `SettingsKeys.DARK_THEME` and calls `AppPreferences.setBoolean`.
4. On launch and after writes, the repository maps the stored flow back to `ThemeMode`.
   The ViewModel combines `GetDarkTheme`, `GetLanguage` and the save error flag.
   `AppContent` applies the result to `AppTheme` and `LocalAppLanguage` across screens.

## Stored values and fallback

Treat key names and types as persistent data. Check `SettingsKeys` for the exact strings.
<!-- if template -->
The template uses `dark_theme` and `language`. Generated projects prefix each key with their base package.
<!-- endif -->

| Key | Stored value | Reset and recovery |
| --- | --- | --- |
| `DARK_THEME` | `true` for Dark, `false` for Light | System removes the key. A missing value follows `isSystemInDarkTheme()`. |
| `LANGUAGE` | Selected language code or `system` | Reset writes `system`. Unknown and missing codes also follow the system locale. |

[appString](../resources/src/commonMain/kotlin/com/alad1nks/startkmp/resources/AppResource.kt)
looks up a language-prefixed resource, then the default language variant, then the original resource.
[prepareLocalizedResources](../resources/build.gradle.kts) generates those variants from each
`strings.xml`. The unqualified `values/` directory supplies the default. Keep its code aligned
with the fallback in `AppResource.kt`. Language names in `values/languages.xml` use the original resource.
Keep translation keys identical across locales and align `Language` with the picker in `SettingsScreen`.

### Add a language

- `values-<code>/strings.xml` beside `values/strings.xml` with the same keys, and `language_<code>` in `values/languages.xml`.
- `"<code>" to "values-<code>"` on its own line at the end of the `prepareLocalizedResources` map.
  A code missing there silently shows the default.
- An entry in `Language.kt`, then a picker row and its import in `SettingsScreen.kt`.
- The language lists in [README](../README.md).
<!-- if android -->
- Android — `androidApp/src/debug/res/values-<code>/catalog.xml` with the keys of the default catalog.
<!-- endif -->
<!-- if template -->
- Template — skip the next item. The generator writes both iOS lists.
<!-- endif -->
<!-- if ios -->
- iOS — the code in `knownRegions` in [project.pbxproj](../iosApp/iosApp.xcodeproj/project.pbxproj)
  and in `CFBundleLocalizations` in [Info.plist](../iosApp/iosApp/Info.plist).
<!-- endif -->
<!-- if desktop -->
- Desktop — an assertion on one line in `AppResourceTest`. Every `settings-*.png` reference changes:
  follow the [screenshot workflow](../.agents/skills/screenshot-workflow/SKILL.md).
<!-- endif -->
<!-- if template -->
- Template — the code at the end of `LANGUAGES` in [project_init.py](../tools/project_init.py) and in
  [test_project_init.py](../tools/test_project_init.py). The prompt and the help follow it.
- Template — a `generated-projects` value in [pr-checks.yml](../.github/workflows/pr-checks.yml) that makes the
  language the default of one project, and its row in [test_prepare_checks.py](../tools/test_prepare_checks.py).
  Skip this once every project has its own default.

The generator derives the default from the first enabled code in `LANGUAGES` order.
It also sets the iOS regions and bundle localizations, Android catalog fallback and Web page language.
<!-- endif -->

## Backends

Each backend depends on `:core:storage:common` and implements its `AppPreferences` interface.
This keeps file paths and storage APIs out of the [shared settings flow](architecture.md).
Strings and nullable Booleans cover both current settings. A new value type must work in each backend.

<!-- if android ios desktop -->
[DataStore Preferences](../core/storage/datastore) uses a platform file path.
Reads retry I/O errors with backoff, starting with defaults and retaining the last successful value
on later failures. The corruption handler replaces corrupt data with empty preferences.
If a write throws, the ViewModel keeps the confirmed selection, shows a save error and lets the
user retry. Successful writes clear the error. Cancellation propagates.
<!-- endif -->

<!-- if android -->
- Android stores `startkmp.preferences_pb` in the application's `filesDir`.
<!-- endif -->
<!-- if ios -->
- iOS stores `startkmp.preferences_pb` in the application's Documents directory.
<!-- endif -->
<!-- if desktop -->
- Desktop stores `com.alad1nks.startkmp/startkmp.preferences_pb` under `~/Library/Application Support`
  on macOS, `%APPDATA%` on Windows and `$XDG_CONFIG_HOME` or `~/.config` on Linux.
  [DesktopSettingsMigration](../core/storage/datastore/src/jvmMain/kotlin/com/alad1nks/startkmp/core/storage/datastore/DesktopSettingsMigration.kt)
  uses `:core:model` to validate language codes and imports recognized values from the legacy file in
  `java.io.tmpdir` only if the destination is missing. It preserves the old file.
  An existing destination takes precedence even after a reset.
<!-- endif -->

<!-- if web -->
[Web storage](../core/storage/js) uses origin-scoped `localStorage`. A blocked read starts with
defaults. Writes update the tab's in-memory state first. If access is blocked or quota exhausted,
changes remain visible without a save error but may be lost on reload. The next change attempts
persistence again. Other tabs re-read current values on storage events, including clears.
<!-- endif -->
