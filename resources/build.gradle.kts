import org.jetbrains.kotlin.gradle.dsl.JvmTarget

plugins {
    alias(libs.plugins.kotlinMultiplatform)
    alias(libs.plugins.androidMultiplatformLibrary)
    alias(libs.plugins.composeMultiplatform)
    alias(libs.plugins.composeCompiler)
}

kotlin {
    android {
        namespace = "com.alad1nks.startkmp.resources"
        compileSdk {
            version =
                release(libs.versions.android.compileSdk.get().toInt()) {
                    minorApiLevel = libs.versions.android.compileSdkMinor.get().toInt()
                }
        }
        minSdk = libs.versions.android.minSdk.get().toInt()

        compilerOptions {
            jvmTarget = JvmTarget.JVM_11
        }
        androidResources {
            enable = true
        }
        withHostTest {
            isIncludeAndroidResources = true
        }
    }

    iosArm64()
    iosSimulatorArm64()

    jvm()

    js {
        browser()
        binaries.executable()
    }

    sourceSets {
        commonMain.dependencies {
            implementation(libs.compose.components.resources)
            implementation(libs.compose.runtime)
            implementation(libs.compose.ui)
        }
        jvmTest.dependencies {
            implementation(libs.kotlin.test)
            implementation(libs.kotlinx.coroutines.core)
        }
    }
}

// Compose Resources reads the process locale, which cannot be overridden in a browser.
// Generate addressable variants from the same translations for in-app language changes.
val localizedResources = layout.buildDirectory.dir("generated/localizedResources")
val prepareLocalizedResources =
    tasks.register<Sync>("prepareLocalizedResources") {
        val source = "src/commonMain/composeResources"
        from(source)
        into(localizedResources)
        filteringCharset = "UTF-8"
        val folders =
            mapOf(
                "en" to "values",
                "ru" to "values-ru",
                "kk" to "values-kk",
            )
        for ((language, folder) in folders) {
            from("$source/$folder/strings.xml") {
                into("values")
                rename { "strings_$language.xml" }
                filter { line -> line.replace("<string name=\"", "<string name=\"${language}_") }
            }
        }
    }

compose.resources {
    publicResClass = true
    packageOfResClass = "com.alad1nks.startkmp.resources"
    customDirectory("commonMain", layout.dir(prepareLocalizedResources.map { it.destinationDir }))
}
