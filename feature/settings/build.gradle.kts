plugins {
    id("kmp.feature")
}

kotlin {
    android {
        namespace = "com.alad1nks.startkmp.feature.settings"
    }

    sourceSets {
        commonMain.dependencies {
            implementation(libs.androidx.lifecycle.viewmodelCompose)
            implementation(libs.kotlinx.coroutines.core)
            implementation(project.dependencies.platform(libs.koin.bom))
            implementation(libs.koin.core)
            implementation(libs.koin.compose.viewmodel)

            implementation(projects.core.designsystem)
            implementation(projects.core.domain)
            implementation(projects.core.model)
            implementation(projects.resources)
        }
        jvmTest.dependencies {
            implementation(libs.kotlin.test)
            implementation(libs.kotlinx.coroutines.swing)
            implementation(projects.core.data)
            implementation(projects.core.storage.common)
            implementation(projects.core.storage.datastore)
            implementation(libs.datastore.preferences)
        }
    }
}
