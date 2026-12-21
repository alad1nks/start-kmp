plugins {
    id("kmp.core")
}

kotlin {
    android {
        namespace = "com.alad1nks.startkmp.core.domain"
    }

    sourceSets {
        commonMain.dependencies {
            implementation(libs.koin.core)
            implementation(libs.kotlinx.coroutines.core)

            implementation(project.dependencies.platform(libs.koin.bom))

            implementation(projects.core.data)
            implementation(projects.core.model)
        }
    }
}
