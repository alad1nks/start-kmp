import dev.detekt.gradle.Detekt

plugins {
    // this is necessary to avoid the plugins to be loaded multiple times
    // in each subproject's classloader
    alias(libs.plugins.androidApplication) apply false
    alias(libs.plugins.androidMultiplatformLibrary) apply false
    alias(libs.plugins.composeMultiplatform) apply false
    alias(libs.plugins.composeCompiler) apply false
    alias(libs.plugins.kotlinJvm) apply false
    alias(libs.plugins.kotlinMultiplatform) apply false
    alias(libs.plugins.detekt)
    alias(libs.plugins.roborazzi) apply false
}

dependencies {
    detektPlugins(libs.detekt.ktlint)
}

detekt {
    buildUponDefaultConfig.set(true)
    config.setFrom("config/detekt/detekt.yml")
}

tasks.named<Detekt>("detekt") {
    setSource(fileTree(rootDir))
    include("**/*.kt", "**/*.kts")
    exclude("**/build/**", "**/generated/**", "**/.gradle/**", "**/.kotlin/**", "**/node_modules/**")
}
