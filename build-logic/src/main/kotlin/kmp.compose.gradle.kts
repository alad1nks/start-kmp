plugins {
    id("org.jetbrains.kotlin.multiplatform")
    id("org.jetbrains.compose")
    id("org.jetbrains.kotlin.plugin.compose")
}

val catalog = extensions.getByType<VersionCatalogsExtension>().named("libs")

kotlin {
    sourceSets {
        commonMain.dependencies {
            implementation(catalog.findLibrary("compose.components.resources").get())
            implementation(catalog.findLibrary("compose.foundation").get())
            implementation(catalog.findLibrary("compose.material3").get())
            implementation(catalog.findLibrary("compose.runtime").get())
            implementation(catalog.findLibrary("compose.ui").get())
        }
    }
}
