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

// Production code follows shared -> feature -> domain -> data -> storage.
// Integration tests can use the concrete storage backend.
subprojects {
    val consumer = path
    val feature = consumer.startsWith(":feature:")
    if (consumer.startsWith(":core:") || feature) {
        configurations.matching { it.name.contains("Main") }.configureEach {
            dependencies.withType<ProjectDependency>().all {
                val storage = path.startsWith(":core:storage:")
                val backend = storage && path != ":core:storage:common"
                val forbidden =
                    when {
                        path == ":shared" -> true
                        feature -> path == ":core:data" || storage
                        path.startsWith(":feature:") -> true
                        consumer == ":core:domain" -> storage
                        consumer == ":core:data" -> path == ":core:domain" || backend
                        consumer.startsWith(":core:storage:") -> path == ":core:data" || path == ":core:domain"
                        else -> false
                    }
                require(!forbidden) { "Invalid production dependency: $consumer -> $path" }
            }
        }
    }
}
