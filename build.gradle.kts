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

// Build outputs, caches and the checkouts that Claude Code keeps for parallel agents.
val skippedFiles =
    listOf(
        "**/build/**",
        "**/generated/**",
        "**/.gradle/**",
        "**/.kotlin/**",
        "**/node_modules/**",
        "**/.claude/worktrees/**",
    )

// Detekt runs without type resolution and cannot see log calls that need no import, so this task scans the text.
// It skips member calls like writer.print() and lines that start as a comment. It does report a match inside a string
// literal, in a comment after code and on a block comment line without a leading asterisk. It does not follow aliases,
// reflection or a call split across lines. Keep the sink exclusion aligned with detekt.yml.
val checkLogCalls =
    tasks.register("checkLogCalls") {
        val root = rootDir
        val sources =
            fileTree(root) {
                include("**/src/**/*.kt")
                exclude(skippedFiles + "**/core/logger/src/*Main/kotlin/**/PlatformLogSink.*.kt")
            }
        inputs.files(sources).withPathSensitivity(PathSensitivity.RELATIVE)
        outputs.upToDateWhen { true }
        doLast {
            val call =
                Regex(
                    """(?<![\w.])(?<!fun )(?:print(?:ln)?\s*\(|::print(?:ln)?\b)|\b(?:NSLogv?|printStackTrace)\s*\(""" +
                        """|::(?:NSLogv?|printStackTrace)\b""" +
                        """|\bconsole\s*(?:\.|::)\s*(?:log|info|warn|error|debug|dir)\b""" +
                        """|\bLog\s*(?:\.\s*(?:v|d|i|w|e|wtf|println)\s*\(|::(?:v|d|i|w|e|wtf|println)\b)""" +
                        """|\b(?:System\.(?:out|err)|kotlin\.io\.print(?:ln)?)\b""",
                )
            val hits =
                sources.files.sorted().flatMap { file ->
                    file.readLines().mapIndexedNotNull { index, line ->
                        val code = line.trim()
                        val comment = code.startsWith("//") || code.startsWith("/*") || code.startsWith("*")
                        val path = file.relativeTo(root).invariantSeparatorsPath
                        "$path:${index + 1}: $code".takeIf { !comment && call.containsMatchIn(code) }
                    }
                }
            if (hits.isNotEmpty()) {
                val advice = "Inject Logger from :core:logger instead of calling a platform log API"
                throw GradleException("$advice (${hits.size}):\n" + hits.joinToString("\n"))
            }
        }
    }

tasks.named<Detekt>("detekt") {
    dependsOn(checkLogCalls)
    setSource(fileTree(rootDir))
    include("**/*.kt", "**/*.kts")
    exclude(skippedFiles)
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
