plugins {
    id("kmp.core")
}

kotlin {
    android {
        namespace = "com.alad1nks.startkmp.core.storage.common"
    }

    sourceSets {
        commonMain.dependencies {
            implementation(libs.koin.core)
            implementation(libs.kotlinx.coroutines.core)

            implementation(project.dependencies.platform(libs.koin.bom))
        }
    }
}
