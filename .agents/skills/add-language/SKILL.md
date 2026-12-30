---
name: add-language
description: Use when adding a locale, translating shared strings or changing the default language and in-app picker.
---

# Add a language

1. Identify the default in [prepareLocalizedResources](../../../resources/build.gradle.kts).
   Under [composeResources](../../../resources/src/commonMain/composeResources), keep the default
   in `values/strings.xml`. Add translations in `values-<code>/strings.xml` with exactly the same keys.
   Keep the `<string name="…"` form used by the task's line filter. Add the language's native
   name to `values/languages.xml` once.
2. Map the code to its folder in the task and check the [fallback](../../../docs/settings.md)
   in `AppResource.kt`. Use `appString` in shared UI so explicit selection overrides the system locale.
   Add a stable code to `Language` in `:core:model` and a matching label and row in `SettingsScreen`.
   Preserve the system option.

<!-- if android -->
Translate the Android debug [component catalog](../../../androidApp/src/debug/res) in the corresponding
`values` folder. Check the catalog with the device locale.
<!-- endif -->
<!-- if ios -->
In an iOS app, include the code in [known regions](../../../iosApp/iosApp.xcodeproj/project.pbxproj) and
[bundle localizations](../../../iosApp/iosApp/Info.plist). Align the development region with the default.
<!-- endif -->
<!-- if web -->
Check that the Web [HTML language](../../../webApp/src/webMain/resources/index.html) matches the default.
<!-- endif -->
<!-- if template -->
Follow [template maintenance](../template-maintenance/SKILL.md). Update `LANGUAGES`, CLI hints,
resource selection and rendering in `tools/project_init.py`, including platform metadata and
test fixtures. The generator inserts iOS regions and `CFBundleLocalizations` from the selection.
Avoid duplicating them in the template inputs. Test single-language and mixed subsets with and without
English. Verify the first selected code in template order supplies the unqualified resources and fallback.
<!-- endif -->

## Verify and report

Check exact key parity, explicit selection, persistence after restart, system reset and an unsupported
locale. Run `./gradlew :resources:prepareLocalizedResources detekt` and the affected
[platform builds](../../../AGENTS.md).
<!-- if desktop -->
Extend `AppResourceTest` and `SettingsViewModelTest`, then run `./gradlew jvmTest detekt`.
For changed visuals follow [screenshot-workflow](../screenshot-workflow/SKILL.md).
<!-- endif -->
Report the resulting locale set, default, verified translations and remaining gaps.
