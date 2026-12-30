---
name: dependency-update
description: Assess compatibility and update requested Gradle, Kotlin, Compose or library versions across affected targets.
---

# Check compatibility before updating

1. Read the [catalog](../../../gradle/libs.versions.toml), [wrapper](../../../gradle/wrapper/gradle-wrapper.properties),
   [daemon JVM](../../../gradle/gradle-daemon-jvm.properties), plugin declarations and consumers.
   Identify shared pins such as Kotlin with the Compose compiler and Detekt with its ktlint wrapper.
2. Compare the installed and proposed combination against the
   [Kotlin matrix](https://kotlinlang.org/docs/gradle-configure-project.html),
   [Compose releases](https://github.com/JetBrains/compose-multiplatform/releases),
   [Gradle compatibility](https://docs.gradle.org/current/userguide/compatibility.html),
   [Detekt compatibility](https://detekt.dev/docs/introduction/compatibility/)
   and the affected libraries' official release notes. Flag unsupported ranges even if local builds pass.
<!-- if android -->
   Check the [AGP release requirements](https://developer.android.com/build/releases/about-agp)
   for Gradle, JDK and Android SDK versions.
<!-- endif -->
3. Change only requested pins and required companions. Keep BOM-managed versions aligned.
<!-- if template -->
   Update the [version table](../../../README.md#environment) and check [catalog filtering](../template-maintenance/SKILL.md).
<!-- endif -->
4. Run Detekt and the [tests and builds](../../../AGENTS.md) for each affected target.
   For toolchain changes exercise every target. Report old and new versions, official evidence,
   compatibility exceptions, results and any targets still requiring CI.
