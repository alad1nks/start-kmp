# Architecture

## Modules and wiring

Start with [settings.gradle.kts](../settings.gradle.kts) for module names and each module's
`build.gradle.kts` for direct dependencies. These are the production paths through `src/commonMain`.

| Module | Responsibility and dependencies |
| --- | --- |
| [shared](../shared) | App root, Home, navigation and dependency assembly. Connects features and core modules to platform adapters. |
| [feature/settings](../feature/settings) | Screen, state and ViewModel. Uses domain, model, design system and resources. |
| [core/designsystem](../core/designsystem) | `AppTheme`, typography, shapes, `AppSpacing` and reusable controls. Uses resources for default labels. |
| [resources](../resources) | Compose resources and `appString` for the active app language. |
| [core/domain](../core/domain) | Use cases and their implementations. Depends on data and model. |
| [core/data](../core/data) | Repositories map between model and storage/common. |
| [core/model](../core/model) | Shared types including `Language` and `ThemeMode`. |
| [core/storage/common](../core/storage/common) | Storage contracts and shared key handling. See [Settings and persistence](settings.md) for backend selection. |
| [core/logger](../core/logger) | Injectable logger and platform sinks. Follow the [logging rules](../AGENTS.md). |

[App.kt](../shared/src/commonMain/kotlin/com/alad1nks/startkmp/ui/App.kt) creates a Koin application.
[CommonModules](../shared/src/commonMain/kotlin/com/alad1nks/startkmp/di/CommonModules.kt) registers
shared definitions. Each platform implements [PlatformModules](../shared/src/commonMain/kotlin/com/alad1nks/startkmp/di/PlatformModules.kt)
in its own source set and supplies a concrete `AppPreferences`. Keep platform dependencies there.
Follow [add-feature](../.agents/skills/add-feature/SKILL.md) when extending this graph.

### What checks enforce

The [root build](../build.gradle.kts) rejects direct project dependencies from core or features
back to shared, from core to features, and from features to data or storage. Domain cannot bypass
data to access storage. Data can access only the common storage module and cannot depend
on domain. Storage cannot depend on data or domain.
This covers KMP `*Main*` configurations. Integration tests can use concrete implementations.

[Detekt](../config/detekt/detekt.yml) rejects explicit imports of the listed logging APIs
outside platform sinks. During [review](../.agents/skills/code-review/SKILL.md), check implicit
calls like `println`, fully qualified calls, sensitive payloads and release settings.
Check transitive dependencies and Koin resolution at startup as well. See the
[PR jobs](../.github/workflows/pr-checks.yml) for build and test commands and `pr-ready` for their verdict.

## Navigation

[Navigator](../shared/src/commonMain/kotlin/com/alad1nks/startkmp/navigation/Navigator.kt)
owns a typed `Route`. Home anchors the stack. Settings adds one entry with a `Section` argument.
About opens Settings at its last section. Selecting Settings again returns to Appearance.
Repeated selections never grow the stack. Back from Settings returns Home.

The paths `home`, `settings` and `settings/about` encode the route and argument.
`Navigator.saver` restores a saved path through `parsePath` and falls back to Home for obsolete paths.
[NavigationShell](../shared/src/commonMain/kotlin/com/alad1nks/startkmp/ui/NavigationShell.kt)
binds entries and keeps one `NavDisplay` mounted as the menu changes from a bottom bar at 599 dp
to a rail at 600 dp of available width. Cover route changes in
[NavigatorTest](../shared/src/commonTest/kotlin/com/alad1nks/startkmp/navigation/NavigatorTest.kt).
<!-- if desktop -->
[NavigationTest](../shared/src/jvmTest/kotlin/com/alad1nks/startkmp/ui/NavigationTest.kt)
exercises both widths, clicks, restoration and Back locally.
<!-- endif -->

### Entry points and restoration

<!-- if android ios desktop -->
`openLink` requires the exact package scheme and path, e.g. `com.alad1nks.startkmp://settings/about`.
Invalid incoming links leave the current screen in place. Custom schemes have no domain verification.
<!-- endif -->

<!-- if android -->
**Android** — [MainActivity](../androidApp/src/main/kotlin/com/alad1nks/startkmp/MainActivity.kt)
handles launch and subsequent VIEW intents. Keep [intent filters](../androidApp/src/main/AndroidManifest.xml)
in sync with route hosts. Activity restoration uses `rememberSaveable`. System Back at Home passes to the system.
<!-- endif -->

<!-- if ios -->
**iOS** — [ContentView](../iosApp/iosApp/ContentView.swift) passes its navigator to
[MainViewController](../shared/src/iosMain/kotlin/com/alad1nks/startkmp/MainViewController.kt)
and forwards `onOpenURL`. State lives with the scene. A fresh process starts at Home unless linked.
Check the Compose [start-edge swipe](https://kotlinlang.org/docs/multiplatform/whats-new-compose-110.html)
with `NavDisplay`.
<!-- endif -->

<!-- if desktop -->
**Desktop** — the [window](../desktopApp/src/main/kotlin/com/alad1nks/startkmp/main.kt)
reads the first launch argument, e.g. `./gradlew :desktopApp:run --args=com.alad1nks.startkmp://settings/about`.
Check Esc and Home. The route lives in memory for the window lifetime. There is no OS URI registration.
<!-- endif -->

<!-- if web -->
**Web** — the [entry point](../webApp/src/webMain/kotlin/com/alad1nks/startkmp/main.kt)
uses [BrowserNavigation](../shared/src/jsMain/kotlin/com/alad1nks/startkmp/navigation/BrowserNavigation.kt).
Fragments such as `#/settings/about` work under any static base path. App selections push history
when the route changes. Back, Forward, reload and fragment edits restore from the URL without
pushing another entry. Empty or unknown fragments open Home. Back from a directly loaded link can leave the site.
<!-- endif -->

### Design references

[Navigation 3](https://kotlinlang.org/docs/multiplatform/compose-navigation-3.html) fits the existing
Compose UI and app-scoped Settings ViewModel. Deriving the stack from one saved path avoids child
stacks and reflection-based serialization. Revisit [Decompose](https://arkivanov.github.io/Decompose/)
if screens need independent component lifecycles.

<!-- if android -->
The [Now in Android sample](https://github.com/android/nowinandroid/tree/2982e63cb691ad49cd009aab43dc206fee6699c2)
separates [state](https://github.com/android/nowinandroid/blob/2982e63cb691ad49cd009aab43dc206fee6699c2/core/navigation/src/main/kotlin/com/google/samples/apps/nowinandroid/core/navigation/NavigationState.kt)
from [navigation actions](https://github.com/android/nowinandroid/blob/2982e63cb691ad49cd009aab43dc206fee6699c2/core/navigation/src/main/kotlin/com/google/samples/apps/nowinandroid/core/navigation/Navigator.kt).
See its [typed key](https://github.com/android/nowinandroid/blob/2982e63cb691ad49cd009aab43dc206fee6699c2/feature/topic/api/src/main/kotlin/com/google/samples/apps/nowinandroid/feature/topic/api/navigation/TopicNavKey.kt),
[entry provider](https://github.com/android/nowinandroid/blob/2982e63cb691ad49cd009aab43dc206fee6699c2/feature/topic/impl/src/main/kotlin/com/google/samples/apps/nowinandroid/feature/topic/impl/navigation/TopicEntryProvider.kt),
[destination metadata](https://github.com/android/nowinandroid/blob/2982e63cb691ad49cd009aab43dc206fee6699c2/app/src/main/kotlin/com/google/samples/apps/nowinandroid/navigation/TopLevelNavItem.kt)
and [shared display](https://github.com/android/nowinandroid/blob/2982e63cb691ad49cd009aab43dc206fee6699c2/app/src/main/kotlin/com/google/samples/apps/nowinandroid/ui/NiaApp.kt).
<!-- endif -->
