import org.jetbrains.kotlin.gradle.dsl.JvmTarget

plugins {
    id("org.jetbrains.kotlin.multiplatform")
    id("com.android.kotlin.multiplatform.library")
}

kotlin {
    android {
        val catalog = project.extensions.getByType<VersionCatalogsExtension>().named("libs")
        fun androidVersion(name: String) = catalog.findVersion("android.$name").get().requiredVersion.toInt()

        compileSdk {
            version =
                release(androidVersion("compileSdk")) {
                    minorApiLevel = androidVersion("compileSdkMinor")
                }
        }
        minSdk = androidVersion("minSdk")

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
}
