plugins {
    id("kmp.library")
}

kotlin {
    android {
        namespace = "com.alad1nks.startkmp.core.storage.datastore"
    }

    sourceSets {
        commonMain.dependencies {
            implementation(libs.datastore)
            implementation(libs.datastore.preferences)
            implementation(libs.koin.core)
            implementation(libs.koin.compose)
            implementation(libs.koin.compose.viewmodel)
            implementation(libs.kotlinx.coroutines.core)

            implementation(project.dependencies.platform(libs.koin.bom))

            implementation(projects.core.storage.common)
        }
    }
}
