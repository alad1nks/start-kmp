plugins {
    id("org.jetbrains.kotlin.multiplatform")
}

kotlin {
    js {
        browser()
        binaries.executable()
    }
}
